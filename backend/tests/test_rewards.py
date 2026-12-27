"""Integration tests for Phase 10 Eco-Points, anti-fraud rules, and reward redemptions."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.transit import BusStop, Route, RouteStop


def _seed_ev_route_and_ticket(client: TestClient, db_session: Session):
    s1 = BusStop(stop_code="ECO-1", name="Origin", latitude=12.97, longitude=77.57)
    s2 = BusStop(stop_code="ECO-2", name="Green Hub", latitude=12.99, longitude=77.60)
    db_session.add_all([s1, s2])
    db_session.flush()

    route = Route(
        route_code="EV-12",
        name="Eco Corridor",
        origin_name="Origin",
        destination_name="Green Hub",
        distance_km=12.0,
        estimated_duration_min=24,
        base_fare=1.50,
        ev_preferred=True,
    )
    db_session.add(route)
    db_session.flush()
    db_session.add_all([
        RouteStop(route_id=route.id, stop_id=s1.id, stop_sequence=1, distance_from_start_km=0.0, scheduled_offset_min=0),
        RouteStop(route_id=route.id, stop_id=s2.id, stop_sequence=2, distance_from_start_km=12.0, scheduled_offset_min=24),
    ])
    db_session.commit()

    pax_headers = {"Authorization": "Bearer passenger-token"}
    pay = client.post(
        "/api/v1/payments/checkout",
        headers=pax_headers,
        json={"route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s2.id},
    ).json()
    tkt = client.post(
        "/api/v1/tickets",
        headers=pax_headers,
        json={"payment_id": pay["id"], "route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s2.id},
    ).json()
    return tkt


def test_eco_points_require_validated_journey_and_prevent_duplicate_claims(
    client: TestClient,
    db_session: Session,
) -> None:
    tkt = _seed_ev_route_and_ticket(client, db_session)
    pax_headers = {"Authorization": "Bearer passenger-token"}
    drv_headers = {"Authorization": "Bearer driver-token"}

    # Balance starts at 0 (no reward for simply signing in / opening app)
    initial_bal = client.get("/api/v1/rewards/balance", headers=pax_headers)
    assert initial_bal.status_code == 200
    assert initial_bal.json()["balance"] == 0

    # Unvalidated ACTIVE ticket rejected
    unvalidated = client.post(
        "/api/v1/rewards/journeys/claim",
        headers=pax_headers,
        json={"ticket_id": tkt["id"]},
    )
    assert unvalidated.status_code == 409
    assert unvalidated.json()["error"]["code"] == "TICKET_NOT_VALIDATED_YET"

    # Driver validates the QR ticket -> status becomes USED
    val = client.post(
        "/api/v1/tickets/validate",
        headers=drv_headers,
        json={"qr_payload": tkt["qr_payload"]},
    )
    assert val.status_code == 200

    # Another user cannot claim points for this passenger's ticket
    other_claim = client.post(
        "/api/v1/rewards/journeys/claim",
        headers={"Authorization": "Bearer passenger-google-token"},
        json={"ticket_id": tkt["id"]},
    )
    assert other_claim.status_code == 403

    # Verified passenger claims points with sustainability campaign code -> 20 + 15 (EV) + 10 (campaign) = 45
    claim = client.post(
        "/api/v1/rewards/journeys/claim",
        headers=pax_headers,
        json={"ticket_id": tkt["id"], "campaign_code": "GREEN2026"},
    )
    assert claim.status_code == 201
    c_body = claim.json()
    assert c_body["points_awarded"] == 45
    assert c_body["new_balance"] == 45
    assert c_body["estimated_co2_saved_kg"] > 0

    # Duplicate claim blocked
    dup_claim = client.post(
        "/api/v1/rewards/journeys/claim",
        headers=pax_headers,
        json={"ticket_id": tkt["id"]},
    )
    assert dup_claim.status_code == 409
    assert dup_claim.json()["error"]["code"] == "POINTS_ALREADY_AWARDED"


def test_reward_catalogue_and_redemption_workflow(client: TestClient, db_session: Session) -> None:
    tkt = _seed_ev_route_and_ticket(client, db_session)
    pax_headers = {"Authorization": "Bearer passenger-token"}
    drv_headers = {"Authorization": "Bearer driver-token"}
    admin_headers = {"Authorization": "Bearer admin-token"}

    client.post("/api/v1/tickets/validate", headers=drv_headers, json={"qr_payload": tkt["qr_payload"]})
    client.post("/api/v1/rewards/journeys/claim", headers=pax_headers, json={"ticket_id": tkt["id"]})  # 35 pts

    # Passenger cannot create catalogue items
    assert client.post(
        "/api/v1/rewards/catalogue",
        headers=pax_headers,
        json={"title": "Denied", "description": "Denied desc", "points_cost": 10, "partner_name": "Self"},
    ).status_code == 403

    r_cheap = client.post(
        "/api/v1/rewards/catalogue",
        headers=admin_headers,
        json={
            "title": "Single Ride Discount",
            "description": "50% off next EV bus fare",
            "points_cost": 25,
            "partner_name": "RouteVana Transit",
        },
    ).json()
    r_expensive = client.post(
        "/api/v1/rewards/catalogue",
        headers=admin_headers,
        json={
            "title": "Monthly Eco Pass",
            "description": "Unlimited green corridor rides",
            "points_cost": 500,
            "partner_name": "RouteVana Transit",
        },
    ).json()

    cat = client.get("/api/v1/rewards/catalogue")
    assert cat.status_code == 200
    assert len(cat.json()) == 2

    # Insufficient points rejected
    too_expensive = client.post(
        "/api/v1/rewards/redeem",
        headers=pax_headers,
        json={"reward_id": r_expensive["id"]},
    )
    assert too_expensive.status_code == 409
    assert too_expensive.json()["error"]["code"] == "INSUFFICIENT_ECO_POINTS"

    # Successful redemption deducts balance and issues voucher
    redeem = client.post(
        "/api/v1/rewards/redeem",
        headers=pax_headers,
        json={"reward_id": r_cheap["id"]},
    )
    assert redeem.status_code == 201
    assert redeem.json()["points_spent"] == 25
    assert redeem.json()["new_balance"] == 10
    assert redeem.json()["voucher_code"].startswith("RV-RWD-")

    bal = client.get("/api/v1/rewards/balance", headers=pax_headers).json()
    assert bal["balance"] == 10
    assert len(bal["ledger"]) == 2
    assert len(client.get("/api/v1/rewards/redemptions", headers=pax_headers).json()) == 1
