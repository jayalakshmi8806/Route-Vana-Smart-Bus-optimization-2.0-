"""Fleet bus & vehicle registration and assignment endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import Bus, Vehicle
from app.models.transit import Route
from app.models.user import Driver, Operator, User
from app.schemas.transit import BusCreateRequest, BusResponse, BusUpdateRequest
from app.services.transit_service import to_bus_response

router = APIRouter(prefix="/buses", tags=["buses"])


@router.get("", response_model=List[BusResponse])
def list_buses(
    ev_only: bool = False,
    route_id: Optional[str] = None,
    bus_status: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[BusResponse]:
    query = db.query(Bus, Vehicle).join(Vehicle, Bus.vehicle_id == Vehicle.id)

    if current_user.role == UserRole.OPERATOR:
        if current_user.operator_profile is None:
            raise AuthorizationError("Operator profile is required.", code="OPERATOR_PROFILE_MISSING")
        query = query.filter(Vehicle.operator_id == current_user.operator_profile.id)

    if ev_only:
        query = query.filter(Vehicle.is_ev.is_(True))
    if route_id:
        query = query.filter(Bus.current_route_id == route_id)
    if bus_status:
        query = query.filter(Vehicle.status == bus_status)

    rows = query.order_by(Bus.bus_code.asc()).offset(offset).limit(limit).all()
    return [to_bus_response(bus, vehicle) for bus, vehicle in rows]


@router.post("", response_model=BusResponse, status_code=status.HTTP_201_CREATED)
def create_bus(
    payload: BusCreateRequest,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> BusResponse:
    if current_user.role == UserRole.OPERATOR:
        if current_user.operator_profile is None:
            raise AuthorizationError("Operator profile is required.", code="OPERATOR_PROFILE_MISSING")
        if payload.operator_id and payload.operator_id != current_user.operator_profile.id:
            raise AuthorizationError(
                "Operators can only register buses under their own agency.",
                code="CROSS_OPERATOR_FORBIDDEN",
            )
        target_operator_id = current_user.operator_profile.id
    else:
        if not payload.operator_id:
            raise ConflictError("operator_id is required when creating a bus as admin.", code="MISSING_OPERATOR_ID")
        operator = db.query(Operator).filter(Operator.id == payload.operator_id).first()
        if operator is None:
            raise NotFoundError(f"Operator '{payload.operator_id}' not found.", code="OPERATOR_NOT_FOUND")
        target_operator_id = operator.id

    if db.query(Vehicle).filter(Vehicle.registration_plate == payload.registration_plate.strip()).first():
        raise ConflictError("registration_plate already exists.", code="PLATE_EXISTS")
    if db.query(Bus).filter(Bus.bus_code == payload.bus_code.strip()).first():
        raise ConflictError("bus_code already exists.", code="BUS_CODE_EXISTS")

    if payload.current_route_id and not db.query(Route).filter(Route.id == payload.current_route_id).first():
        raise NotFoundError(f"Route '{payload.current_route_id}' not found.", code="ROUTE_NOT_FOUND")
    if payload.current_driver_id and not db.query(Driver).filter(Driver.id == payload.current_driver_id).first():
        raise NotFoundError(f"Driver '{payload.current_driver_id}' not found.", code="DRIVER_NOT_FOUND")

    is_ev = payload.is_ev if payload.is_ev is not None else (payload.fuel_type == "electric")
    vehicle = Vehicle(
        operator_id=target_operator_id,
        registration_plate=payload.registration_plate.strip(),
        vehicle_type=payload.vehicle_type.strip(),
        fuel_type=payload.fuel_type,
        is_ev=is_ev,
        battery_capacity_kwh=payload.battery_capacity_kwh,
        battery_soc_percent=payload.battery_soc_percent,
        capacity=payload.capacity,
        status="ACTIVE",
    )
    db.add(vehicle)
    db.flush()

    bus = Bus(
        vehicle_id=vehicle.id,
        bus_code=payload.bus_code.strip(),
        current_route_id=payload.current_route_id,
        current_driver_id=payload.current_driver_id,
        wheelchair_accessible=payload.wheelchair_accessible,
        air_conditioned=payload.air_conditioned,
    )
    db.add(bus)
    db.commit()
    db.refresh(vehicle)
    db.refresh(bus)
    return to_bus_response(bus, vehicle)


@router.patch("/{bus_id}", response_model=BusResponse)
def update_bus(
    bus_id: str,
    payload: BusUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> BusResponse:
    row = (
        db.query(Bus, Vehicle)
        .join(Vehicle, Bus.vehicle_id == Vehicle.id)
        .filter(Bus.id == bus_id)
        .first()
    )
    if row is None:
        raise NotFoundError(f"Bus '{bus_id}' not found.", code="BUS_NOT_FOUND")
    bus, vehicle = row

    if current_user.role == UserRole.OPERATOR:
        if current_user.operator_profile is None or vehicle.operator_id != current_user.operator_profile.id:
            raise AuthorizationError("Cannot modify buses belonging to another operator.", code="CROSS_OPERATOR_FORBIDDEN")

    if payload.current_route_id is not None:
        if not db.query(Route).filter(Route.id == payload.current_route_id).first():
            raise NotFoundError(f"Route '{payload.current_route_id}' not found.", code="ROUTE_NOT_FOUND")
        bus.current_route_id = payload.current_route_id

    if payload.current_driver_id is not None:
        if not db.query(Driver).filter(Driver.id == payload.current_driver_id).first():
            raise NotFoundError(f"Driver '{payload.current_driver_id}' not found.", code="DRIVER_NOT_FOUND")
        bus.current_driver_id = payload.current_driver_id

    if payload.status is not None:
        vehicle.status = payload.status
    if payload.battery_soc_percent is not None:
        vehicle.battery_soc_percent = payload.battery_soc_percent
    if payload.wheelchair_accessible is not None:
        bus.wheelchair_accessible = payload.wheelchair_accessible
    if payload.air_conditioned is not None:
        bus.air_conditioned = payload.air_conditioned

    db.commit()
    db.refresh(vehicle)
    db.refresh(bus)
    return to_bus_response(bus, vehicle)
