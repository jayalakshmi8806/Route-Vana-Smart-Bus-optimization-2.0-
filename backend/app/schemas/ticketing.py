"""Pydantic v2 schemas for RouteVana Pay: fare quotes, sandbox payments, and signed QR tickets."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TicketQuoteRequest(BaseModel):
    route_id: str
    origin_stop_id: str
    destination_stop_id: str


class TicketQuoteResponse(BaseModel):
    route_id: str
    route_code: str
    origin_stop_id: str
    origin_stop_name: str
    destination_stop_id: str
    destination_stop_name: str
    stops_traversed: int
    fare_amount: float
    currency: str = "USD"


class PaymentCheckoutRequest(BaseModel):
    route_id: str
    origin_stop_id: str
    destination_stop_id: str
    payment_method: str = Field(default="sandbox_card_token", max_length=40)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    gateway_provider: str
    gateway_reference: str
    is_sandbox: bool
    amount: float
    currency: str
    status: str
    refund_status: str
    created_at: datetime


class TicketCreateRequest(BaseModel):
    payment_id: str
    route_id: str
    origin_stop_id: str
    destination_stop_id: str
    ttl_minutes: int = Field(default=240, ge=15, le=1440)


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ticket_code: str
    payment_id: Optional[str] = None
    route_id: str
    origin_stop_id: str
    destination_stop_id: str
    fare_amount: float
    status: str
    expires_at: datetime
    validated_at: Optional[datetime] = None
    qr_payload: Optional[str] = None
    is_sandbox: bool = True


class TicketValidateRequest(BaseModel):
    qr_payload: str = Field(min_length=10, max_length=2048)


class TicketValidateResponse(BaseModel):
    valid: bool
    ticket_id: str
    ticket_code: str
    status: str
    validated_at: datetime
    message: str


class RefundResponse(BaseModel):
    payment_id: str
    refund_status: str
    ticket_status: Optional[str] = None
    amount: float
    is_sandbox: bool
