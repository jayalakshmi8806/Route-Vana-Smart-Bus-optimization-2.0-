"""Phase 12 End-to-End System Workflow Tests across Passenger, Driver, Operator, and City Admin roles."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _bootstrap_network(client: TestClient) -> dict[str, str]:
    for token in ("passenger-token", "driver-token", "operator-token", "admin-token"):
        res = client.post("/api/v1/auth/session", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200

    users = client.get("/api/v1/users", headers={"Authorization": "Bearer admin-token"}).json()
    op_user = next(u for u in users if u["email"] == "operator1@routevana.example")
    drv_user = next(u for u in users if u["email"] == "driver1@routevana.example")

    client.post(
        f"/api/v1/users/{op_user['id']}/role",
        headers={"Authorization": "Bearer admin-token"},
        json={"role": "operator", "agency_name": "E2E Metro Transit", "license_number": "LIC-E2E-01"},
    )
    client.post(
        f"/api/v1/users/{drv_user['id']}/role",
        headers={"Authorization": "Bearer admin-token"},
        json={"role": "driver", "driver_license_no": "DRV-E2E-01"},
    )

    stop_1 = client.post(
        "/api/v1/stops",
        headers={"Authorization": "Bearer admin-token"},
        json={"stop_code": "E2E-1", "name": "Central Hub", "latitude": 12.9716, "longitude": 77.5946},
    ).json()
    stop_2 = client.post(
        "/api/v1/stops",
        headers={"Authorization": "Bearer admin-token"},
        json={"stop_code": "E2E-2", "name": "Eco Campus", "latitude": 12.9860, "longitude": 77.6120},
    ).json()

    route = client.post(
        "/api/v1/routes",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "route_code": "RV-E2E",
            "name": "Central Hub — Eco Campus",
            "origin_name": "Central Hub",
            "destination_name": "Eco Campus",
            "distance_km": 6.5,
            "estimated_duration_min": 18,
            "base_fare": 1.5,
            "ev_preferred": True,
            "stops": [
                {"stop_id": stop_1["id"], "stop_sequence": 1, "distance_from_start_km": 0.0, "scheduled_offset_min": 0},
                {"stop_id": stop_2["id"], "stop_sequence": 2, "distance_from_start_km": 6.5, "scheduled_offset_min": 18},
            ],
        },
    ).json()

    driver_id = client.get("/api/v1/fleet/drivers", headers={"Authorization": "Bearer operator-token"}).json()[0]["driver_id"]
    bus = client.post(
        "/api/v1/buses",
        headers={"Authorization": "Bearer operator-token"},
        json={
            "registration_plate": "RV-E2E-99",
            "bus_code": "EV-99",
            "fuel_type": "electric",
            "is_ev": True,
            "battery_capacity_kwh": 320.0,
            "battery_soc_percent": 92.0,
            "capacity": 48,
            "current_route_id": route["id"],
            "current_driver_id": driver_id,
        },
    ).json()

    return {
        "route_id": route["id"],
        "stop_1_id": stop_1["id"],
        "stop_2_id": stop_2["id"],
        "bus_id": bus["bus_id"],
        "vehicle_id": bus["vehicle_id"],
    }


def test_e2e_passenger_tracking_prediction_and_route_optimization(client: TestClient) -> None:
    net = _bootstrap_network(client)

    # Assigned driver sends real device GPS telemetry (not simulated)
    gps = client.post(
        "/api/v1/tracking/location",
        headers={"Authorization": "Bearer driver-token"},
        json={
            "vehicle_id": net["vehicle_id"],
            "route_id": net["route_id"],
            "latitude": 12.9760,
            "longitude": 77.6000,
            "speed_kmh": 26.0,
            "occupancy_count": 18,
            "is_simulated": False,
        },
    )
    assert gps.status_code == 201
    assert gps.json()["data_source"] == "device_gps"

    # Passenger inspects nearby stops, live route vehicles, ETA prediction, and A* recommendations
    nearby = client.get("/api/v1/stops/nearby?lat=12.9716&lng=77.5946&radius_m=1500")
    assert nearby.status_code == 200
    assert len(nearby.json()) >= 1

    live = client.get(f"/api/v1/tracking/routes/{net['route_id']}/live")
    assert live.status_code == 200
    assert live.json()["contains_simulated_data"] is False
    assert live.json()["active_vehicles"][0]["bus_code"] == "EV-99"

    pred = client.get(
        f"/api/v1/predictions/arrival?route_id={net['route_id']}&stop_id={net['stop_2_id']}&vehicle_id={net['vehicle_id']}"
    )
    assert pred.status_code == 200
    assert pred.json()["predicted_eta_minutes"] > 0

    opt = client.post(
        "/api/v1/optimization/routes/recommend",
        json={
            "origin_stop_id": net["stop_1_id"],
            "destination_stop_id": net["stop_2_id"],
            "prefer_ev": True,
            "algorithm": "astar",
        },
    )
    assert opt.status_code == 200
    assert opt.json()["recommendations"][0]["uses_ev"] is True


def test_e2e_booking_payment_qr_eco_points_and_reward_redemption(client: TestClient) -> None:
    net = _bootstrap_network(client)

    # 1. Quote + Sandbox Payment Checkout
    quote = client.post(
        "/api/v1/tickets/quote",
        json={"route_id": net["route_id"], "origin_stop_id": net["stop_1_id"], "destination_stop_id": net["stop_2_id"]},
    )
    assert quote.status_code == 200

    pay = client.post(
        "/api/v1/payments/checkout",
        headers={"Authorization": "Bearer passenger-token"},
        json={"route_id": net["route_id"], "origin_stop_id": net["stop_1_id"], "destination_stop_id": net["stop_2_id"]},
    )
    assert pay.status_code == 201
    assert pay.json()["is_sandbox"] is True

    # 2. Issue signed QR Ticket
    ticket = client.post(
        "/api/v1/tickets",
        headers={"Authorization": "Bearer passenger-token"},
        json={
            "payment_id": pay.json()["id"],
            "route_id": net["route_id"],
            "origin_stop_id": net["stop_1_id"],
            "destination_stop_id": net["stop_2_id"],
        },
    )
    assert ticket.status_code == 201
    qr_payload = ticket.json()["qr_payload"]
    ticket_id = ticket.json()["id"]

    # 3. Cannot claim Eco-Points before ticket validation
    premature = client.post(
        "/api/v1/rewards/journeys/claim",
        headers={"Authorization": "Bearer passenger-token"},
        json={"ticket_id": ticket_id},
    )
    assert premature.status_code == 409

    # 4. Driver validates ticket (single-use atomic transition -> USED)
    val = client.post(
        "/api/v1/tickets/validate",
        headers={"Authorization": "Bearer driver-token"},
        json={"qr_payload": qr_payload},
    )
    assert val.status_code == 200
    assert val.json()["status"] == "USED"

    # 5. Claim Eco-Points -> create catalogue item -> redeem voucher
    claim = client.post(
        "/api/v1/rewards/journeys/claim",
        headers={"Authorization": "Bearer passenger-token"},
        json={"ticket_id": ticket_id, "campaign_code": "GREEN2026"},
    )
    assert claim.status_code == 201
    assert claim.json()["points_awarded"] == 45  # 20 base + 15 EV + 10 campaign

    reward = client.post(
        "/api/v1/rewards/catalogue",
        headers={"Authorization": "Bearer admin-token"},
        json={"title": "EV Day Pass", "description": "Unlimited EV rides for 1 day", "points_cost": 40, "partner_name": "RouteVana"},
    ).json()

    redeem = client.post(
        "/api/v1/rewards/redeem",
        headers={"Authorization": "Bearer passenger-token"},
        json={"reward_id": reward["id"]},
    )
    assert redeem.status_code == 201
    assert redeem.json()["new_balance"] == 5


def test_e2e_operator_fleet_to_city_analytics_workflow(client: TestClient) -> None:
    net = _bootstrap_network(client)

    # Operator logs EV energy usage and passenger load
    energy = client.post(
        "/api/v1/green/ev/energy-logs",
        headers={"Authorization": "Bearer operator-token"},
        json={"vehicle_id": net["vehicle_id"], "route_id": net["route_id"], "energy_consumed_kwh": 22.5, "distance_km": 19.0, "soc_end_percent": 85.0},
    )
    assert energy.status_code == 201

    load = client.post(
        "/api/v1/fleet/passenger-loads",
        headers={"Authorization": "Bearer operator-token"},
        json={"vehicle_id": net["vehicle_id"], "route_id": net["route_id"], "boardings": 30, "alightings": 5, "occupancy_count": 25},
    )
    assert load.status_code == 201

    # Admin broadcasts alert & inspects full city-wide telemetry
    client.post(
        "/api/v1/notifications/alerts",
        headers={"Authorization": "Bearer admin-token"},
        json={"category": "EV_NOTICE", "title": "Clean Air Day", "body": "Extra EV runs active on RV-E2E."},
    )

    city = client.get("/api/v1/analytics/city", headers={"Authorization": "Bearer admin-token"})
    assert city.status_code == 200
    body = city.json()
    assert body["total_ev_energy_kwh"] == 22.5
    assert body["ev_fleet_share_percent"] == 100.0
    assert body["recent_alerts"][0]["title"] == "Clean Air Day"
