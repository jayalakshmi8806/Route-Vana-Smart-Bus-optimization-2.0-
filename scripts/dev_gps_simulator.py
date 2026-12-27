"""Development-only GPS Simulator for RouteVana.

IMPORTANT:
- This script is strictly for local development and UI/WebSocket testing.
- It interpolates smoothly between real seeded `route_stops` (never random coordinates)
  and explicitly flags every location update with `is_simulated=True`.
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal
from app.models.fleet import Bus, Vehicle
from app.models.transit import BusStop, Route, RouteStop
from app.schemas.tracking import LocationUpdateRequest
from app.services.tracking_service import record_vehicle_location


def interpolate_route_waypoints(
    stops: List[Tuple[float, float]],
    steps_per_segment: int = 5,
) -> List[Tuple[float, float, float]]:
    """Return deterministic `(lat, lng, heading_deg)` points along ordered stops."""
    if len(stops) < 2:
        return [(s[0], s[1], 0.0) for s in stops]

    waypoints: List[Tuple[float, float, float]] = []
    for idx in range(len(stops) - 1):
        lat1, lng1 = stops[idx]
        lat2, lng2 = stops[idx + 1]
        d_lat = lat2 - lat1
        d_lng = lng2 - lng1
        heading = round((math.degrees(math.atan2(d_lng, d_lat)) + 360.0) % 360.0, 1)

        for step in range(steps_per_segment):
            t = step / steps_per_segment
            waypoints.append((round(lat1 + d_lat * t, 6), round(lng1 + d_lng * t, 6), heading))

    last_lat, last_lng = stops[-1]
    last_heading = waypoints[-1][2] if waypoints else 0.0
    waypoints.append((last_lat, last_lng, last_heading))
    return waypoints


def step_simulated_vehicles(db, step_index: int = 0) -> List[Dict[str, object]]:
    """Advance all active buses along their assigned route stops by one deterministic step."""
    rows = db.query(Bus, Vehicle).join(Vehicle, Bus.vehicle_id == Vehicle.id).all()
    emitted: List[Dict[str, object]] = []

    for bus, vehicle in rows:
        if not bus.current_route_id or vehicle.status != "ACTIVE":
            continue
        route = db.query(Route).filter(Route.id == bus.current_route_id).first()
        if route is None:
            continue

        stop_coords = [
            (stop.latitude, stop.longitude)
            for _rs, stop in (
                db.query(RouteStop, BusStop)
                .join(BusStop, RouteStop.stop_id == BusStop.id)
                .filter(RouteStop.route_id == route.id)
                .order_by(RouteStop.stop_sequence.asc())
                .all()
            )
        ]
        waypoints = interpolate_route_waypoints(stop_coords, steps_per_segment=4)
        if not waypoints:
            continue

        lat, lng, heading = waypoints[step_index % len(waypoints)]
        payload = LocationUpdateRequest(
            vehicle_id=vehicle.id,
            route_id=route.id,
            latitude=lat,
            longitude=lng,
            speed_kmh=32.5,
            heading_deg=heading,
            occupancy_count=18,
            is_simulated=True,
            recorded_at=datetime.now(timezone.utc),
        )
        res = record_vehicle_location(db, payload, vehicle, bus, route)
        emitted.append(res.model_dump(mode="json"))

    return emitted


def main() -> None:
    parser = argparse.ArgumentParser(description="RouteVana Development GPS Simulator")
    parser.add_argument("--steps", type=int, default=5, help="Number of simulation steps to emit")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between updates")
    args = parser.parse_args()

    with SessionLocal() as db:
        for i in range(args.steps):
            updates = step_simulated_vehicles(db, step_index=i)
            print(f"[SIMULATOR step={i}] Emitted {len(updates)} simulated GPS updates (is_simulated=True)")
            if i < args.steps - 1:
                time.sleep(args.interval)


if __name__ == "__main__":
    main()
