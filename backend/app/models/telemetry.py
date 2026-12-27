"""Telemetry and AI log models: vehicle_locations, arrival_predictions, traffic_observations, passenger_counts."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, generate_uuid


class VehicleLocation(TimestampMixin, Base):
    __tablename__ = "vehicle_locations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    route_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    heading_deg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    next_stop_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("bus_stops.id", ondelete="SET NULL"), nullable=True
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class ArrivalPrediction(TimestampMixin, Base):
    __tablename__ = "arrival_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bus_stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    predicted_eta_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_eta_minutes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    actual_eta_minutes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_version: Mapped[str] = mapped_column(String(48), nullable=False, default="baseline-v0")
    is_experimental: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    predicted_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class TrafficObservation(TimestampMixin, Base):
    __tablename__ = "traffic_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    congestion_level: Mapped[str] = mapped_column(String(16), nullable=False)  # LOW, MODERATE, HEAVY
    average_speed_kmh: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_delay_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    data_source: Mapped[str] = mapped_column(String(24), nullable=False, default="estimated")  # observed vs estimated
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class PassengerCount(TimestampMixin, Base):
    __tablename__ = "passenger_counts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    vehicle_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("bus_stops.id", ondelete="SET NULL"), nullable=True
    )
    boardings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    alightings: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    occupancy_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    data_source: Mapped[str] = mapped_column(String(24), nullable=False, default="estimated")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
