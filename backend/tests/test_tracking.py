"""Integration tests for Phase 5 real-time GPS tracking, simulator isolation, and WebSockets."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_db
from app.core.security import get_token_verifier
from app.main import create_app
from app.models.fleet import Bus, Vehicle
from app.models.transit import BusStop, Route, RouteStop
from app.models.user import Driver, Operator, User
from tests.conftest import fake_verify_token


def _setup_fleet_and_route(client: TestClient, db_session: Session):
    op_res = client.post("/api/v1/auth/session", headers={"Authorization": "Bearer operator-token"})
    op_user_id = op_res.json()["user"]["id"]
    op = Operator(user_id=op_user_id, agency_name="City Bus Co", license_number="LIC-TRK-1")
    db_session.add(op)
    db_session.flush()

    drv_res = client.post("/api/v1/auth/session", headers={"Authorization": "Bearer driver-token"})
    drv_user_id = drv_res.json()["user"]["id"]
    drv = Driver(user_id=drv_user_id, operator_id=op.id, driver_license_no="DRV-101")
    db_session.add(drv)
    db_session.flush()

    s1 = BusStop(stop_code="TRK-1", name="Alpha Stop", latitude=12.9700, longitude=77.5700)
    s2 = BusStop(stop_code="TRK-2", name="Beta Stop", latitude=12.9800, longitude=77.5800)
    s3 = BusStop(stop_code="TRK-3", name="Gamma Stop", latitude=12.9900, longitude=77.5900)
    db_session.add_all([s1, s2, s3])
    db_session.flush()

    route = Route(
        route_code="EV-50",
        name="Alpha — Gamma Corridor",
        origin_name="Alpha Stop",
        destination_name="Gamma Stop",
        distance_km=4.5,
        estimated_duration_min=15,
        base_fare=1.5,
        ev_preferred=True,
    )
    db_session.add(route)
    db_session.flush()

    db_session.add_all([
        RouteStop(route_id=route.id, stop_id=s1.id, stop_sequence=1, distance_from_start_km=0.0, scheduled_offset_min=0),
        RouteStop(route_id=route.id, stop_id=s2.id, stop_sequence=2, distance_from_start_km=2.2, scheduled_offset_min=7),
        RouteStop(route_id=route.id, stop_id=s3.id, stop_sequence=3, distance_from_start_km=4.5, scheduled_offset_min=15),
    ])

    vehicle = Vehicle(
        operator_id=op.id,
        registration_plate="RV-TRK-50",
        fuel_type="electric",
        is_ev=True,
        capacity=40,
        status="ACTIVE",
    )
    db_session.add(vehicle)
    db_session.flush()

    bus = Bus(
        vehicle_id=vehicle.id,
        bus_code="BUS-50",
        current_route_id=route.id,
        current_driver_id=drv.id,
    )
    db_session.add(bus)
    db_session.commit()
    return vehicle, route, drv


def test_assigned_driver_gps_update_and_live_queries(client: TestClient, db_session: Session) -> None:
    vehicle, route, _drv = _setup_fleet_and_route(client, db_session)
    driver_headers = {"Authorization": "Bearer driver-token"}

    # Passenger cannot post vehicle location
    pax_denied = client.post(
        "/api/v1/tracking/location",
        headers={"Authorization": "Bearer passenger-token"},
        json={"vehicle_id": vehicle.id, "latitude": 12.971, "longitude": 77.571},
    )
    assert pax_denied.status_code == 403

    # Driver cannot spoof simulated data flag
    sim_denied = client.post(
        "/api/v1/tracking/location",
        headers=driver_headers,
        json={"vehicle_id": vehicle.id, "latitude": 12.971, "longitude": 77.571, "is_simulated": True},
    )
    assert sim_denied.status_code == 403
    assert sim_denied.json()["error"]["code"] == "SIMULATED_DATA_FORBIDDEN_FOR_DRIVER"

    # Driver submits real GPS near Alpha Stop -> computes next stop Beta Stop
    ok = client.post(
        "/api/v1/tracking/location",
        headers=driver_headers,
        json={
            "vehicle_id": vehicle.id,
            "latitude": 12.9702,
            "longitude": 77.5702,
            "speed_kmh": 30.0,
            "heading_deg": 45.0,
            "occupancy_count": 12,
            "is_simulated": False,
        },
    )
    assert ok.status_code == 201
    body = ok.json()
    assert body["data_source"] == "device_gps"
    assert body["is_simulated"] is False
    assert body["next_stop_name"] == "Beta Stop"
    assert body["occupancy_level"] == "LOW"
    assert body["estimated_eta_minutes"] is not None

    # Latest vehicle endpoint
    latest = client.get(f"/api/v1/tracking/vehicles/{vehicle.id}")
    assert latest.status_code == 200
    assert latest.json()["bus_code"] == "BUS-50"

    # Live route vehicles endpoint
    live = client.get(f"/api/v1/tracking/routes/{route.id}/live")
    assert live.status_code == 200
    assert len(live.json()["active_vehicles"]) == 1
    assert live.json()["contains_simulated_data"] is False

    # WebSocket snapshot check
    with client.websocket_connect(f"/api/v1/ws/tracking/routes/{route.id}") as ws:
        msg = ws.receive_json()
        assert msg["event"] == "snapshot"
        assert len(msg["data"]["active_vehicles"]) == 1


def test_unassigned_driver_rejected_and_simulator_flag_respected(client: TestClient, db_session: Session) -> None:
    vehicle, _route, drv = _setup_fleet_and_route(client, db_session)
    bus = db_session.query(Bus).filter(Bus.vehicle_id == vehicle.id).first()
    assert bus is not None
    bus.current_driver_id = None
    db_session.commit()

    unassigned = client.post(
        "/api/v1/tracking/location",
        headers={"Authorization": "Bearer driver-token"},
        json={"vehicle_id": vehicle.id, "latitude": 12.975, "longitude": 77.575, "is_simulated": False},
    )
    assert unassigned.status_code == 403
    assert unassigned.json()["error"]["code"] == "DRIVER_NOT_ASSIGNED_TO_VEHICLE"

    # Admin can emit simulated telemetry when GPS_SIMULATOR_ENABLED=True
    sim_ok = client.post(
        "/api/v1/tracking/location",
        headers={"Authorization": "Bearer admin-token"},
        json={"vehicle_id": vehicle.id, "latitude": 12.980, "longitude": 77.580, "is_simulated": True},
    )
    assert sim_ok.status_code == 201
    assert sim_ok.json()["data_source"] == "dev_gps_simulator"
    assert sim_ok.json()["is_simulated"] is True


def test_simulator_blocked_when_disabled_in_settings(db_session: Session) -> None:
    no_sim_settings = Settings(
        APP_ENV="test",
        DATABASE_URL="sqlite:///:memory:",
        QR_SIGNING_SECRET="test-secret-123",
        GPS_SIMULATOR_ENABLED=False,
    )
    def _override_db():
        yield db_session

    app = create_app(custom_settings=no_sim_settings)
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_token_verifier] = lambda: fake_verify_token

    with TestClient(app) as c:
        vehicle, _route, _drv = _setup_fleet_and_route(c, db_session)
        blocked = c.post(
            "/api/v1/tracking/location",
            headers={"Authorization": "Bearer admin-token"},
            json={"vehicle_id": vehicle.id, "latitude": 12.980, "longitude": 77.580, "is_simulated": True},
        )
        assert blocked.status_code == 403
        assert blocked.json()["error"]["code"] == "SIMULATOR_DISABLED"


def test_dev_gps_simulator_interpolates_deterministically(client: TestClient, db_session: Session) -> None:
    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from dev_gps_simulator import step_simulated_vehicles

    _setup_fleet_and_route(client, db_session)
    step0 = step_simulated_vehicles(db_session, step_index=0)
    step1 = step_simulated_vehicles(db_session, step_index=1)
    assert len(step0) == 1
    assert step0[0]["is_simulated"] is True
    assert step0[0]["latitude"] != step1[0]["latitude"]
