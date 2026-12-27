"""Transit route search, detail, creation, and ordered stop assignment endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import UserRole, require_roles
from app.models.transit import Route
from app.models.user import User
from app.schemas.transit import (
    RouteCreateRequest,
    RouteDetailResponse,
    RouteStopInput,
    RouteSummaryResponse,
    RouteUpdateRequest,
)
from app.services.transit_service import build_route_detail, build_route_summary, replace_route_stops

router = APIRouter(prefix="/routes", tags=["routes"])


@router.get("", response_model=List[RouteSummaryResponse])
def list_routes(
    q: Optional[str] = Query(default=None, min_length=1, max_length=120),
    origin: Optional[str] = Query(default=None, min_length=1, max_length=120),
    destination: Optional[str] = Query(default=None, min_length=1, max_length=120),
    ev_only: bool = False,
    active_only: bool = True,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[RouteSummaryResponse]:
    query = db.query(Route)
    if active_only:
        query = query.filter(Route.is_active.is_(True))
    if ev_only:
        query = query.filter(Route.ev_preferred.is_(True))
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Route.route_code.ilike(pattern),
                Route.name.ilike(pattern),
                Route.origin_name.ilike(pattern),
                Route.destination_name.ilike(pattern),
            )
        )
    if origin:
        query = query.filter(Route.origin_name.ilike(f"%{origin.strip()}%"))
    if destination:
        query = query.filter(Route.destination_name.ilike(f"%{destination.strip()}%"))

    rows = query.order_by(Route.route_code.asc()).offset(offset).limit(limit).all()
    return [build_route_summary(db, route) for route in rows]


@router.get("/{route_id}", response_model=RouteDetailResponse)
def get_route_detail(route_id: str, db: Session = Depends(get_db)) -> RouteDetailResponse:
    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{route_id}' not found.", code="ROUTE_NOT_FOUND")
    return build_route_detail(db, route)


@router.post("", response_model=RouteDetailResponse, status_code=status.HTTP_201_CREATED)
def create_route(
    payload: RouteCreateRequest,
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RouteDetailResponse:
    existing = db.query(Route).filter(Route.route_code == payload.route_code.strip()).first()
    if existing is not None:
        raise ConflictError(f"Route code '{payload.route_code}' already exists.", code="ROUTE_CODE_EXISTS")

    route = Route(
        route_code=payload.route_code.strip(),
        name=payload.name.strip(),
        origin_name=payload.origin_name.strip(),
        destination_name=payload.destination_name.strip(),
        distance_km=payload.distance_km,
        estimated_duration_min=payload.estimated_duration_min,
        base_fare=payload.base_fare,
        ev_preferred=payload.ev_preferred,
        is_active=payload.is_active,
        polyline_encoded=payload.polyline_encoded,
    )
    db.add(route)
    db.flush()

    if payload.stops:
        replace_route_stops(db, route.id, payload.stops)

    db.commit()
    db.refresh(route)
    return build_route_detail(db, route)


@router.patch("/{route_id}", response_model=RouteDetailResponse)
def update_route(
    route_id: str,
    payload: RouteUpdateRequest,
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RouteDetailResponse:
    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{route_id}' not found.", code="ROUTE_NOT_FOUND")

    for field in ("name", "distance_km", "estimated_duration_min", "base_fare", "ev_preferred", "is_active", "polyline_encoded"):
        val = getattr(payload, field)
        if val is not None:
            setattr(route, field, val)

    db.commit()
    db.refresh(route)
    return build_route_detail(db, route)


@router.put("/{route_id}/stops", response_model=RouteDetailResponse)
def assign_route_stops(
    route_id: str,
    stops: List[RouteStopInput],
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> RouteDetailResponse:
    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{route_id}' not found.", code="ROUTE_NOT_FOUND")

    replace_route_stops(db, route.id, stops)
    db.commit()
    db.refresh(route)
    return build_route_detail(db, route)
