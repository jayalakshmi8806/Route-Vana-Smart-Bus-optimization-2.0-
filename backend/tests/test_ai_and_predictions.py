"""Unit and integration tests for Phase 6 AI engine, LSTM training, traffic, and demand APIs."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.data.sample_transit_generator import generate_sample_transit_dataset
from ai_engine.feature_engineering.features import build_chronological_sequences, engineer_time_series_features
from ai_engine.inference.predictor import ArrivalPredictorService
from ai_engine.models.demand_forecasting.forecaster import forecast_passenger_demand
from ai_engine.models.lstm.train import train_and_evaluate
from ai_engine.models.traffic_prediction.estimator import estimate_traffic_state
from ai_engine.preprocessing.cleaner import clean_telemetry_dataframe
from app.models.transit import BusStop, Route, RouteStop


def test_sample_data_cleaning_and_chronological_split() -> None:
    raw = generate_sample_transit_dataset(days=5, seed=7, inject_dirty_records=True)
    clean, eda = clean_telemetry_dataframe(raw)

    assert eda["duplicates_removed"] == 1
    assert eda["outliers_removed"] == 2
    assert eda["missing_values_repaired"] == 2
    assert eda["is_sample_data"] is True
    assert (clean["speed_kmh"] >= 2.0).all() and (clean["speed_kmh"] <= 120.0).all()

    featured = engineer_time_series_features(clean)
    split = build_chronological_sequences(featured, seq_len=6, train_ratio=0.8)
    assert split.X_train.shape[1] == 6
    assert split.X_val.shape[1] == 6
    # Verify strict chronological separation per route
    for route_code in eda["routes_present"]:
        t_max = split.raw_train_df.loc[split.raw_train_df["route_code"] == route_code, "timestamp"].max()
        v_min = split.raw_val_df.loc[split.raw_val_df["route_code"] == route_code, "timestamp"].min()
        assert t_max < v_min


def test_lstm_training_evaluation_and_inference(tmp_path: Path) -> None:
    report = train_and_evaluate(artifacts_dir=tmp_path, days=6, epochs=8, seq_len=6, seed=42)
    assert (tmp_path / "lstm_arrival.pt").is_file()
    assert (tmp_path / "lstm_scaler.json").is_file()
    assert (tmp_path / "arrival_model_metrics.json").is_file()
    assert report["is_experimental"] is True
    assert report["trained_on_sample_data"] is True
    assert report["validation_metrics"]["lstm"]["mae_minutes"] > 0
    assert report["validation_metrics"]["baseline_speed_distance"]["rmse_minutes"] > 0

    predictor = ArrivalPredictorService(artifacts_dir=tmp_path)
    out = predictor.predict_arrival(
        distance_km=4.0,
        speed_kmh=24.0,
        congestion_index=0.45,
        stop_sequence=2,
        recent_speeds_kmh=[26.0, 25.0, 24.0],
    )
    assert out["predicted_eta_minutes"] >= 0.5
    assert out["baseline_eta_minutes"] == 10.0
    assert out["model_version"] == "lstm-arrival-v1"


def test_traffic_and_demand_forecasting_logic() -> None:
    observed = estimate_traffic_state(observed_speed_kmh=15.0, hour_utc=14, route_distance_km=10.0)
    assert observed.congestion_level == "HEAVY"
    assert observed.data_source == "observed"
    assert observed.predicted_delay_minutes > 0

    estimated = estimate_traffic_state(observed_speed_kmh=None, hour_utc=9, route_distance_km=10.0)
    assert estimated.data_source == "model_estimated"

    raw = generate_sample_transit_dataset(days=5, seed=11, inject_dirty_records=False)
    clean, _ = clean_telemetry_dataframe(raw)
    demand = forecast_passenger_demand(clean)
    assert len(demand["peak_hours_utc"]) == 3
    assert len(demand["high_demand_stops"]) == 3
    assert len(demand["recommendations"]) >= 1


def test_prediction_traffic_and_demand_endpoints(client: TestClient, db_session: Session) -> None:
    s1 = BusStop(stop_code="AI-1", name="Central Hub", latitude=12.97, longitude=77.57)
    s2 = BusStop(stop_code="AI-2", name="Science Park", latitude=12.99, longitude=77.61)
    db_session.add_all([s1, s2])
    db_session.flush()

    route = Route(
        route_code="EV-12",
        name="Central — Science Park",
        origin_name="Central Hub",
        destination_name="Science Park",
        distance_km=8.0,
        estimated_duration_min=20,
        base_fare=1.75,
        ev_preferred=True,
    )
    db_session.add(route)
    db_session.flush()
    db_session.add_all([
        RouteStop(route_id=route.id, stop_id=s1.id, stop_sequence=1, distance_from_start_km=0.0, scheduled_offset_min=0),
        RouteStop(route_id=route.id, stop_id=s2.id, stop_sequence=2, distance_from_start_km=8.0, scheduled_offset_min=20),
    ])
    db_session.commit()

    pred_res = client.get(f"/api/v1/predictions/arrival?route_id={route.id}&stop_id={s2.id}")
    assert pred_res.status_code == 200
    pred_body = pred_res.json()
    assert pred_body["is_experimental"] is True
    assert pred_body["predicted_eta_minutes"] >= 0.5
    assert pred_body["baseline_eta_minutes"] > 0

    traffic_res = client.get(f"/api/v1/traffic/segments?route_id={route.id}")
    assert traffic_res.status_code == 200
    assert len(traffic_res.json()) == 1
    assert traffic_res.json()[0]["data_source"] == "model_estimated"

    # Passenger cannot access operator demand analytics
    pax_denied = client.get("/api/v1/analytics/demand", headers={"Authorization": "Bearer passenger-token"})
    assert pax_denied.status_code == 403

    op_ok = client.get("/api/v1/analytics/demand", headers={"Authorization": "Bearer operator-token"})
    assert op_ok.status_code == 200
    assert op_ok.json()["is_sample_data"] is True
    assert len(op_ok.json()["recommendations"]) >= 1
