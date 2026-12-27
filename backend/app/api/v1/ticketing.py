"""RouteVana Pay endpoints: fare quotes, payment sandbox checkout, QR tickets & validation."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError
from app.core.security import UserRole, get_current_user, require_roles
from app.models.ticketing import Payment, Ticket
from app.models.user import User
from app.schemas.ticketing import (
    PaymentCheckoutRequest,
    PaymentResponse,
    RefundResponse,
    TicketCreateRequest,
    TicketQuoteRequest,
    TicketQuoteResponse,
    TicketResponse,
    TicketValidateRequest,
    TicketValidateResponse,
)
from app.services.ticketing_service import (
    calculate_ticket_fare,
    default_ticket_expiry,
    generate_ticket_code,
    sign_qr_payload,
    verify_qr_payload,
)

router = APIRouter(tags=["tickets", "payments"])


@router.post("/tickets/quote", response_model=TicketQuoteResponse)
def quote_ticket_fare(
    payload: TicketQuoteRequest,
    db: Session = Depends(get_db),
) -> TicketQuoteResponse:
    route, origin, dest, stops_traversed, fare = calculate_ticket_fare(
        db,
        payload.route_id,
        payload.origin_stop_id,
        payload.destination_stop_id,
    )
    return TicketQuoteResponse(
        route_id=route.id,
        route_code=route.route_code,
        origin_stop_id=origin.id,
        origin_stop_name=origin.name,
        destination_stop_id=dest.id,
        destination_stop_name=dest.name,
        stops_traversed=stops_traversed,
        fare_amount=fare,
    )


@router.post("/payments/checkout", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def checkout_payment_sandbox(
    payload: PaymentCheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaymentResponse:
    """Create a server-side sandbox payment record. Never accepts or stores raw card PAN/CVV."""
    _route, _origin, _dest, _stops, fare = calculate_ticket_fare(
        db,
        payload.route_id,
        payload.origin_stop_id,
        payload.destination_stop_id,
    )
    is_sandbox = settings.PAYMENT_SANDBOX_MODE
    provider = "routevana_sandbox" if is_sandbox else "stripe"
    gateway_ref = f"{'SBX' if is_sandbox else 'PAY'}-{secrets.token_hex(6).upper()}"

    payment = Payment(
        user_id=current_user.id,
        gateway_provider=provider,
        gateway_reference=gateway_ref,
        is_sandbox=is_sandbox,
        amount=fare,
        currency="USD",
        status="SUCCEEDED",
        refund_status="NONE",
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return PaymentResponse.model_validate(payment)


@router.post("/tickets", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def issue_qr_ticket(
    payload: TicketCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TicketResponse:
    payment = db.query(Payment).filter(Payment.id == payload.payment_id).first()
    if payment is None:
        raise NotFoundError(f"Payment '{payload.payment_id}' not found.", code="PAYMENT_NOT_FOUND")
    if payment.user_id != current_user.id:
        raise AuthorizationError("Cannot issue ticket for another user's payment.", code="PAYMENT_OWNERSHIP_MISMATCH")
    if payment.status != "SUCCEEDED" or payment.refund_status != "NONE":
        raise ConflictError("Payment is not eligible for ticket issuance.", code="PAYMENT_NOT_ELIGIBLE")

    already_issued = db.query(Ticket).filter(Ticket.payment_id == payment.id).first()
    if already_issued is not None:
        raise ConflictError("A ticket has already been issued for this payment.", code="PAYMENT_ALREADY_USED")

    route, origin, dest, _stops, fare = calculate_ticket_fare(
        db,
        payload.route_id,
        payload.origin_stop_id,
        payload.destination_stop_id,
    )
    if abs(payment.amount - fare) > 0.01:
        raise ConflictError("Payment amount does not match route fare.", code="FARE_MISMATCH")

    expires_at = default_ticket_expiry(payload.ttl_minutes)
    ticket_code = generate_ticket_code()
    ticket = Ticket(
        user_id=current_user.id,
        payment_id=payment.id,
        route_id=route.id,
        origin_stop_id=origin.id,
        destination_stop_id=dest.id,
        ticket_code=ticket_code,
        qr_payload_hash="pending",
        fare_amount=fare,
        status="ACTIVE",
        expires_at=expires_at,
    )
    db.add(ticket)
    db.flush()

    qr_payload, payload_hash = sign_qr_payload(
        ticket_id=ticket.id,
        ticket_code=ticket.ticket_code,
        route_id=route.id,
        user_id=current_user.id,
        expires_at=expires_at,
        signing_secret=settings.QR_SIGNING_SECRET,
    )
    ticket.qr_payload_hash = payload_hash
    db.commit()
    db.refresh(ticket)

    resp = TicketResponse.model_validate(ticket)
    resp.qr_payload = qr_payload
    resp.is_sandbox = payment.is_sandbox
    return resp


@router.post("/tickets/validate", response_model=TicketValidateResponse)
def validate_qr_ticket(
    payload: TicketValidateRequest,
    _validator: User = Depends(require_roles(UserRole.DRIVER, UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TicketValidateResponse:
    """Verify cryptographic QR signature, expiration, and atomically redeem ticket once."""
    claims, payload_hash = verify_qr_payload(payload.qr_payload, settings.QR_SIGNING_SECRET)
    ticket_id = str(claims.get("tid", ""))

    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if ticket is None or ticket.qr_payload_hash != payload_hash:
        raise NotFoundError("Ticket not found or QR payload mismatch.", code="TICKET_NOT_FOUND")

    now_utc = datetime.now(timezone.utc)
    expires_at = ticket.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if ticket.status == "REFUNDED":
        raise ConflictError("Ticket has been refunded and cannot be used.", code="TICKET_REFUNDED")
    if ticket.status == "USED":
        raise ConflictError("Duplicate redemption blocked: ticket was already used.", code="TICKET_ALREADY_REDEEMED")
    if ticket.status == "EXPIRED" or expires_at <= now_utc:
        ticket.status = "EXPIRED"
        db.commit()
        raise ConflictError("QR ticket has expired.", code="TICKET_EXPIRED")

    # Atomic status transition prevents concurrent duplicate redemption
    updated_rows = (
        db.query(Ticket)
        .filter(Ticket.id == ticket.id, Ticket.status == "ACTIVE")
        .update({"status": "USED", "validated_at": now_utc}, synchronize_session=False)
    )
    db.commit()
    if updated_rows != 1:
        raise ConflictError("Duplicate redemption blocked: ticket is no longer active.", code="TICKET_ALREADY_REDEEMED")

    return TicketValidateResponse(
        valid=True,
        ticket_id=ticket.id,
        ticket_code=ticket.ticket_code,
        status="USED",
        validated_at=now_utc,
        message="QR ticket validated and redeemed.",
    )


@router.get("/tickets/me", response_model=List[TicketResponse])
def get_my_tickets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[TicketResponse]:
    rows = (
        db.query(Ticket)
        .filter(Ticket.user_id == current_user.id)
        .order_by(Ticket.created_at.desc())
        .all()
    )
    return [TicketResponse.model_validate(row) for row in rows]


@router.get("/payments/me", response_model=List[PaymentResponse])
def get_my_payments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[PaymentResponse]:
    rows = (
        db.query(Payment)
        .filter(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
        .all()
    )
    return [PaymentResponse.model_validate(row) for row in rows]


@router.post("/payments/{payment_id}/refund", response_model=RefundResponse)
def refund_unused_payment(
    payment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RefundResponse:
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if payment is None:
        raise NotFoundError(f"Payment '{payment_id}' not found.", code="PAYMENT_NOT_FOUND")
    if payment.user_id != current_user.id and current_user.role != UserRole.ADMIN.value:
        raise AuthorizationError("Cannot refund another user's payment.", code="PAYMENT_OWNERSHIP_MISMATCH")
    if payment.refund_status == "REFUNDED":
        raise ConflictError("Payment has already been refunded.", code="ALREADY_REFUNDED")

    ticket = db.query(Ticket).filter(Ticket.payment_id == payment.id).first()
    if ticket is not None and ticket.status == "USED":
        raise ConflictError("Cannot refund a payment whose QR ticket has already been redeemed.", code="TICKET_ALREADY_USED")

    payment.refund_status = "REFUNDED"
    if ticket is not None:
        ticket.status = "REFUNDED"
    db.commit()

    return RefundResponse(
        payment_id=payment.id,
        refund_status=payment.refund_status,
        ticket_status=ticket.status if ticket else None,
        amount=payment.amount,
        is_sandbox=payment.is_sandbox,
    )
