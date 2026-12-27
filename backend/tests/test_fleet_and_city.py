"""Integration and RBAC tests for Phase 11 RouteVana Fleet & City APIs."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_operator_network(client: TestClient) -> dict[str, str]:
    client.post("/api/v1/auth/session", headers={"Authorization": "Bearer operator-token"})
    client.post("/api/v1/auth/session", headers={"Authorization": "Bearer driver-token"})
    client.post("/api/v1/auth/session", headers={"Authorization": "Bearer admin-token"})
    op_me = client.get("/api/v1/users/me", headers={"Authorization": "Bearer operator-token"}).json()

    stop_a = client.post(
        "/api/v1/stops",
        headers={"Authorization": "Bearer admin-token"},
        json={"stop_code": "C1-A", "name": "City Hub A", "latitude": 12.9716, "longitude": 77.5946},
    ).json()
    stop_b = client.post(
        "/api/v1/stops",
        headers={"Authorization": "Bearer admin-token"},
        json={"stop_code": "C1-B", "name": "Eco Park B", "latitude": 12.9810, "longitude": 77.6100},
    ).json()
    route = client.post(
        "/api/v1/routes",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "route_code": "CT-11",
            "name": "City Hub to Eco Park",
            "origin_name": "City Hub A",
            "destination_name": "Eco Park B",
            "distance_km": 8.4,
            "estimated_duration_min": 22,
            "base_fare": 2.0,
            "ev_preferred": True,
            "stops": [
                {"stop_id": stop_a["id"], "stop_sequence": 1, "distance_from_start_km": 0.0, "scheduled_offset_min": 0},
                {"stop_id": stop_b["id"], "stop_sequence": 2, "distance_from_start_km": 8.4, "scheduled_offset_min": 22},
            ],
        },
    ).json()

    # Promote/ensure operator profile exists for operator-token if auto-created without Operator row
    return {"operator_user_id": op_me["id"], "route_id": route["id"], "stop_a_id": stop_a["id"], "stop_b_id": stop_b["id"]}


def _ensure_operator_and_driver_profiles(client: TestClient, op_user_id: str) -> dict[str, str]:
    users = client.get("/api/v1/users", headers={"Authorization": "Bearer admin-token"}).json()
    driver_user = next(u for u in users if u["email"] == "driver1@routevana.example")

    client.post(
        f"/api/v1/users/{op_user_id}/role",
        headers={"Authorization": "Bearer admin-token"},
        json={"role": "operator", "agency_name": "Metro Transit Ops", "license_number": "LIC-MTO-11"},
    )
    client.post(
        f"/api/v1/users/{driver_user['id']}/role",
        headers={"Authorization": "Bearer admin-token"},
        json={"role": "driver", "driver_license_no": "DRV-1101"},
    )
    operators = client.get("/api/v1/city/operators", headers={"Authorization": "Bearer admin-token"}).json()
    drivers = client.get("/api/v1/fleet/drivers", headers={"Authorization": "Bearer admin-token"}).json()
    return {"operator_id": operators[0]["operator_id"], "driver_id": drivers[0]["driver_id"]}


def test_fleet_overview_maintenance_load_and_schedule_workflow(client: TestClient) -> None:
    net = _seed_operator_network(client)
    ids = _ensure_operator_and_driver_profiles(client, net["operator_user_id"])

    bus = client.post(
        "/api/v1/buses",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "registration_plate": "RV-EV-110",
            "bus_code": "EV-110",
            "fuel_type": "electric",
            "is_ev": True,
            "battery_capacity_kwh": 320.0,
            "battery_soc_percent": 86.0,
            "capacity": 48,
            "current_route_id": net["route_id"],
            "current_driver_id": ids["driver_id"],
        },
    )
    assert bus.status_code == 201, bus.text
    bus_data = bus.json()

    sched = client.post(
        "/api/v1/schedules",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "route_id": net["route_id"],
            "bus_id": bus_data["bus_id"],
            "day_type": "WEEKDAY",
            "departure_time": "08:30:00",
            "headway_minutes": 12,
        },
    )
    assert sched.status_code == 201
    sched_patch = client.patch(
        f"/api/v1/schedules/{sched.json()['id']}",
        headers={"Authorization": "Bearer operator-token"},
        json={"headway_minutes": 10},
    )
    assert sched_patch.status_code == 200
    assert sched_patch.json()["headway_minutes"] == 10

    # Create OPEN maintenance record that flips vehicle status to MAINTENANCE
    maint = client.post(
        "/api/v1/fleet/maintenance",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "vehicle_id": bus_data["vehicle_id"],
            "service_type": "Battery Thermal Check",
            "description": "Scheduled coolant flush and cell balance audit.",
            "status": "OPEN",
            "set_vehicle_maintenance": True,
        },
    )
    assert maint.status_code == 201
    maint_id = maint.json()["id"]

    overview = client.get("/api/v1/fleet/overview", headers={"Authorization": "Bearer operator-token"})
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["total_vehicles"] == 1
    assert ov["maintenance_vehicles"] == 1
    assert ov["open_maintenance_count"] == 1

    # Complete maintenance -> restores vehicle status to ACTIVE
    done = client.patch(
        f"/api/v1/fleet/maintenance/{maint_id}",
        headers={"Authorization": "Bearer operator-token"},
        json={"status": "COMPLETED"},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "COMPLETED"

    # Record passenger load via assigned driver and fetch load history as operator
    load_res = client.post(
        "/api/v1/fleet/passenger-loads",
        headers={"Authorization": "Bearer driver-token"},
        json={
            "vehicle_id": bus_data["vehicle_id"],
            "route_id": net["route_id"],
            "stop_id": net["stop_a_id"],
            "boardings": 24,
            "alightings": 2,
            "occupancy_count": 24,
            "data_source": "observed",
        },
    )
    assert load_res.status_code == 201
    assert load_res.json()["occupancy_ratio"] == 0.5

    loads = client.get("/api/v1/fleet/passenger-loads", headers={"Authorization": "Bearer operator-token"})
    assert loads.status_code == 200
    assert len(loads.json()) == 1

    # Passenger cannot access fleet overview
    denied = client.get("/api/v1/fleet/overview", headers={"Authorization": "Bearer passenger-token"})
    assert denied.status_code == 403


def test_city_analytics_operator_management_and_service_alerts(client: TestClient) -> None:
    net = _seed_operator_network(client)
    ids = _ensure_operator_and_driver_profiles(client, net["operator_user_id"])

    bus = client.post(
        "/api/v1/buses",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "registration_plate": "RV-CITY-01",
            "bus_code": "CT-EV01",
            "fuel_type": "electric",
            "is_ev": True,
            "battery_capacity_kwh": 300.0,
            "battery_soc_percent": 90.0,
            "capacity": 40,
            "current_route_id": net["route_id"],
        },
    ).json()

    # Record simulated GPS location so city analytics distinguishes simulated vs device GPS
    gps = client.post(
        "/api/v1/tracking/location",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "vehicle_id": bus["vehicle_id"],
            "route_id": net["route_id"],
            "latitude": 12.975,
            "longitude": 77.600,
            "speed_kmh": 28.0,
            "is_simulated": True,
        },
    )
    assert gps.status_code == 201

    alert = client.post(
        "/api/v1/notifications/alerts",
        headers={"Authorization": "Bearer admin-token"},
        json={
            "category": "SERVICE_ALERT",
            "title": "Green Corridor Priority Active",
            "body": "Signal priority active on Route CT-11 through 20:00.",
        },
    )
    assert alert.status_code == 201

    # Operator cannot access Admin-only city analytics
    op_denied = client.get("/api/v1/analytics/city", headers={"Authorization": "Bearer operator-token"})
    assert op_denied.status_code == 403

    city = client.get("/api/v1/analytics/city", headers={"Authorization": "Bearer admin-token"})
    assert city.status_code == 200
    payload = city.json()
    assert payload["total_operators"] == 1
    assert payload["total_vehicles"] == 1
    assert payload["ev_vehicles"] == 1
    assert payload["simulated_gps_count"] == 1
    assert payload["device_gps_count"] == 0
    assert len(payload["traffic_segments"]) == 1
    assert len(payload["recent_alerts"]) == 1
    assert "estimate" in payload["emission_estimate_note"].lower()

    op_patch = client.patch(
        f"/api/v1/city/operators/{ids['operator_id']}",
        headers={"Authorization": "Bearer admin-token"},
        json={"region_code": "SOUTH-ZONE", "is_active": True},
    )
    assert op_patch.status_code == 200
    assert op_patch.json()["region_code"] == "SOUTH-ZONE"

    alerts_public = client.get("/api/v1/notifications/alerts")
    assert alerts_public.status_code == 200
    assert alerts_public.json()[0]["title"] == "Green Corridor Priority Active"
