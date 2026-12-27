"""Transit network models: routes, bus_stops, route_stops, and schedules."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, generate_uuid


class Route(TimestampMixin, Base):
    __tablename__ = "routes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    route_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    origin_name: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_name: Mapped[str] = mapped_column(String(120), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_duration_min: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    base_fare: Mapped[float] = mapped_column(Float, nullable=False, default=1.5)
    ev_preferred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    polyline_encoded: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class BusStop(TimestampMixin, Base):
    __tablename__ = "bus_stops"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    stop_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    shelter_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    wheelchair_accessible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class RouteStop(TimestampMixin, Base):
    __tablename__ = "route_stops"
    __table_args__ = (
        UniqueConstraint("route_id", "stop_sequence", name="uq_route_stop_sequence"),
        CheckConstraint("stop_sequence >= 1", name="ck_route_stops_seq_pos"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bus_stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_from_start_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    scheduled_offset_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Schedule(TimestampMixin, Base):
    __tablename__ = "schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bus_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("buses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    day_type: Mapped[str] = mapped_column(String(16), nullable=False, default="WEEKDAY")
    departure_time: Mapped[str] = mapped_column(String(8), nullable=False)  # HH:MM:SS
    headway_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
