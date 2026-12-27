"""Unit and integration tests for Phase 9 RouteVana Pay: QR ticketing & payment sandbox."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.ticketing import Ticket
from app.models.transit import BusStop, Route, RouteStop


def _seed_route_for_ticketing(db_session: Session):
    s1 = BusStop(stop_code="TKT-1", name="Central", latitude=12.97, longitude=77.57)
    s2 = BusStop(stop_code="TKT-2", name="Midtown", latitude=12.98, longitude=77.58)
    s3 = BusStop(stop_code="TKT-3", name="Tech Park", latitude=12.99, longitude=77.60)
    db_session.add_all([s1, s2, s3])
    db_session.flush()

    route = Route(
        route_code="EV-12",
        name="Central — Tech Park",
        origin_name="Central",
        destination_name="Tech Park",
        distance_km=10.0,
        estimated_duration_min=22,
        base_fare=1.50,
        ev_preferred=True,
    )
    db_session.add(route)
    db_session.flush()

    db_session.add_all([
        RouteStop(route_id=route.id, stop_id=s1.id, stop_sequence=1, distance_from_start_km=0.0, scheduled_offset_min=0),
        RouteStop(route_id=route.id, stop_id=s2.id, stop_sequence=2, distance_from_start_km=5.0, scheduled_offset_min=10),
        RouteStop(route_id=route.id, stop_id=s3.id, stop_sequence=3, distance_from_start_km=10.0, scheduled_offset_min=22),
    ])
    db_session.commit()
    return route, s1, s3


def test_quote_checkout_qr_issue_validate_and_prevent_duplicate_redemption(
    client: TestClient,
    db_session: Session,
) -> None:
    route, s1, s3 = _seed_route_for_ticketing(db_session)
    pax_headers = {"Authorization": "Bearer passenger-token"}
    drv_headers = {"Authorization": "Bearer driver-token"}

    # 1. Deterministic fare quote (2 stops traversed -> 1.50 + 0.25 = 1.75)
    quote = client.post(
        "/api/v1/tickets/quote",
        json={"route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s3.id},
    )
    assert quote.status_code == 200
    assert quote.json()["fare_amount"] == 1.75
    assert quote.json()["stops_traversed"] == 2

    # 2. Payment sandbox checkout (no card details stored)
    pay = client.post(
        "/api/v1/payments/checkout",
        headers=pax_headers,
        json={"route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s3.id},
    )
    assert pay.status_code == 201
    pay_data = pay.json()
    assert pay_data["is_sandbox"] is True
    assert pay_data["amount"] == 1.75
    assert pay_data["status"] == "SUCCEEDED"

    # 3. Issue signed QR ticket
    tkt = client.post(
        "/api/v1/tickets",
        headers=pax_headers,
        json={
            "payment_id": pay_data["id"],
            "route_id": route.id,
            "origin_stop_id": s1.id,
            "destination_stop_id": s3.id,
        },
    )
    assert tkt.status_code == 201
    tkt_data = tkt.json()
    assert tkt_data["status"] == "ACTIVE"
    assert tkt_data["qr_payload"].startswith("RV1.")

    # Cannot reuse the same payment to mint a second ticket
    reuse_pay = client.post(
        "/api/v1/tickets",
        headers=pax_headers,
        json={
            "payment_id": pay_data["id"],
            "route_id": route.id,
            "origin_stop_id": s1.id,
            "destination_stop_id": s3.id,
        },
    )
    assert reuse_pay.status_code == 409
    assert reuse_pay.json()["error"]["code"] == "PAYMENT_ALREADY_USED"

    # 4. Passenger cannot validate their own ticket
    pax_validate = client.post(
        "/api/v1/tickets/validate",
        headers=pax_headers,
        json={"qr_payload": tkt_data["qr_payload"]},
    )
    assert pax_validate.status_code == 403

    # 5. Tampered QR signature rejected
    tampered_payload = tkt_data["qr_payload"][:-4] + "0000"
    tamper_res = client.post(
        "/api/v1/tickets/validate",
        headers=drv_headers,
        json={"qr_payload": tampered_payload},
    )
    assert tamper_res.status_code == 400
    assert tamper_res.json()["error"]["code"] == "INVALID_QR_SIGNATURE"

    # 6. Driver validates QR ticket once -> succeeds
    ok_val = client.post(
        "/api/v1/tickets/validate",
        headers=drv_headers,
        json={"qr_payload": tkt_data["qr_payload"]},
    )
    assert ok_val.status_code == 200
    assert ok_val.json()["valid"] is True
    assert ok_val.json()["status"] == "USED"

    # 7. Duplicate scan rejected
    dup_val = client.post(
        "/api/v1/tickets/validate",
        headers=drv_headers,
        json={"qr_payload": tkt_data["qr_payload"]},
    )
    assert dup_val.status_code == 409
    assert dup_val.json()["error"]["code"] == "TICKET_ALREADY_REDEEMED"

    # 8. Used ticket cannot be refunded
    refund_used = client.post(f"/api/v1/payments/{pay_data['id']}/refund", headers=pax_headers)
    assert refund_used.status_code == 409

    # 9. Passenger ticket & payment histories
    assert len(client.get("/api/v1/tickets/me", headers=pax_headers).json()) == 1
    assert len(client.get("/api/v1/payments/me", headers=pax_headers).json()) == 1


def test_expired_and_refunded_tickets_rejected_on_validation(
    client: TestClient,
    db_session: Session,
) -> None:
    route, s1, s3 = _seed_route_for_ticketing(db_session)
    pax_headers = {"Authorization": "Bearer passenger-token"}
    drv_headers = {"Authorization": "Bearer driver-token"}

    # Ticket 1: test expiration enforcement
    p1 = client.post(
        "/api/v1/payments/checkout",
        headers=pax_headers,
        json={"route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s3.id},
    ).json()
    t1 = client.post(
        "/api/v1/tickets",
        headers=pax_headers,
        json={"payment_id": p1["id"], "route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s3.id},
    ).json()

    db_t1 = db_session.query(Ticket).filter(Ticket.id == t1["id"]).first()
    assert db_t1 is not None
    db_t1.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    exp_res = client.post(
        "/api/v1/tickets/validate",
        headers=drv_headers,
        json={"qr_payload": t1["qr_payload"]},
    )
    assert exp_res.status_code == 409
    assert exp_res.json()["error"]["code"] == "TICKET_EXPIRED"

    # Ticket 2: test refund on unused ticket blocks subsequent validation
    p2 = client.post(
        "/api/v1/payments/checkout",
        headers=pax_headers,
        json={"route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s3.id},
    ).json()
    t2 = client.post(
        "/api/v1/tickets",
        headers=pax_headers,
        json={"payment_id": p2["id"], "route_id": route.id, "origin_stop_id": s1.id, "destination_stop_id": s3.id},
    ).json()

    refund = client.post(f"/api/v1/payments/{p2['id']}/refund", headers=pax_headers)
    assert refund.status_code == 200
    assert refund.json()["refund_status"] == "REFUNDED"
    assert refund.json()["ticket_status"] == "REFUNDED"

    val_refunded = client.post(
        "/api/v1/tickets/validate",
        headers=drv_headers,
        json={"qr_payload": t2["qr_payload"]},
    )
    assert val_refunded.status_code == 409
    assert val_refunded.json()["error"]["code"] == "TICKET_REFUNDED"
