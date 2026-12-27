"""RouteVana Fleet endpoints: operator overview, drivers, maintenance records, and passenger loads."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AuthorizationError, NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import Bus, MaintenanceRecord, Vehicle
from app.models.telemetry import PassengerCount
from app.models.transit import BusStop, Route
from app.models.user import Driver, User
from app.schemas.fleet_city import (
    DriverSummaryResponse,
    FleetOverviewResponse,
    MaintenanceCreateRequest,
    MaintenanceRecordResponse,
    MaintenanceUpdateRequest,
    PassengerLoadCreateRequest,
    PassengerLoadResponse,
)
from app.services.fleet_city_service import (
    build_route_performance,
    get_latest_vehicle_snapshots,
)

router = APIRouter(prefix="/fleet", tags=["fleet"])


def _resolve_operator_scope(current_user: User, operator_id: Optional[str] = None) -> Optional[str]:
    if current_user.role == UserRole.OPERATOR:
        if current_user.operator_profile is None:
            raise AuthorizationError("Operator profile is required.", code="OPERATOR_PROFILE_MISSING")
        if operator_id and operator_id != current_user.operator_profile.id:
            raise AuthorizationError(
                "Operators can only access their own fleet data.",
                code="CROSS_OPERATOR_FORBIDDEN",
            )
        return current_user.operator_profile.id
    return operator_id


@router.get("/overview", response_model=FleetOverviewResponse)
def get_fleet_overview(
    operator_id: Optional[str] = None,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> FleetOverviewResponse:
    scoped_op_id = _resolve_operator_scope(current_user, operator_id)

    v_query = db.query(Vehicle)
    if scoped_op_id is not None:
        v_query = v_query.filter(Vehicle.operator_id == scoped_op_id)
    vehicles = v_query.all()
    vehicle_ids = [v.id for v in vehicles]

    open_maint = 0
    if vehicle_ids:
        open_maint = (
            db.query(MaintenanceRecord)
            .filter(
                MaintenanceRecord.vehicle_id.in_(vehicle_ids),
                MaintenanceRecord.status.in_(["OPEN", "IN_PROGRESS"]),
            )
            .count()
        )

    live = get_latest_vehicle_snapshots(db, operator_id=scoped_op_id)
    route_perf = build_route_performance(db, operator_id=scoped_op_id)

    return FleetOverviewResponse(
        operator_id=scoped_op_id,
        total_vehicles=len(vehicles),
        active_vehicles=sum(1 for v in vehicles if v.status == "ACTIVE"),
        maintenance_vehicles=sum(1 for v in vehicles if v.status == "MAINTENANCE"),
        charging_vehicles=sum(1 for v in vehicles if v.status == "CHARGING"),
        ev_vehicles=sum(1 for v in vehicles if v.is_ev),
        open_maintenance_count=open_maint,
        live_vehicles=live,
        contains_simulated_data=any(item.is_simulated for item in live),
        route_performance=route_perf,
    )


@router.get("/drivers", response_model=List[DriverSummaryResponse])
def list_fleet_drivers(
    operator_id: Optional[str] = None,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[DriverSummaryResponse]:
    scoped_op_id = _resolve_operator_scope(current_user, operator_id)
    query = db.query(Driver, User).join(User, Driver.user_id == User.id)
    if scoped_op_id is not None:
        query = query.filter((Driver.operator_id == scoped_op_id) | (Driver.operator_id.is_(None)))

    rows = query.order_by(User.full_name.asc()).all()
    return [
        DriverSummaryResponse(
            driver_id=driver.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            driver_license_no=driver.driver_license_no,
            duty_status=driver.duty_status,
            operator_id=driver.operator_id,
        )
        for driver, user in rows
    ]


@router.get("/maintenance", response_model=List[MaintenanceRecordResponse])
def list_maintenance_records(
    vehicle_id: Optional[str] = None,
    record_status: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[MaintenanceRecordResponse]:
    scoped_op_id = _resolve_operator_scope(current_user)
    query = (
        db.query(MaintenanceRecord, Vehicle, Bus)
        .join(Vehicle, MaintenanceRecord.vehicle_id == Vehicle.id)
        .outerjoin(Bus, Bus.vehicle_id == Vehicle.id)
    )
    if scoped_op_id is not None:
        query = query.filter(Vehicle.operator_id == scoped_op_id)
    if vehicle_id:
        query = query.filter(MaintenanceRecord.vehicle_id == vehicle_id)
    if record_status:
        query = query.filter(MaintenanceRecord.status == record_status)

    rows = query.order_by(MaintenanceRecord.serviced_at.desc()).limit(limit).all()
    return [
        MaintenanceRecordResponse(
            id=rec.id,
            vehicle_id=rec.vehicle_id,
            bus_code=bus.bus_code if bus else None,
            registration_plate=vehicle.registration_plate,
            service_type=rec.service_type,
            description=rec.description,
            serviced_at=rec.serviced_at,
            next_due_at=rec.next_due_at,
            status=rec.status,
        )
        for rec, vehicle, bus in rows
    ]


@router.post("/maintenance", response_model=MaintenanceRecordResponse, status_code=status.HTTP_201_CREATED)
def create_maintenance_record(
    payload: MaintenanceCreateRequest,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MaintenanceRecordResponse:
    scoped_op_id = _resolve_operator_scope(current_user)
    vehicle = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
    if vehicle is None:
        raise NotFoundError(f"Vehicle '{payload.vehicle_id}' not found.", code="VEHICLE_NOT_FOUND")
    if scoped_op_id is not None and vehicle.operator_id != scoped_op_id:
        raise AuthorizationError("Cannot manage maintenance for another operator.", code="CROSS_OPERATOR_FORBIDDEN")

    bus = db.query(Bus).filter(Bus.vehicle_id == vehicle.id).first()
    record = MaintenanceRecord(
        vehicle_id=vehicle.id,
        service_type=payload.service_type.strip(),
        description=payload.description.strip(),
        serviced_at=payload.serviced_at or datetime.now(timezone.utc),
        next_due_at=payload.next_due_at,
        status=payload.status,
    )
    db.add(record)
    if payload.set_vehicle_maintenance and payload.status in {"OPEN", "IN_PROGRESS"}:
        vehicle.status = "MAINTENANCE"

    db.commit()
    db.refresh(record)
    return MaintenanceRecordResponse(
        id=record.id,
        vehicle_id=record.vehicle_id,
        bus_code=bus.bus_code if bus else None,
        registration_plate=vehicle.registration_plate,
        service_type=record.service_type,
        description=record.description,
        serviced_at=record.serviced_at,
        next_due_at=record.next_due_at,
        status=record.status,
    )


@router.patch("/maintenance/{record_id}", response_model=MaintenanceRecordResponse)
def update_maintenance_record(
    record_id: str,
    payload: MaintenanceUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> MaintenanceRecordResponse:
    scoped_op_id = _resolve_operator_scope(current_user)
    row = (
        db.query(MaintenanceRecord, Vehicle, Bus)
        .join(Vehicle, MaintenanceRecord.vehicle_id == Vehicle.id)
        .outerjoin(Bus, Bus.vehicle_id == Vehicle.id)
        .filter(MaintenanceRecord.id == record_id)
        .first()
    )
    if row is None:
        raise NotFoundError(f"Maintenance record '{record_id}' not found.", code="MAINTENANCE_NOT_FOUND")
    record, vehicle, bus = row
    if scoped_op_id is not None and vehicle.operator_id != scoped_op_id:
        raise AuthorizationError("Cannot modify maintenance for another operator.", code="CROSS_OPERATOR_FORBIDDEN")

    if payload.status is not None:
        record.status = payload.status
        if payload.status == "COMPLETED" and vehicle.status == "MAINTENANCE":
            vehicle.status = "ACTIVE"
    if payload.next_due_at is not None:
        record.next_due_at = payload.next_due_at
    if payload.description is not None:
        record.description = payload.description.strip()

    db.commit()
    db.refresh(record)
    return MaintenanceRecordResponse(
        id=record.id,
        vehicle_id=record.vehicle_id,
        bus_code=bus.bus_code if bus else None,
        registration_plate=vehicle.registration_plate,
        service_type=record.service_type,
        description=record.description,
        serviced_at=record.serviced_at,
        next_due_at=record.next_due_at,
        status=record.status,
    )


@router.get("/passenger-loads", response_model=List[PassengerLoadResponse])
def list_passenger_loads(
    route_id: Optional[str] = None,
    vehicle_id: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[PassengerLoadResponse]:
    scoped_op_id = _resolve_operator_scope(current_user)
    query = (
        db.query(PassengerCount, Vehicle, Bus, Route)
        .join(Vehicle, PassengerCount.vehicle_id == Vehicle.id)
        .outerjoin(Bus, Bus.vehicle_id == Vehicle.id)
        .join(Route, PassengerCount.route_id == Route.id)
    )
    if scoped_op_id is not None:
        query = query.filter(Vehicle.operator_id == scoped_op_id)
    if route_id:
        query = query.filter(PassengerCount.route_id == route_id)
    if vehicle_id:
        query = query.filter(PassengerCount.vehicle_id == vehicle_id)

    rows = query.order_by(PassengerCount.recorded_at.desc()).limit(limit).all()
    return [
        PassengerLoadResponse(
            id=pc.id,
            vehicle_id=pc.vehicle_id,
            bus_code=bus.bus_code if bus else None,
            route_id=pc.route_id,
            route_code=route.route_code,
            stop_id=pc.stop_id,
            boardings=pc.boardings,
            alightings=pc.alightings,
            occupancy_count=pc.occupancy_count,
            capacity=vehicle.capacity,
            occupancy_ratio=round(min(2.0, pc.occupancy_count / max(vehicle.capacity, 1)), 2),
            data_source=pc.data_source,
            recorded_at=pc.recorded_at,
        )
        for pc, vehicle, bus, route in rows
    ]


@router.post("/passenger-loads", response_model=PassengerLoadResponse, status_code=status.HTTP_201_CREATED)
def record_passenger_load(
    payload: PassengerLoadCreateRequest,
    current_user: User = Depends(require_roles(UserRole.DRIVER, UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> PassengerLoadResponse:
    vehicle = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
    if vehicle is None:
        raise NotFoundError(f"Vehicle '{payload.vehicle_id}' not found.", code="VEHICLE_NOT_FOUND")
    bus = db.query(Bus).filter(Bus.vehicle_id == vehicle.id).first()

    if current_user.role == UserRole.DRIVER:
        if current_user.driver_profile is None or bus is None or bus.current_driver_id != current_user.driver_profile.id:
            raise AuthorizationError("Driver is not assigned to this vehicle.", code="DRIVER_NOT_ASSIGNED_TO_VEHICLE")
    elif current_user.role == UserRole.OPERATOR:
        scoped_op_id = _resolve_operator_scope(current_user)
        if vehicle.operator_id != scoped_op_id:
            raise AuthorizationError("Cannot record load for another operator.", code="CROSS_OPERATOR_FORBIDDEN")

    route = db.query(Route).filter(Route.id == payload.route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{payload.route_id}' not found.", code="ROUTE_NOT_FOUND")
    if payload.stop_id and db.query(BusStop).filter(BusStop.id == payload.stop_id).first() is None:
        raise NotFoundError(f"Stop '{payload.stop_id}' not found.", code="STOP_NOT_FOUND")

    pc = PassengerCount(
        vehicle_id=vehicle.id,
        route_id=route.id,
        stop_id=payload.stop_id,
        boardings=payload.boardings,
        alightings=payload.alightings,
        occupancy_count=payload.occupancy_count,
        data_source=payload.data_source,
        recorded_at=payload.recorded_at or datetime.now(timezone.utc),
    )
    db.add(pc)
    db.commit()
    db.refresh(pc)
    return PassengerLoadResponse(
        id=pc.id,
        vehicle_id=pc.vehicle_id,
        bus_code=bus.bus_code if bus else None,
        route_id=pc.route_id,
        route_code=route.route_code,
        stop_id=pc.stop_id,
        boardings=pc.boardings,
        alightings=pc.alightings,
        occupancy_count=pc.occupancy_count,
        capacity=vehicle.capacity,
        occupancy_ratio=round(min(2.0, pc.occupancy_count / max(vehicle.capacity, 1)), 2),
        data_source=pc.data_source,
        recorded_at=pc.recorded_at,
    )
