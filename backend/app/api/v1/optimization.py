"""Route and fleet optimization endpoints powered by deterministic graph & constraint solvers."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.models.traffic_prediction.estimator import estimate_traffic_state
from ai_engine.optimization.fleet_optimizer import (
    AvailableVehicleSpec,
    RouteDemandSpec,
    optimize_fleet_allocation,
)
from ai_engine.optimization.route_optimizer import (
    StopNode,
    TransitEdge,
    TransitGraph,
    recommend_routes,
)
from app.core.database import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import Bus, Vehicle
from app.models.telemetry import PassengerCount
from app.models.transit import BusStop, Route, RouteStop
from app.models.user import User
from app.schemas.optimization import (
    FleetAllocationRequest,
    FleetAllocationResponse,
    FleetAssignmentItem,
    RecommendedRouteOption,
    RouteRecommendationResponse,
    RouteRecommendRequest,
    RouteSegmentSummary,
)

router = APIRouter(prefix="/optimization", tags=["optimization"])

EMISSION_KG_PER_PASSENGER_KM = {
    "electric": 0.025,
    "hybrid": 0.055,
    "cng": 0.068,
    "diesel": 0.082,
}

OPERATING_COST_PER_KM = {
    "electric": 0.95,
    "hybrid": 1.25,
    "cng": 1.30,
    "diesel": 1.55,
}


def _build_transit_graph_from_db(db: Session) -> TransitGraph:
    graph = TransitGraph()
    for stop in db.query(BusStop).all():
        graph.add_node(
            StopNode(
                stop_id=stop.id,
                stop_code=stop.stop_code,
                name=stop.name,
                latitude=stop.latitude,
                longitude=stop.longitude,
                wheelchair_accessible=stop.wheelchair_accessible,
            )
        )

    now_utc = datetime.now(timezone.utc)
    active_routes = db.query(Route).filter(Route.is_active.is_(True)).all()

    for route in active_routes:
        ordered_stops = (
            db.query(RouteStop)
            .filter(RouteStop.route_id == route.id)
            .order_by(RouteStop.stop_sequence.asc())
            .all()
        )
        if len(ordered_stops) < 2:
            continue

        # Resolve active bus & vehicle characteristics for this route
        assigned_buses = (
            db.query(Bus, Vehicle)
            .join(Vehicle, Bus.vehicle_id == Vehicle.id)
            .filter(Bus.current_route_id == route.id, Vehicle.status == "ACTIVE")
            .all()
        )
        if assigned_buses:
            # Prefer EV if an active EV is assigned on this route
            ev_pair = next(((b, v) for b, v in assigned_buses if v.is_ev), assigned_buses[0])
            _bus, vehicle = ev_pair
            fuel_type = vehicle.fuel_type
            is_ev = vehicle.is_ev
            capacity = vehicle.capacity
            vehicle_available = True
            latest_pc = (
                db.query(PassengerCount)
                .filter(PassengerCount.vehicle_id == vehicle.id)
                .order_by(PassengerCount.recorded_at.desc())
                .first()
            )
            occ_ratio = min(1.0, (latest_pc.occupancy_count / max(capacity, 1))) if latest_pc else 0.35
        else:
            fuel_type = "electric" if route.ev_preferred else "diesel"
            is_ev = route.ev_preferred
            capacity = 45
            vehicle_available = True
            occ_ratio = 0.35

        traffic = estimate_traffic_state(
            observed_speed_kmh=None,
            hour_utc=now_utc.hour,
            is_weekend=now_utc.weekday() >= 5,
            route_distance_km=max(route.distance_km, 1.0),
        )

        for idx in range(len(ordered_stops) - 1):
            s_from = ordered_stops[idx]
            s_to = ordered_stops[idx + 1]
            seg_dist = max(0.3, round(s_to.distance_from_start_km - s_from.distance_from_start_km, 2))
            seg_time = max(1.0, float(s_to.scheduled_offset_min - s_from.scheduled_offset_min))
            if seg_time <= 1.0:
                seg_time = round((seg_dist / 26.0) * 60.0, 2)

            graph.add_edge(
                TransitEdge(
                    from_stop_id=s_from.stop_id,
                    to_stop_id=s_to.stop_id,
                    route_id=route.id,
                    route_code=route.route_code,
                    route_name=route.name,
                    distance_km=seg_dist,
                    base_time_min=seg_time,
                    congestion_index=traffic.congestion_index,
                    occupancy_ratio=occ_ratio,
                    capacity=capacity,
                    vehicle_available=vehicle_available,
                    is_ev=is_ev,
                    operating_cost_per_km=OPERATING_COST_PER_KM.get(fuel_type, 1.4),
                    emission_kg_per_km=EMISSION_KG_PER_PASSENGER_KM.get(fuel_type, 0.082),
                )
            )

    graph.add_walk_transfers(max_transfer_km=0.25)
    return graph


@router.post("/routes/recommend", response_model=RouteRecommendationResponse)
def recommend_optimal_routes(
    payload: RouteRecommendRequest,
    db: Session = Depends(get_db),
) -> RouteRecommendationResponse:
    if payload.origin_stop_id == payload.destination_stop_id:
        raise ConflictError("Origin and destination stops must differ.", code="SAME_ORIGIN_DESTINATION")

    origin = db.query(BusStop).filter(BusStop.id == payload.origin_stop_id).first()
    dest = db.query(BusStop).filter(BusStop.id == payload.destination_stop_id).first()
    if origin is None or dest is None:
        raise NotFoundError("Origin or destination bus stop not found.", code="STOP_NOT_FOUND")

    graph = _build_transit_graph_from_db(db)
    paths = recommend_routes(
        graph=graph,
        origin_stop_id=payload.origin_stop_id,
        destination_stop_id=payload.destination_stop_id,
        algorithm=payload.algorithm,
        priority=payload.priority,
        prefer_ev=payload.prefer_ev,
        require_accessible=payload.require_accessible,
        max_transfers=payload.max_transfers,
        k_alternatives=payload.k_alternatives,
    )

    options = [
        RecommendedRouteOption(
            rank=p.rank,
            algorithm_used=p.algorithm_used,
            route_codes=p.route_codes,
            stop_ids=p.stop_ids,
            stop_names=p.stop_names,
            total_distance_km=p.total_distance_km,
            total_time_min=p.total_time_min,
            estimated_emissions_kg=p.estimated_emissions_kg,
            estimated_operating_cost=p.estimated_operating_cost,
            transfers=p.transfers,
            uses_ev=p.uses_ev,
            objective_score=p.objective_score,
            explanations=p.explanations,
            segments=[
                RouteSegmentSummary(
                    from_stop_id=s.from_stop_id,
                    to_stop_id=s.to_stop_id,
                    route_code=s.route_code,
                    route_name=s.route_name,
                    distance_km=s.distance_km,
                    base_time_min=s.base_time_min,
                    is_ev=s.is_ev,
                    is_transfer=s.is_transfer,
                )
                for s in p.segments
            ],
        )
        for p in paths
    ]

    return RouteRecommendationResponse(
        origin_stop_id=payload.origin_stop_id,
        destination_stop_id=payload.destination_stop_id,
        priority=payload.priority,
        algorithm=payload.algorithm,
        recommendations=options,
        emission_disclosure=(
            "Emission figures are documented-factor estimates per passenger-km "
            "(EV grid proxy 0.025 kg/km; diesel proxy 0.082 kg/km), not direct tailpipe measurements."
        ),
    )


@router.post("/fleet/allocate", response_model=FleetAllocationResponse)
def allocate_fleet_to_routes(
    payload: FleetAllocationRequest,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> FleetAllocationResponse:
    demand_map: Dict[str, int] = {d.route_id: d.expected_passengers for d in payload.route_demands}
    active_routes = db.query(Route).filter(Route.is_active.is_(True)).all()
    route_specs: List[RouteDemandSpec] = [
        RouteDemandSpec(
            route_id=r.id,
            route_code=r.route_code,
            expected_passengers=demand_map.get(r.id, 25),
            ev_preferred=r.ev_preferred,
        )
        for r in active_routes
    ]

    bus_query = db.query(Bus, Vehicle).join(Vehicle, Bus.vehicle_id == Vehicle.id)
    if current_user.role == UserRole.OPERATOR and current_user.operator_profile is not None:
        bus_query = bus_query.filter(Vehicle.operator_id == current_user.operator_profile.id)

    vehicle_specs = [
        AvailableVehicleSpec(
            vehicle_id=vehicle.id,
            bus_code=bus.bus_code,
            capacity=vehicle.capacity,
            is_ev=vehicle.is_ev,
            battery_soc_percent=vehicle.battery_soc_percent,
            operating_cost_per_km=OPERATING_COST_PER_KM.get(vehicle.fuel_type, 1.4),
            status=vehicle.status,
        )
        for bus, vehicle in bus_query.all()
    ]

    result = optimize_fleet_allocation(
        routes=route_specs,
        vehicles=vehicle_specs,
        min_ev_soc_percent=payload.min_ev_soc_percent,
    )
    return FleetAllocationResponse(
        assignments=[FleetAssignmentItem(**a) for a in result["assignments"]],  # type: ignore[arg-type]
        unassigned_routes=result["unassigned_routes"],  # type: ignore[arg-type]
        ev_assignments_count=int(result["ev_assignments_count"]),  # type: ignore[arg-type]
        total_assignments=int(result["total_assignments"]),  # type: ignore[arg-type]
    )
