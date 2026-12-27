"""Constraint-based fleet dispatch & EV prioritization optimizer for operators."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class RouteDemandSpec:
    route_id: str
    route_code: str
    expected_passengers: int
    ev_preferred: bool = True


@dataclass(frozen=True)
class AvailableVehicleSpec:
    vehicle_id: str
    bus_code: str
    capacity: int
    is_ev: bool
    battery_soc_percent: Optional[float]
    operating_cost_per_km: float
    status: str = "ACTIVE"


@dataclass(frozen=True)
class FleetAssignment:
    route_id: str
    route_code: str
    vehicle_id: str
    bus_code: str
    is_ev: bool
    capacity: int
    expected_passengers: int
    reason: str


def optimize_fleet_allocation(
    routes: List[RouteDemandSpec],
    vehicles: List[AvailableVehicleSpec],
    min_ev_soc_percent: float = 25.0,
) -> Dict[str, object]:
    """Assign available vehicles to routes, prioritizing EVs with sufficient SoC and capacity."""
    eligible_vehicles = [
        v
        for v in vehicles
        if v.status == "ACTIVE" and (not v.is_ev or (v.battery_soc_percent or 0.0) >= min_ev_soc_percent)
    ]

    # Sort routes by demand descending and EV preference
    sorted_routes = sorted(routes, key=lambda r: (r.ev_preferred, r.expected_passengers), reverse=True)
    used_vehicle_ids: set[str] = set()
    assignments: List[FleetAssignment] = []
    unassigned_routes: List[Dict[str, object]] = []

    for route in sorted_routes:
        candidates = [
            v
            for v in eligible_vehicles
            if v.vehicle_id not in used_vehicle_ids and v.capacity >= route.expected_passengers
        ]
        fallback_used = False
        if not candidates:
            candidates = [v for v in eligible_vehicles if v.vehicle_id not in used_vehicle_ids]
            fallback_used = True

        if not candidates:
            unassigned_routes.append(
                {
                    "route_id": route.route_id,
                    "route_code": route.route_code,
                    "reason": "No active vehicles remaining in fleet pool.",
                }
            )
            continue

        # Score candidate: EV bonus when ev_preferred, tight capacity fit, lower operating cost
        def _score(v: AvailableVehicleSpec) -> tuple[int, int, float]:
            ev_rank = 0 if (route.ev_preferred and v.is_ev) else (1 if v.is_ev else 2)
            excess_cap = abs(v.capacity - route.expected_passengers)
            return (ev_rank, excess_cap, v.operating_cost_per_km)

        chosen = min(candidates, key=_score)
        used_vehicle_ids.add(chosen.vehicle_id)

        if fallback_used:
            reason = (
                f"Assigned largest available vehicle ({chosen.bus_code}, cap {chosen.capacity}) "
                f"below peak demand ({route.expected_passengers}); consider supplemental dispatch."
            )
        elif chosen.is_ev and route.ev_preferred:
            reason = f"Prioritized EV {chosen.bus_code} (SoC {chosen.battery_soc_percent or 0:.0f}%, cap {chosen.capacity})."
        else:
            reason = f"Matched {chosen.bus_code} (cap {chosen.capacity}) for demand {route.expected_passengers}."

        assignments.append(
            FleetAssignment(
                route_id=route.route_id,
                route_code=route.route_code,
                vehicle_id=chosen.vehicle_id,
                bus_code=chosen.bus_code,
                is_ev=chosen.is_ev,
                capacity=chosen.capacity,
                expected_passengers=route.expected_passengers,
                reason=reason,
            )
        )

    ev_assigned = sum(1 for a in assignments if a.is_ev)
    return {
        "assignments": [a.__dict__ for a in assignments],
        "unassigned_routes": unassigned_routes,
        "ev_assignments_count": ev_assigned,
        "total_assignments": len(assignments),
    }
