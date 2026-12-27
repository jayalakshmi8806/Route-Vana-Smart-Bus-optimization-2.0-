"""AI arrival prediction, traffic estimation, and demand forecasting API endpoints."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

# Ensure repository root is importable for `ai_engine`
REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.data.sample_transit_generator import generate_sample_transit_dataset
from ai_engine.inference.predictor import ArrivalPredictorService
from ai_engine.models.demand_forecasting.forecaster import forecast_passenger_demand
from ai_engine.models.traffic_prediction.estimator import estimate_traffic_state
from ai_engine.preprocessing.cleaner import clean_telemetry_dataframe
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import Vehicle
from app.models.telemetry import ArrivalPrediction, PassengerCount, TrafficObservation, VehicleLocation
from app.models.transit import BusStop, Route, RouteStop
from app.models.user import User
from app.schemas.predictions import (
    ArrivalPredictionResponse,
    DemandForecastResponse,
    TrafficSegmentResponse,
)
from app.services.transit_service import haversine_distance_m

router = APIRouter(tags=["predictions", "traffic", "analytics"])

_predictor_service = ArrivalPredictorService()


def get_arrival_predictor() -> ArrivalPredictorService:
    return _predictor_service


@router.get("/predictions/arrival", response_model=ArrivalPredictionResponse)
def predict_bus_arrival(
    route_id: str,
    stop_id: str,
    vehicle_id: Optional[str] = None,
    db: Session = Depends(get_db),
    predictor: ArrivalPredictorService = Depends(get_arrival_predictor),
) -> ArrivalPredictionResponse:
    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{route_id}' not found.", code="ROUTE_NOT_FOUND")

    stop = db.query(BusStop).filter(BusStop.id == stop_id).first()
    if stop is None:
        raise NotFoundError(f"Stop '{stop_id}' not found.", code="STOP_NOT_FOUND")

    route_stop = (
        db.query(RouteStop)
        .filter(RouteStop.route_id == route.id, RouteStop.stop_id == stop.id)
        .first()
    )
    stop_seq = route_stop.stop_sequence if route_stop else 1

    loc_query = db.query(VehicleLocation).filter(VehicleLocation.route_id == route.id)
    if vehicle_id:
        loc_query = loc_query.filter(VehicleLocation.vehicle_id == vehicle_id)
    recent_locs = loc_query.order_by(VehicleLocation.recorded_at.desc()).limit(6).all()

    now_utc = datetime.now(timezone.utc)
    if recent_locs:
        latest_loc = recent_locs[0]
        dist_km = max(0.2, haversine_distance_m(latest_loc.latitude, latest_loc.longitude, stop.latitude, stop.longitude) / 1000.0)
        recent_speeds = [max(loc.speed_kmh, 5.0) for loc in reversed(recent_locs)]
        observed_speed = float(sum(recent_speeds) / len(recent_speeds))
        effective_vehicle_id = latest_loc.vehicle_id
    else:
        dist_km = max(0.5, route_stop.distance_from_start_km if route_stop and route_stop.distance_from_start_km > 0 else route.distance_km * 0.4)
        recent_speeds = None
        observed_speed = None
        effective_vehicle_id = vehicle_id

    traffic = estimate_traffic_state(
        observed_speed_kmh=observed_speed,
        hour_utc=now_utc.hour,
        is_weekend=now_utc.weekday() >= 5,
        route_distance_km=dist_km,
    )

    pred = predictor.predict_arrival(
        distance_km=dist_km,
        speed_kmh=traffic.average_speed_kmh,
        congestion_index=traffic.congestion_index,
        stop_sequence=stop_seq,
        recent_speeds_kmh=recent_speeds,
        at_time=now_utc,
    )

    db.add(
        ArrivalPrediction(
            route_id=route.id,
            stop_id=stop.id,
            vehicle_id=effective_vehicle_id,
            predicted_eta_minutes=pred["predicted_eta_minutes"],
            baseline_eta_minutes=pred["baseline_eta_minutes"],
            model_version=pred["model_version"],
            is_experimental=bool(pred["is_experimental"]),
            predicted_for=now_utc,
        )
    )
    db.commit()

    return ArrivalPredictionResponse(
        route_id=route.id,
        route_code=route.route_code,
        stop_id=stop.id,
        stop_name=stop.name,
        vehicle_id=effective_vehicle_id,
        predicted_eta_minutes=pred["predicted_eta_minutes"],
        baseline_eta_minutes=pred["baseline_eta_minutes"],
        traffic_level=traffic.congestion_level,
        traffic_data_source=traffic.data_source,
        model_version=pred["model_version"],
        is_experimental=bool(pred["is_experimental"]),
        trained_on_sample_data=bool(pred["trained_on_sample_data"]),
        validation_metrics=pred["validation_metrics"],
        predicted_at=now_utc,
    )


@router.get("/traffic/segments", response_model=List[TrafficSegmentResponse])
def get_traffic_segments(
    route_id: Optional[str] = None,
    db: Session = Depends(get_db),
) -> List[TrafficSegmentResponse]:
    route_query = db.query(Route).filter(Route.is_active.is_(True))
    if route_id:
        route_query = route_query.filter(Route.id == route_id)
    routes = route_query.order_by(Route.route_code.asc()).all()
    if route_id and not routes:
        raise NotFoundError(f"Route '{route_id}' not found.", code="ROUTE_NOT_FOUND")

    now_utc = datetime.now(timezone.utc)
    results: List[TrafficSegmentResponse] = []
    for route in routes:
        recent_locs = (
            db.query(VehicleLocation)
            .filter(VehicleLocation.route_id == route.id, VehicleLocation.is_simulated.is_(False))
            .order_by(VehicleLocation.recorded_at.desc())
            .limit(5)
            .all()
        )
        observed_speed = (
            float(sum(loc.speed_kmh for loc in recent_locs) / len(recent_locs))
            if recent_locs
            else None
        )
        est = estimate_traffic_state(
            observed_speed_kmh=observed_speed,
            hour_utc=now_utc.hour,
            is_weekend=now_utc.weekday() >= 5,
            route_distance_km=max(route.distance_km, 1.0),
        )
        db.add(
            TrafficObservation(
                route_id=route.id,
                congestion_level=est.congestion_level,
                average_speed_kmh=est.average_speed_kmh,
                predicted_delay_minutes=est.predicted_delay_minutes,
                data_source=est.data_source,
                observed_at=now_utc,
            )
        )
        results.append(
            TrafficSegmentResponse(
                route_id=route.id,
                route_code=route.route_code,
                route_name=route.name,
                congestion_level=est.congestion_level,
                average_speed_kmh=est.average_speed_kmh,
                predicted_delay_minutes=est.predicted_delay_minutes,
                congestion_index=est.congestion_index,
                data_source=est.data_source,
                observed_at=now_utc,
            )
        )
    db.commit()
    return results


@router.get("/analytics/demand", response_model=DemandForecastResponse)
def get_passenger_demand_forecast(
    use_sample_if_empty: bool = Query(default=True),
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> DemandForecastResponse:
    import pandas as pd

    counts = db.query(PassengerCount, Route, Vehicle).join(
        Route, PassengerCount.route_id == Route.id
    ).join(
        Vehicle, PassengerCount.vehicle_id == Vehicle.id
    ).all()

    if len(counts) >= 10:
        df = pd.DataFrame(
            [
                {
                    "timestamp": pc.recorded_at,
                    "route_code": route.route_code,
                    "stop_sequence": 1,
                    "boardings": pc.boardings if pc.boardings > 0 else pc.occupancy_count,
                    "capacity": vehicle.capacity,
                    "is_sample_data": pc.data_source != "observed",
                }
                for pc, route, vehicle in counts
            ]
        )
        forecast = forecast_passenger_demand(df)
        source = "database_passenger_counts"
    elif use_sample_if_empty:
        raw_df = generate_sample_transit_dataset(days=7, seed=42, inject_dirty_records=False)
        clean_df, _eda = clean_telemetry_dataframe(raw_df)
        forecast = forecast_passenger_demand(clean_df)
        source = "sample_telemetry_workflow"
    else:
        forecast = forecast_passenger_demand(pd.DataFrame())
        source = "empty"

    return DemandForecastResponse(**forecast, data_source=source)
