"""Business logic and geospatial helpers for transit management."""

from __future__ import annotations

import math
from typing import List

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.fleet import Bus, Vehicle
from app.models.transit import BusStop, Route, RouteStop, Schedule
from app.schemas.transit import (
    BusResponse,
    RouteDetailResponse,
    RouteStopDetail,
    RouteStopInput,
    RouteSummaryResponse,
    ScheduleResponse,
)

EARTH_RADIUS_M = 6_371_000.0


def haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_M * c, 2)


def replace_route_stops(db: Session, route_id: str, stops: List[RouteStopInput]) -> None:
    """Validate stop references & sequence uniqueness, then replace route_stops."""
    seen_sequences = set()
    for item in stops:
        if item.stop_sequence in seen_sequences:
            raise ConflictError(
                f"Duplicate stop_sequence {item.stop_sequence}.",
                code="DUPLICATE_STOP_SEQUENCE",
            )
        seen_sequences.add(item.stop_sequence)

    if stops:
        stop_ids = {item.stop_id for item in stops}
        found_count = db.query(BusStop.id).filter(BusStop.id.in_(stop_ids)).count()
        if found_count != len(stop_ids):
            raise NotFoundError("One or more stop_id values do not exist.", code="STOP_NOT_FOUND")

    db.query(RouteStop).filter(RouteStop.route_id == route_id).delete(synchronize_session=False)
    for item in sorted(stops, key=lambda s: s.stop_sequence):
        db.add(
            RouteStop(
                route_id=route_id,
                stop_id=item.stop_id,
                stop_sequence=item.stop_sequence,
                distance_from_start_km=item.distance_from_start_km,
                scheduled_offset_min=item.scheduled_offset_min,
            )
        )


def build_route_summary(db: Session, route: Route) -> RouteSummaryResponse:
    stop_rows = (
        db.query(BusStop.name)
        .join(RouteStop, RouteStop.stop_id == BusStop.id)
        .filter(RouteStop.route_id == route.id)
        .order_by(RouteStop.stop_sequence.asc())
        .all()
    )
    schedule_rows = (
        db.query(Schedule.departure_time)
        .filter(Schedule.route_id == route.id, Schedule.is_active.is_(True))
        .order_by(Schedule.departure_time.asc())
        .all()
    )
    return RouteSummaryResponse(
        id=route.id,
        route_code=route.route_code,
        name=route.name,
        origin_name=route.origin_name,
        destination_name=route.destination_name,
        distance_km=route.distance_km,
        estimated_duration_min=route.estimated_duration_min,
        base_fare=route.base_fare,
        ev_preferred=route.ev_preferred,
        is_active=route.is_active,
        stop_names=[row[0] for row in stop_rows],
        departure_times=[row[0][:5] for row in schedule_rows],
    )


def build_route_detail(db: Session, route: Route) -> RouteDetailResponse:
    summary = build_route_summary(db, route)
    joined_stops = (
        db.query(RouteStop, BusStop)
        .join(BusStop, RouteStop.stop_id == BusStop.id)
        .filter(RouteStop.route_id == route.id)
        .order_by(RouteStop.stop_sequence.asc())
        .all()
    )
    schedules = (
        db.query(Schedule)
        .filter(Schedule.route_id == route.id)
        .order_by(Schedule.departure_time.asc())
        .all()
    )

    return RouteDetailResponse(
        **summary.model_dump(),
        polyline_encoded=route.polyline_encoded,
        stops=[
            RouteStopDetail(
                stop_id=stop.id,
                stop_code=stop.stop_code,
                stop_name=stop.name,
                latitude=stop.latitude,
                longitude=stop.longitude,
                stop_sequence=rs.stop_sequence,
                distance_from_start_km=rs.distance_from_start_km,
                scheduled_offset_min=rs.scheduled_offset_min,
                wheelchair_accessible=stop.wheelchair_accessible,
            )
            for rs, stop in joined_stops
        ],
        schedules=[ScheduleResponse.model_validate(s) for s in schedules],
    )


def to_bus_response(bus: Bus, vehicle: Vehicle) -> BusResponse:
    return BusResponse(
        bus_id=bus.id,
        vehicle_id=vehicle.id,
        operator_id=vehicle.operator_id,
        bus_code=bus.bus_code,
        registration_plate=vehicle.registration_plate,
        vehicle_type=vehicle.vehicle_type,
        fuel_type=vehicle.fuel_type,
        is_ev=vehicle.is_ev,
        battery_capacity_kwh=vehicle.battery_capacity_kwh,
        battery_soc_percent=vehicle.battery_soc_percent,
        capacity=vehicle.capacity,
        status=vehicle.status,
        current_route_id=bus.current_route_id,
        current_driver_id=bus.current_driver_id,
        wheelchair_accessible=bus.wheelchair_accessible,
        air_conditioned=bus.air_conditioned,
    )
