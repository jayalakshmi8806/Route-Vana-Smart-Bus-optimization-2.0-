"""Ticketing, payment sandbox, and trip history models: tickets, payments, trip_history."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, generate_uuid


class Payment(TimestampMixin, Base):
    """Payment ledger record. NEVER stores raw payment card PAN/CVV details."""

    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    gateway_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="stripe_sandbox")
    gateway_reference: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING", index=True)
    refund_status: Mapped[str] = mapped_column(String(24), nullable=False, default="NONE")


class Ticket(TimestampMixin, Base):
    __tablename__ = "tickets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("payments.id", ondelete="SET NULL"), nullable=True
    )
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    origin_stop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bus_stops.id", ondelete="RESTRICT"), nullable=False
    )
    destination_stop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bus_stops.id", ondelete="RESTRICT"), nullable=False
    )
    ticket_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    qr_payload_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    fare_amount: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE", index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TripHistory(TimestampMixin, Base):
    __tablename__ = "trip_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="RESTRICT"), nullable=False
    )
    ticket_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True
    )
    vehicle_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_co2_saved_kg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    boarded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
