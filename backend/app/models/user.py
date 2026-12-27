"""Identity and RBAC profile models: users, passengers, drivers, operators, administrators."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, generate_uuid


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('passenger', 'driver', 'operator', 'admin')", name="ck_users_role"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, index=True, nullable=True)
    phone_number: Mapped[Optional[str]] = mapped_column(String(32), unique=True, index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, default="RouteVana Commuter")
    auth_provider: Mapped[str] = mapped_column(String(40), nullable=False, default="password")
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="passenger", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    passenger_profile: Mapped[Optional["Passenger"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    driver_profile: Mapped[Optional["Driver"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    operator_profile: Mapped[Optional["Operator"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    admin_profile: Mapped[Optional["Administrator"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Passenger(TimestampMixin, Base):
    __tablename__ = "passengers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    preferred_language: Mapped[str] = mapped_column(String(12), nullable=False, default="en")
    accessibility_needs: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    eco_points_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    user: Mapped["User"] = relationship(back_populates="passenger_profile")


class Operator(TimestampMixin, Base):
    __tablename__ = "operators"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    agency_name: Mapped[str] = mapped_column(String(160), nullable=False)
    license_number: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    region_code: Mapped[str] = mapped_column(String(32), nullable=False, default="DEFAULT")

    user: Mapped["User"] = relationship(back_populates="operator_profile")


class Driver(TimestampMixin, Base):
    __tablename__ = "drivers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    operator_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("operators.id", ondelete="SET NULL"), nullable=True, index=True
    )
    driver_license_no: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    duty_status: Mapped[str] = mapped_column(String(24), nullable=False, default="OFF_DUTY")

    user: Mapped["User"] = relationship(back_populates="driver_profile")


class Administrator(TimestampMixin, Base):
    __tablename__ = "administrators"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    department: Mapped[str] = mapped_column(String(120), nullable=False, default="Smart Mobility Authority")
    municipality: Mapped[str] = mapped_column(String(120), nullable=False, default="Metro")

    user: Mapped["User"] = relationship(back_populates="admin_profile")
