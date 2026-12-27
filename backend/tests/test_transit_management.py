"""Integration tests for Phase 4 buses, routes, stops, schedules, and seed script."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import FirebaseTokenClaims
from app.models.user import Operator, User
from tests.conftest import TEST_TOKENS


def _provision_operator(client: TestClient, db_session: Session, token: str, agency: str, lic: str) -> str:
    res = client.post("/api/v1/auth/session", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    user_id = res.json()["user"]["id"]
    user = db_session.query(User).filter(User.id == user_id).first()
    assert user is not None
    if user.operator_profile is None:
        op = Operator(user_id=user.id, agency_name=agency, license_number=lic)
        db_session.add(op)
        db_session.commit()
        db_session.refresh(op)
        return op.id
    return user.operator_profile.id


def test_stops_crud_and_geospatial_nearby_query(client: TestClient) -> None:
    op_headers = {"Authorization": "Bearer operator-token"}
    pax_headers = {"Authorization": "Bearer passenger-token"}

    # Passenger cannot create a bus stop
    forbidden = client.post(
        "/api/v1/stops",
        headers=pax_headers,
        json={"stop_code": "S-NO", "name": "Denied", "latitude": 12.97, "longitude": 77.57},
    )
    assert forbidden.status_code == 403

    s1 = client.post(
        "/api/v1/stops",
        headers=op_headers,
        json={
            "stop_code": "CS-01",
            "name": "Central Station Bay A",
            "latitude": 12.9762,
            "longitude": 77.5713,
            "wheelchair_accessible": True,
        },
    )
    assert s1.status_code == 201

    s2 = client.post(
        "/api/v1/stops",
        headers=op_headers,
        json={
            "stop_code": "CP-04",
            "name": "Civic Plaza North",
            "latitude": 12.9810,
            "longitude": 77.5845,
            "wheelchair_accessible": False,
        },
    )
    assert s2.status_code == 201

    # Duplicate stop_code rejected
    dup = client.post(
        "/api/v1/stops",
        headers=op_headers,
        json={"stop_code": "CS-01", "name": "Dup", "latitude": 12.97, "longitude": 77.57},
    )
    assert dup.status_code == 409

    # Filter accessible only
    accessible = client.get("/api/v1/stops?accessible_only=true")
    assert accessible.status_code == 200
    assert len(accessible.json()) == 1
    assert accessible.json()[0]["stop_code"] == "CS-01"

    # Nearby query near Central Station returns CS-01 first and excludes CP-04 if radius < 1500m
    nearby_tight = client.get("/api/v1/stops/nearby?lat=12.9760&lng=77.5710&radius_m=500")
    assert nearby_tight.status_code == 200
    assert [s["stop_code"] for s in nearby_tight.json()] == ["CS-01"]

    nearby_wide = client.get("/api/v1/stops/nearby?lat=12.9760&lng=77.5710&radius_m=3000")
    assert nearby_wide.status_code == 200
    assert [s["stop_code"] for s in nearby_wide.json()] == ["CS-01", "CP-04"]
    assert nearby_wide.json()[0]["distance_m"] < nearby_wide.json()[1]["distance_m"]


def test_routes_ordered_stops_and_schedules(client: TestClient) -> None:
    op_headers = {"Authorization": "Bearer operator-token"}

    stop_a = client.post(
        "/api/v1/stops",
        headers=op_headers,
        json={"stop_code": "ST-A", "name": "Origin Hub", "latitude": 12.97, "longitude": 77.57},
    ).json()
    stop_b = client.post(
        "/api/v1/stops",
        headers=op_headers,
        json={"stop_code": "ST-B", "name": "Tech Terminal", "latitude": 12.99, "longitude": 77.62},
    ).json()

    created = client.post(
        "/api/v1/routes",
        headers=op_headers,
        json={
            "route_code": "EV-12",
            "name": "Origin Hub — Tech Express",
            "origin_name": "Origin Hub",
            "destination_name": "Tech Terminal",
            "distance_km": 14.2,
            "estimated_duration_min": 28,
            "base_fare": 1.75,
            "ev_preferred": True,
            "stops": [
                {"stop_id": stop_a["id"], "stop_sequence": 1, "distance_from_start_km": 0.0, "scheduled_offset_min": 0},
                {"stop_id": stop_b["id"], "stop_sequence": 2, "distance_from_start_km": 14.2, "scheduled_offset_min": 28},
            ],
        },
    )
    assert created.status_code == 201
    route_id = created.json()["id"]
    assert [s["stop_name"] for s in created.json()["stops"]] == ["Origin Hub", "Tech Terminal"]

    # Bad schedule format rejected
    bad_sched = client.post(
        "/api/v1/schedules",
        headers=op_headers,
        json={"route_id": route_id, "departure_time": "25:99:00", "headway_minutes": 15},
    )
    assert bad_sched.status_code == 422

    sched = client.post(
        "/api/v1/schedules",
        headers=op_headers,
        json={"route_id": route_id, "day_type": "WEEKDAY", "departure_time": "07:30:00", "headway_minutes": 15},
    )
    assert sched.status_code == 201

    search = client.get("/api/v1/routes?q=Tech&ev_only=true")
    assert search.status_code == 200
    assert len(search.json()) == 1
    assert search.json()[0]["departure_times"] == ["07:30"]

    detail = client.get(f"/api/v1/routes/{route_id}")
    assert detail.status_code == 200
    assert len(detail.json()["schedules"]) == 1

    # Duplicate stop sequence rejected
    dup_seq = client.put(
        f"/api/v1/routes/{route_id}/stops",
        headers=op_headers,
        json=[
            {"stop_id": stop_a["id"], "stop_sequence": 1},
            {"stop_id": stop_b["id"], "stop_sequence": 1},
        ],
    )
    assert dup_seq.status_code == 409


def test_buses_ev_registration_and_operator_isolation(client: TestClient, db_session: Session) -> None:
    _provision_operator(client, db_session, "operator-token", "Metro Transit", "LIC-OP-1")

    TEST_TOKENS["operator-2-token"] = FirebaseTokenClaims(
        uid="fb-operator-2",
        email="op2@routevana.example",
        phone_number=None,
        full_name="Second Ops",
        sign_in_provider="password",
        email_verified=True,
        role_claim="operator",
    )
    _provision_operator(client, db_session, "operator-2-token", "Harbor Transit", "LIC-OP-2")

    op1_headers = {"Authorization": "Bearer operator-token"}
    op2_headers = {"Authorization": "Bearer operator-2-token"}

    bus_res = client.post(
        "/api/v1/buses",
        headers=op1_headers,
        json={
            "registration_plate": "RV-EV-104",
            "bus_code": "BUS-104",
            "fuel_type": "electric",
            "battery_capacity_kwh": 320.0,
            "battery_soc_percent": 91.5,
            "capacity": 45,
        },
    )
    assert bus_res.status_code == 201
    bus_data = bus_res.json()
    assert bus_data["is_ev"] is True
    bus_id = bus_data["bus_id"]

    # Operator 2 cannot list or modify Operator 1's bus
    op2_list = client.get("/api/v1/buses", headers=op2_headers)
    assert op2_list.status_code == 200
    assert op2_list.json() == []

    cross_patch = client.patch(
        f"/api/v1/buses/{bus_id}",
        headers=op2_headers,
        json={"status": "MAINTENANCE"},
    )
    assert cross_patch.status_code == 403
    assert cross_patch.json()["error"]["code"] == "CROSS_OPERATOR_FORBIDDEN"

    # Admin can inspect and update any bus
    admin_patch = client.patch(
        f"/api/v1/buses/{bus_id}",
        headers={"Authorization": "Bearer admin-token"},
        json={"status": "CHARGING", "battery_soc_percent": 98.0},
    )
    assert admin_patch.status_code == 200
    assert admin_patch.json()["status"] == "CHARGING"
    assert admin_patch.json()["battery_soc_percent"] == 98.0


def test_seed_transit_data_is_idempotent(db_session: Session) -> None:
    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from seed_transit_data import seed_transit_data

    first = seed_transit_data(db_session)
    assert first == {"stops_created": 8, "routes_created": 2, "buses_created": 3}

    second = seed_transit_data(db_session)
    assert second == {"stops_created": 0, "routes_created": 0, "buses_created": 0}
