"""Transit schedule query and creation endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import Bus
from app.models.transit import Route, Schedule
from app.models.user import User
from app.schemas.transit import ScheduleCreateRequest, ScheduleResponse, ScheduleUpdateRequest

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.get("", response_model=List[ScheduleResponse])
def list_schedules(
    route_id: Optional[str] = None,
    day_type: Optional[str] = Query(default=None, pattern="^(WEEKDAY|WEEKEND|HOLIDAY)$"),
    active_only: bool = True,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[ScheduleResponse]:
    query = db.query(Schedule)
    if route_id:
        query = query.filter(Schedule.route_id == route_id)
    if day_type:
        query = query.filter(Schedule.day_type == day_type)
    if active_only:
        query = query.filter(Schedule.is_active.is_(True))

    rows = query.order_by(Schedule.departure_time.asc()).offset(offset).limit(limit).all()
    return [ScheduleResponse.model_validate(row) for row in rows]


@router.post("", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ScheduleCreateRequest,
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ScheduleResponse:
    route = db.query(Route).filter(Route.id == payload.route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{payload.route_id}' not found.", code="ROUTE_NOT_FOUND")

    if payload.bus_id is not None:
        bus = db.query(Bus).filter(Bus.id == payload.bus_id).first()
        if bus is None:
            raise NotFoundError(f"Bus '{payload.bus_id}' not found.", code="BUS_NOT_FOUND")

    schedule = Schedule(
        route_id=payload.route_id,
        bus_id=payload.bus_id,
        day_type=payload.day_type,
        departure_time=payload.departure_time,
        headway_minutes=payload.headway_minutes,
        is_active=payload.is_active,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return ScheduleResponse.model_validate(schedule)


@router.patch("/{schedule_id}", response_model=ScheduleResponse)
def update_schedule(
    schedule_id: str,
    payload: ScheduleUpdateRequest,
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ScheduleResponse:
    schedule = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if schedule is None:
        raise NotFoundError(f"Schedule '{schedule_id}' not found.", code="SCHEDULE_NOT_FOUND")

    if payload.bus_id is not None:
        if db.query(Bus).filter(Bus.id == payload.bus_id).first() is None:
            raise NotFoundError(f"Bus '{payload.bus_id}' not found.", code="BUS_NOT_FOUND")
        schedule.bus_id = payload.bus_id
    if payload.day_type is not None:
        schedule.day_type = payload.day_type
    if payload.departure_time is not None:
        schedule.departure_time = payload.departure_time
    if payload.headway_minutes is not None:
        schedule.headway_minutes = payload.headway_minutes
    if payload.is_active is not None:
        schedule.is_active = payload.is_active

    db.commit()
    db.refresh(schedule)
    return ScheduleResponse.model_validate(schedule)
