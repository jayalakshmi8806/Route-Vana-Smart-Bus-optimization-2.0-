"""Shared aggregation services for RouteVana Fleet & City dashboards."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.models.traffic_prediction.estimator import estimate_traffic_state
from app.models.fleet import Bus, Vehicle
from app.models.telemetry import PassengerCount, VehicleLocation
from app.models.ticketing import Ticket
from app.models.transit import Route, Schedule
from app.schemas.fleet_city import RoutePerformanceItem
from app.schemas.tracking import VehicleTrackingResponse
from app.services.tracking_service import compute_route_progress, infer_occupancy_level


def build_vehicle_tracking_snapshot(
    db: Session,
    loc: VehicleLocation,
    vehicle: Vehicle,
    bus: Optional[Bus] = None,
) -> VehicleTrackingResponse:
    bus_row = bus or db.query(Bus).filter(Bus.vehicle_id == vehicle.id).first()
    route = db.query(Route).filter(Route.id == loc.route_id).first() if loc.route_id else None
    next_stop_id, next_stop_name, progress_pct, eta_min = compute_route_progress(
        db,
        loc.route_id,
        loc.latitude,
        loc.longitude,
        loc.speed_kmh,
    )
    latest_pc = (
        db.query(PassengerCount)
        .filter(PassengerCount.vehicle_id == vehicle.id)
        .order_by(PassengerCount.recorded_at.desc())
        .first()
    )
    occupancy_level = infer_occupancy_level(
        latest_pc.occupancy_count if latest_pc else None,
        vehicle.capacity,
        "UNKNOWN",
    )
    return VehicleTrackingResponse(
        vehicle_id=vehicle.id,
        bus_code=bus_row.bus_code if bus_row else None,
        route_id=loc.route_id,
        route_code=route.route_code if route else None,
        is_ev=vehicle.is_ev,
        latitude=loc.latitude,
        longitude=loc.longitude,
        speed_kmh=loc.speed_kmh,
        heading_deg=loc.heading_deg,
        next_stop_id=next_stop_id,
        next_stop_name=next_stop_name,
        route_progress_pct=progress_pct,
        estimated_eta_minutes=eta_min,
        occupancy_level=occupancy_level,
        capacity=vehicle.capacity,
        is_simulated=loc.is_simulated,
        data_source="dev_gps_simulator" if loc.is_simulated else "device_gps",
        last_updated_at=loc.recorded_at,
    )


def get_latest_vehicle_snapshots(
    db: Session,
    operator_id: Optional[str] = None,
) -> List[VehicleTrackingResponse]:
    query = (
        db.query(VehicleLocation, Vehicle)
        .join(Vehicle, VehicleLocation.vehicle_id == Vehicle.id)
        .order_by(VehicleLocation.recorded_at.desc())
    )
    if operator_id is not None:
        query = query.filter(Vehicle.operator_id == operator_id)

    latest_by_vehicle: Dict[str, VehicleTrackingResponse] = {}
    for loc, vehicle in query.all():
        if vehicle.id not in latest_by_vehicle:
            latest_by_vehicle[vehicle.id] = build_vehicle_tracking_snapshot(db, loc, vehicle)
    return list(latest_by_vehicle.values())


def build_route_performance(
    db: Session,
    operator_id: Optional[str] = None,
) -> List[RoutePerformanceItem]:
    routes = db.query(Route).filter(Route.is_active.is_(True)).order_by(Route.route_code.asc()).all()
    now_utc = datetime.now(timezone.utc)
    items: List[RoutePerformanceItem] = []

    for route in routes:
        bus_q = (
            db.query(Bus, Vehicle)
            .join(Vehicle, Bus.vehicle_id == Vehicle.id)
            .filter(Bus.current_route_id == route.id, Vehicle.status == "ACTIVE")
        )
        if operator_id is not None:
            bus_q = bus_q.filter(Vehicle.operator_id == operator_id)
        active_buses = bus_q.count()

        sched_count = (
            db.query(Schedule)
            .filter(Schedule.route_id == route.id, Schedule.is_active.is_(True))
            .count()
        )
        tickets_issued = db.query(Ticket).filter(Ticket.route_id == route.id).count()

        pc_q = (
            db.query(PassengerCount, Vehicle)
            .join(Vehicle, PassengerCount.vehicle_id == Vehicle.id)
            .filter(PassengerCount.route_id == route.id)
        )
        if operator_id is not None:
            pc_q = pc_q.filter(Vehicle.operator_id == operator_id)
        pc_rows = pc_q.order_by(PassengerCount.recorded_at.desc()).limit(25).all()
        if pc_rows:
            ratios = [
                min(100.0, (pc.occupancy_count / max(v.capacity, 1)) * 100.0)
                for pc, v in pc_rows
            ]
            avg_occ = round(sum(ratios) / len(ratios), 1)
        else:
            avg_occ = None

        recent_real_locs = (
            db.query(VehicleLocation)
            .filter(VehicleLocation.route_id == route.id, VehicleLocation.is_simulated.is_(False))
            .order_by(VehicleLocation.recorded_at.desc())
            .limit(5)
            .all()
        )
        observed_speed = (
            float(sum(loc.speed_kmh for loc in recent_real_locs) / len(recent_real_locs))
            if recent_real_locs
            else None
        )
        traffic = estimate_traffic_state(
            observed_speed_kmh=observed_speed,
            hour_utc=now_utc.hour,
            is_weekend=now_utc.weekday() >= 5,
            route_distance_km=max(route.distance_km, 1.0),
        )

        items.append(
            RoutePerformanceItem(
                route_id=route.id,
                route_code=route.route_code,
                route_name=route.name,
                ev_preferred=route.ev_preferred,
                active_buses=active_buses,
                scheduled_departures=sched_count,
                tickets_issued=tickets_issued,
                avg_occupancy_pct=avg_occ,
                latest_congestion_level=traffic.congestion_level,
                traffic_data_source=traffic.data_source,
            )
        )
    return items
