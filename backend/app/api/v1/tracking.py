"""Real-time GPS vehicle tracking REST & WebSocket endpoints."""

from __future__ import annotations

from typing import Dict, List

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AuthorizationError, NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import Bus, Vehicle
from app.models.telemetry import PassengerCount, VehicleLocation
from app.models.transit import Route
from app.models.user import User
from app.schemas.tracking import (
    LocationUpdateRequest,
    RouteLiveTrackingResponse,
    VehicleTrackingResponse,
)
from app.services.tracking_service import (
    compute_route_progress,
    infer_occupancy_level,
    publish_to_firestore_if_configured,
    record_vehicle_location,
    ws_tracking_manager,
)

router = APIRouter(tags=["tracking"])


def _build_tracking_snapshot(db: Session, loc: VehicleLocation, vehicle: Vehicle) -> VehicleTrackingResponse:
    bus = db.query(Bus).filter(Bus.vehicle_id == vehicle.id).first()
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
        bus_code=bus.bus_code if bus else None,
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


@router.post("/tracking/location", response_model=VehicleTrackingResponse, status_code=status.HTTP_201_CREATED)
async def ingest_vehicle_location(
    payload: LocationUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.DRIVER, UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> VehicleTrackingResponse:
    vehicle = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
    if vehicle is None:
        raise NotFoundError(f"Vehicle '{payload.vehicle_id}' not found.", code="VEHICLE_NOT_FOUND")

    bus = db.query(Bus).filter(Bus.vehicle_id == vehicle.id).first()

    if current_user.role == UserRole.DRIVER:
        if payload.is_simulated:
            raise AuthorizationError(
                "Drivers cannot submit simulated GPS telemetry.",
                code="SIMULATED_DATA_FORBIDDEN_FOR_DRIVER",
            )
        driver_prof = current_user.driver_profile
        if driver_prof is None or bus is None or bus.current_driver_id != driver_prof.id:
            raise AuthorizationError(
                "Driver is not assigned to this vehicle.",
                code="DRIVER_NOT_ASSIGNED_TO_VEHICLE",
            )
    elif current_user.role == UserRole.OPERATOR:
        if current_user.operator_profile is None or vehicle.operator_id != current_user.operator_profile.id:
            raise AuthorizationError(
                "Cannot submit telemetry for another operator's vehicle.",
                code="CROSS_OPERATOR_FORBIDDEN",
            )

    if payload.is_simulated and not settings.GPS_SIMULATOR_ENABLED:
        raise AuthorizationError(
            "Development GPS simulator ingestion is disabled in this environment.",
            code="SIMULATOR_DISABLED",
        )

    effective_route_id = payload.route_id or (bus.current_route_id if bus else None)
    route = None
    if effective_route_id is not None:
        route = db.query(Route).filter(Route.id == effective_route_id).first()
        if route is None:
            raise NotFoundError(f"Route '{effective_route_id}' not found.", code="ROUTE_NOT_FOUND")

    response = record_vehicle_location(db, payload, vehicle, bus, route)
    publish_to_firestore_if_configured(settings, vehicle, current_user.firebase_uid, response)

    if response.route_id:
        await ws_tracking_manager.broadcast_route_update(
            response.route_id,
            {"event": "location_update", "vehicle": response.model_dump(mode="json")},
        )

    return response


@router.get("/tracking/vehicles/{vehicle_id}", response_model=VehicleTrackingResponse)
def get_latest_vehicle_location(
    vehicle_id: str,
    db: Session = Depends(get_db),
) -> VehicleTrackingResponse:
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if vehicle is None:
        raise NotFoundError(f"Vehicle '{vehicle_id}' not found.", code="VEHICLE_NOT_FOUND")

    latest = (
        db.query(VehicleLocation)
        .filter(VehicleLocation.vehicle_id == vehicle.id)
        .order_by(VehicleLocation.recorded_at.desc())
        .first()
    )
    if latest is None:
        raise NotFoundError(
            f"No GPS location has been recorded yet for vehicle '{vehicle_id}'.",
            code="TRACKING_NOT_FOUND",
        )
    return _build_tracking_snapshot(db, latest, vehicle)


def _get_live_vehicles_for_route(db: Session, route: Route) -> RouteLiveTrackingResponse:
    locations = (
        db.query(VehicleLocation, Vehicle)
        .join(Vehicle, VehicleLocation.vehicle_id == Vehicle.id)
        .filter(VehicleLocation.route_id == route.id)
        .order_by(VehicleLocation.recorded_at.desc())
        .all()
    )
    latest_by_vehicle: Dict[str, VehicleTrackingResponse] = {}
    for loc, vehicle in locations:
        if vehicle.id not in latest_by_vehicle:
            latest_by_vehicle[vehicle.id] = _build_tracking_snapshot(db, loc, vehicle)

    vehicles = list(latest_by_vehicle.values())
    return RouteLiveTrackingResponse(
        route_id=route.id,
        route_code=route.route_code,
        route_name=route.name,
        active_vehicles=vehicles,
        contains_simulated_data=any(v.is_simulated for v in vehicles),
    )


@router.get("/tracking/routes/{route_id}/live", response_model=RouteLiveTrackingResponse)
def get_route_live_vehicles(
    route_id: str,
    db: Session = Depends(get_db),
) -> RouteLiveTrackingResponse:
    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{route_id}' not found.", code="ROUTE_NOT_FOUND")
    return _get_live_vehicles_for_route(db, route)


@router.websocket("/ws/tracking/routes/{route_id}")
async def stream_route_live_tracking(
    websocket: WebSocket,
    route_id: str,
    db: Session = Depends(get_db),
) -> None:
    route = db.query(Route).filter(Route.id == route_id).first()
    if route is None:
        await websocket.close(code=1008, reason="Route not found")
        return

    await ws_tracking_manager.connect(route_id, websocket)
    try:
        snapshot = _get_live_vehicles_for_route(db, route)
        await websocket.send_json({"event": "snapshot", "data": snapshot.model_dump(mode="json")})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_tracking_manager.disconnect(route_id, websocket)
