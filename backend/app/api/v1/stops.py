"""Bus stop listing, geospatial proximity search, and management endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ConflictError
from app.core.security import UserRole, require_roles
from app.models.transit import BusStop
from app.models.user import User
from app.schemas.transit import BusStopCreateRequest, BusStopResponse, NearbyBusStopResponse
from app.services.transit_service import haversine_distance_m

router = APIRouter(prefix="/stops", tags=["stops"])


@router.get("", response_model=List[BusStopResponse])
def list_bus_stops(
    q: Optional[str] = Query(default=None, min_length=1, max_length=120),
    accessible_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[BusStopResponse]:
    query = db.query(BusStop)
    if accessible_only:
        query = query.filter(BusStop.wheelchair_accessible.is_(True))
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(or_(BusStop.name.ilike(pattern), BusStop.stop_code.ilike(pattern)))
    rows = query.order_by(BusStop.name.asc()).offset(offset).limit(limit).all()
    return [BusStopResponse.model_validate(row) for row in rows]


@router.get("/nearby", response_model=List[NearbyBusStopResponse])
def find_nearby_stops(
    lat: float = Query(ge=-90.0, le=90.0),
    lng: float = Query(ge=-180.0, le=180.0),
    radius_m: float = Query(default=1500.0, gt=0.0, le=50000.0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[NearbyBusStopResponse]:
    # Compute Haversine distance cleanly across both SQLite and PostgreSQL backends.
    stops = db.query(BusStop).all()
    matches: List[tuple[float, BusStop]] = []
    for stop in stops:
        dist = haversine_distance_m(lat, lng, stop.latitude, stop.longitude)
        if dist <= radius_m:
            matches.append((dist, stop))

    matches.sort(key=lambda item: item[0])
    return [
        NearbyBusStopResponse(
            **BusStopResponse.model_validate(stop).model_dump(),
            distance_m=dist,
        )
        for dist, stop in matches[:limit]
    ]


@router.post("", response_model=BusStopResponse, status_code=status.HTTP_201_CREATED)
def create_bus_stop(
    payload: BusStopCreateRequest,
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> BusStopResponse:
    existing = db.query(BusStop).filter(BusStop.stop_code == payload.stop_code.strip()).first()
    if existing is not None:
        raise ConflictError(f"Stop code '{payload.stop_code}' already exists.", code="STOP_CODE_EXISTS")

    stop = BusStop(
        stop_code=payload.stop_code.strip(),
        name=payload.name.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        shelter_available=payload.shelter_available,
        wheelchair_accessible=payload.wheelchair_accessible,
    )
    db.add(stop)
    db.commit()
    db.refresh(stop)
    return BusStopResponse.model_validate(stop)
