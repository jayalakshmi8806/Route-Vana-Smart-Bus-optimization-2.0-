"""Unit and integration tests for Phase 8 RouteVana Green: EV prioritization & carbon estimator."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.green.carbon_estimator import estimate_trip_emissions
from app.models.fleet import Bus, Vehicle
from app.models.transit import Route
from app.models.user import Operator


def test_carbon_estimator_discloses_assumptions_and_avoids_negative_savings() -> None:
    est = estimate_trip_emissions(distance_km=10.0, selected_mode="electric_bus", bus_occupancy=20.0)
    assert est["is_estimate"] is True
    assert "not direct measurements" in str(est["disclosure"])
    assert est["assumptions"]["bus_occupancy"] == 20.0
    assert est["estimated_trip_emissions_kg"] < est["baseline_car_emissions_kg"]
    assert est["estimated_emissions_avoided_kg"] > 0
    assert len(est["comparisons"]) == 5


def test_emissions_estimate_endpoint_works_with_route_and_distance(client: TestClient, db_session: Session) -> None:
    route = Route(
        route_code="EV-12",
        name="Green Corridor",
        origin_name="A",
        destination_name="B",
        distance_km=14.2,
        estimated_duration_min=28,
        base_fare=1.75,
        ev_preferred=True,
    )
    db_session.add(route)
    db_session.commit()

    res = client.post("/api/v1/emissions/estimate", json={"route_id": route.id, "selected_mode": "electric_bus"})
    assert res.status_code == 200
    body = res.json()
    assert body["distance_km"] == 14.2
    assert body["is_estimate"] is True
    assert len(body["comparisons"]) == 5

    missing_dist = client.post("/api/v1/emissions/estimate", json={"selected_mode": "electric_bus"})
    assert missing_dist.status_code == 409


def test_ev_status_energy_logs_prioritization_and_analytics(client: TestClient, db_session: Session) -> None:
    op_res = client.post("/api/v1/auth/session", headers={"Authorization": "Bearer operator-token"})
    op = Operator(user_id=op_res.json()["user"]["id"], agency_name="Green Fleet", license_number="LIC-EV-1")
    db_session.add(op)
    db_session.flush()

    route = Route(
        route_code="EV-99",
        name="Eco Express",
        origin_name="Hub",
        destination_name="Park",
        distance_km=12.0,
        estimated_duration_min=24,
        base_fare=1.8,
        ev_preferred=True,
    )
    db_session.add(route)
    db_session.flush()

    v_ev_low = Vehicle(operator_id=op.id, registration_plate="RV-EV-LOW", fuel_type="electric", is_ev=True, battery_capacity_kwh=300.0, battery_soc_percent=18.0, status="ACTIVE")
    v_ev_high = Vehicle(operator_id=op.id, registration_plate="RV-EV-HI", fuel_type="electric", is_ev=True, battery_capacity_kwh=320.0, battery_soc_percent=88.0, status="ACTIVE")
    v_diesel = Vehicle(operator_id=op.id, registration_plate="RV-DS-1", fuel_type="diesel", is_ev=False, status="ACTIVE")
    db_session.add_all([v_ev_low, v_ev_high, v_diesel])
    db_session.flush()

    db_session.add_all([
        Bus(vehicle_id=v_ev_low.id, bus_code="BUS-EV-LOW"),
        Bus(vehicle_id=v_ev_high.id, bus_code="BUS-EV-HI"),
        Bus(vehicle_id=v_diesel.id, bus_code="BUS-DS-1"),
    ])
    db_session.commit()

    op_headers = {"Authorization": "Bearer operator-token"}
    pax_headers = {"Authorization": "Bearer passenger-token"}

    # Passenger cannot access operator EV status
    assert client.get("/api/v1/green/ev/status", headers=pax_headers).status_code == 403

    status_res = client.get("/api/v1/green/ev/status", headers=op_headers)
    assert status_res.status_code == 200
    assert len(status_res.json()) == 2
    assert status_res.json()[0]["available_for_dispatch"] is True
    assert status_res.json()[1]["available_for_dispatch"] is False

    # EV prioritization picks BUS-EV-HI (88% SoC) over BUS-EV-LOW (18% SoC)
    assign_res = client.post(
        "/api/v1/green/ev/assign",
        headers=op_headers,
        json={"route_id": route.id, "min_soc_percent": 25.0},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["bus_code"] == "BUS-EV-HI"

    # Non-EV energy log rejected
    bad_log = client.post(
        "/api/v1/green/ev/energy-logs",
        headers=op_headers,
        json={"vehicle_id": v_diesel.id, "energy_consumed_kwh": 10.0, "distance_km": 8.0},
    )
    assert bad_log.status_code == 409

    # Valid EV energy log updates SoC and analytics
    ok_log = client.post(
        "/api/v1/green/ev/energy-logs",
        headers=op_headers,
        json={
            "vehicle_id": v_ev_high.id,
            "route_id": route.id,
            "energy_consumed_kwh": 14.4,
            "distance_km": 12.0,
            "soc_start_percent": 88.0,
            "soc_end_percent": 83.5,
        },
    )
    assert ok_log.status_code == 201

    analytics = client.get("/api/v1/green/ev/analytics", headers=op_headers)
    assert analytics.status_code == 200
    a_body = analytics.json()
    assert a_body["total_fleet_vehicles"] == 3
    assert a_body["total_ev_vehicles"] == 2
    assert a_body["total_energy_kwh"] == 14.4
    assert a_body["avg_kwh_per_km"] == 1.2
