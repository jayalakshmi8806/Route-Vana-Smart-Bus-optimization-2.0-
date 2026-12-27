"""GPS tracking service: route progress, next-stop resolution, Firestore sync, and WebSocket hub."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.logging import get_logger
from app.models.fleet import Bus, Vehicle
from app.models.telemetry import PassengerCount, VehicleLocation
from app.models.transit import BusStop, Route, RouteStop
from app.schemas.tracking import LocationUpdateRequest, OccupancyLevel, VehicleTrackingResponse
from app.services.transit_service import haversine_distance_m

logger = get_logger("routevana.tracking")


class TrackingWebSocketManager:
    """In-process WebSocket broadcast hub keyed by route_id."""

    def __init__(self) -> None:
        self._connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, route_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[route_id].add(websocket)

    async def disconnect(self, route_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections[route_id].discard(websocket)
            if not self._connections[route_id]:
                self._connections.pop(route_id, None)

    async def broadcast_route_update(self, route_id: str, payload: Dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections.get(route_id, set()))

        stale: List[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections[route_id].discard(ws)


ws_tracking_manager = TrackingWebSocketManager()


def compute_route_progress(
    db: Session,
    route_id: Optional[str],
    latitude: float,
    longitude: float,
    speed_kmh: float,
) -> Tuple[Optional[str], Optional[str], float, Optional[float]]:
    """Compute nearest stop, next stop, progress %, and baseline speed/distance ETA."""
    if not route_id:
        return None, None, 0.0, None

    ordered_stops = (
        db.query(RouteStop, BusStop)
        .join(BusStop, RouteStop.stop_id == BusStop.id)
        .filter(RouteStop.route_id == route_id)
        .order_by(RouteStop.stop_sequence.asc())
        .all()
    )
    if not ordered_stops:
        return None, None, 0.0, None

    nearest_idx = 0
    nearest_dist_m = float("inf")
    for idx, (_rs, stop) in enumerate(ordered_stops):
        d = haversine_distance_m(latitude, longitude, stop.latitude, stop.longitude)
        if d < nearest_dist_m:
            nearest_dist_m = d
            nearest_idx = idx

    next_idx = min(nearest_idx + 1, len(ordered_stops) - 1) if nearest_dist_m < 120.0 else nearest_idx
    _next_rs, next_stop = ordered_stops[next_idx]
    progress_pct = round(((next_idx) / max(len(ordered_stops) - 1, 1)) * 100.0, 1)

    dist_to_next_km = haversine_distance_m(latitude, longitude, next_stop.latitude, next_stop.longitude) / 1000.0
    effective_speed = speed_kmh if speed_kmh >= 5.0 else 22.0
    eta_minutes = round((dist_to_next_km / effective_speed) * 60.0, 1)

    return next_stop.id, next_stop.name, progress_pct, eta_minutes


def publish_to_firestore_if_configured(
    settings: Settings,
    vehicle: Vehicle,
    driver_uid: Optional[str],
    response: VehicleTrackingResponse,
) -> bool:
    """Mirror latest location snapshot to Firestore when Firebase credentials are configured."""
    if not (settings.FIREBASE_PROJECT_ID.strip() or settings.FIREBASE_CREDENTIALS_PATH.strip()):
        return False

    try:
        import firebase_admin
        from firebase_admin import firestore

        app = firebase_admin.get_app()
        client = firestore.client(app=app)
        client.collection("vehicle_locations").document(vehicle.id).set(
            {
                "vehicle_id": vehicle.id,
                "route_id": response.route_id,
                "operator_id": vehicle.operator_id,
                "driver_uid": driver_uid or "system-simulator",
                "latitude": response.latitude,
                "longitude": response.longitude,
                "speed_kmh": response.speed_kmh,
                "heading_deg": response.heading_deg,
                "next_stop_id": response.next_stop_id,
                "occupancy_level": response.occupancy_level,
                "is_simulated": response.is_simulated,
                "updated_at": firestore.SERVER_TIMESTAMP,
            }
        )
        return True
    except Exception as exc:
        logger.warning("Firestore vehicle_locations sync skipped: %s", type(exc).__name__)
        return False


def infer_occupancy_level(occupancy_count: Optional[int], capacity: int, explicit: OccupancyLevel) -> OccupancyLevel:
    if explicit != "UNKNOWN":
        return explicit
    if occupancy_count is None or capacity <= 0:
        return "UNKNOWN"
    ratio = occupancy_count / capacity
    if ratio <= 0.15:
        return "EMPTY"
    if ratio <= 0.45:
        return "LOW"
    if ratio <= 0.75:
        return "MODERATE"
    if ratio < 0.95:
        return "HIGH"
    return "FULL"


def record_vehicle_location(
    db: Session,
    payload: LocationUpdateRequest,
    vehicle: Vehicle,
    bus: Optional[Bus],
    route: Optional[Route],
) -> VehicleTrackingResponse:
    recorded_at = payload.recorded_at or datetime.now(timezone.utc)
    if recorded_at.tzinfo is None:
        recorded_at = recorded_at.replace(tzinfo=timezone.utc)

    effective_route_id = payload.route_id or (bus.current_route_id if bus else None)
    next_stop_id, next_stop_name, progress_pct, eta_min = compute_route_progress(
        db,
        effective_route_id,
        payload.latitude,
        payload.longitude,
        payload.speed_kmh,
    )

    loc_row = VehicleLocation(
        vehicle_id=vehicle.id,
        route_id=effective_route_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        heading_deg=payload.heading_deg,
        next_stop_id=next_stop_id,
        is_simulated=payload.is_simulated,
        recorded_at=recorded_at,
    )
    db.add(loc_row)

    occupancy_level = infer_occupancy_level(payload.occupancy_count, vehicle.capacity, payload.occupancy_level)
    if payload.occupancy_count is not None and effective_route_id is not None:
        db.add(
            PassengerCount(
                vehicle_id=vehicle.id,
                route_id=effective_route_id,
                stop_id=next_stop_id,
                boardings=0,
                alightings=0,
                occupancy_count=payload.occupancy_count,
                data_source="simulated" if payload.is_simulated else "observed",
                recorded_at=recorded_at,
            )
        )

    db.commit()

    return VehicleTrackingResponse(
        vehicle_id=vehicle.id,
        bus_code=bus.bus_code if bus else None,
        route_id=effective_route_id,
        route_code=route.route_code if route else None,
        is_ev=vehicle.is_ev,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        heading_deg=payload.heading_deg,
        next_stop_id=next_stop_id,
        next_stop_name=next_stop_name,
        route_progress_pct=progress_pct,
        estimated_eta_minutes=eta_min,
        occupancy_level=occupancy_level,
        capacity=vehicle.capacity,
        is_simulated=payload.is_simulated,
        data_source="dev_gps_simulator" if payload.is_simulated else "device_gps",
        last_updated_at=recorded_at,
    )
