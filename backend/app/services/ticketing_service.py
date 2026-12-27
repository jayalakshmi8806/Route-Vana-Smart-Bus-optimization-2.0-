"""Business logic for deterministic fare quotes, HMAC-signed QR payloads, and atomic redemption."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Tuple

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, RouteVanaError
from app.models.transit import BusStop, Route, RouteStop


def calculate_ticket_fare(
    db: Session,
    route_id: str,
    origin_stop_id: str,
    destination_stop_id: str,
) -> Tuple[Route, BusStop, BusStop, int, float]:
    """Compute deterministic fare based on route base_fare and stop traversal count."""
    if origin_stop_id == destination_stop_id:
        raise ConflictError("Origin and destination stops must differ.", code="SAME_ORIGIN_DESTINATION")

    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{route_id}' not found.", code="ROUTE_NOT_FOUND")

    origin = db.query(BusStop).filter(BusStop.id == origin_stop_id).first()
    dest = db.query(BusStop).filter(BusStop.id == destination_stop_id).first()
    if origin is None or dest is None:
        raise NotFoundError("Origin or destination stop not found.", code="STOP_NOT_FOUND")

    rs_origin = (
        db.query(RouteStop)
        .filter(RouteStop.route_id == route.id, RouteStop.stop_id == origin.id)
        .first()
    )
    rs_dest = (
        db.query(RouteStop)
        .filter(RouteStop.route_id == route.id, RouteStop.stop_id == dest.id)
        .first()
    )

    if rs_origin is not None and rs_dest is not None:
        stops_traversed = max(1, abs(rs_dest.stop_sequence - rs_origin.stop_sequence))
    else:
        stops_traversed = 2

    fare = round(route.base_fare + max(0, stops_traversed - 1) * 0.25, 2)
    return route, origin, dest, stops_traversed, fare


def generate_ticket_code() -> str:
    token = secrets.token_hex(4).upper()
    return f"RV-TKT-{token}"


def sign_qr_payload(
    ticket_id: str,
    ticket_code: str,
    route_id: str,
    user_id: str,
    expires_at: datetime,
    signing_secret: str,
) -> Tuple[str, str]:
    """Build an HMAC-SHA256 signed QR payload string and return (qr_payload, sha256_hash)."""
    claims = {
        "tid": ticket_id,
        "code": ticket_code,
        "rid": route_id,
        "uid": user_id,
        "exp": int(expires_at.timestamp()),
        "nonce": secrets.token_hex(6),
    }
    encoded_claims = base64.urlsafe_b64encode(
        json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).decode("ascii")

    sig = hmac.new(
        signing_secret.encode("utf-8"),
        encoded_claims.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    qr_payload = f"RV1.{encoded_claims}.{sig}"
    payload_hash = hashlib.sha256(qr_payload.encode("utf-8")).hexdigest()
    return qr_payload, payload_hash


def verify_qr_payload(qr_payload: str, signing_secret: str) -> Tuple[Dict[str, object], str]:
    """Verify QR format and HMAC-SHA256 signature; return (claims_dict, payload_hash)."""
    parts = qr_payload.strip().split(".")
    if len(parts) != 3 or parts[0] != "RV1":
        raise RouteVanaError(code="INVALID_QR_FORMAT", message="Malformed QR ticket payload.", status_code=400)

    encoded_claims, provided_sig = parts[1], parts[2]
    expected_sig = hmac.new(
        signing_secret.encode("utf-8"),
        encoded_claims.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(provided_sig, expected_sig):
        raise RouteVanaError(code="INVALID_QR_SIGNATURE", message="QR ticket signature verification failed.", status_code=400)

    try:
        claims_bytes = base64.urlsafe_b64decode(encoded_claims.encode("ascii"))
        claims = json.loads(claims_bytes.decode("utf-8"))
    except Exception as exc:
        raise RouteVanaError(code="INVALID_QR_FORMAT", message="Corrupted QR payload claims.", status_code=400) from exc

    payload_hash = hashlib.sha256(qr_payload.strip().encode("utf-8")).hexdigest()
    return claims, payload_hash


def default_ticket_expiry(ttl_minutes: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)
