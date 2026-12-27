"""Fleet models: vehicles, buses, and maintenance_records."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, generate_uuid


class Vehicle(TimestampMixin, Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("fuel_type IN ('diesel', 'cng', 'electric', 'hybrid')", name="ck_vehicles_fuel_type"),
        CheckConstraint("capacity > 0", name="ck_vehicles_capacity_pos"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    operator_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("operators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_plate: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(32), nullable=False, default="city_bus")
    fuel_type: Mapped[str] = mapped_column(String(16), nullable=False, default="diesel")
    is_ev: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    battery_capacity_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    battery_soc_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE", index=True)


class Bus(TimestampMixin, Base):
    __tablename__ = "buses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    bus_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    current_route_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    current_driver_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    wheelchair_accessible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    air_conditioned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MaintenanceRecord(TimestampMixin, Base):
    __tablename__ = "maintenance_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    serviced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    next_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="COMPLETED")


class EVEnergyLog(TimestampMixin, Base):
    """Tracks electric bus energy consumption, charging, and distance for EV utilization analytics."""

    __tablename__ = "ev_energy_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    route_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    energy_consumed_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    soc_start_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    soc_end_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
