"""Pydantic v2 schemas for graph-based route and fleet optimization."""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class RouteRecommendRequest(BaseModel):
    origin_stop_id: str
    destination_stop_id: str
    algorithm: Literal["astar", "dijkstra"] = "astar"
    priority: Literal["balanced", "fastest", "greenest", "lowest_cost"] = "balanced"
    prefer_ev: bool = True
    require_accessible: bool = False
    max_transfers: int = Field(default=2, ge=0, le=5)
    k_alternatives: int = Field(default=3, ge=1, le=5)


class RouteSegmentSummary(BaseModel):
    from_stop_id: str
    to_stop_id: str
    route_code: str
    route_name: str
    distance_km: float
    base_time_min: float
    is_ev: bool
    is_transfer: bool


class RecommendedRouteOption(BaseModel):
    rank: int
    algorithm_used: str
    route_codes: List[str]
    stop_ids: List[str]
    stop_names: List[str]
    total_distance_km: float
    total_time_min: float
    estimated_emissions_kg: float
    estimated_operating_cost: float
    transfers: int
    uses_ev: bool
    objective_score: float
    explanations: List[str]
    segments: List[RouteSegmentSummary]


class RouteRecommendationResponse(BaseModel):
    origin_stop_id: str
    destination_stop_id: str
    priority: str
    algorithm: str
    recommendations: List[RecommendedRouteOption]
    emission_disclosure: str


class FleetRouteDemandInput(BaseModel):
    route_id: str
    expected_passengers: int = Field(default=25, ge=1, le=500)


class FleetAllocationRequest(BaseModel):
    min_ev_soc_percent: float = Field(default=25.0, ge=5.0, le=95.0)
    route_demands: List[FleetRouteDemandInput] = Field(default_factory=list)


class FleetAssignmentItem(BaseModel):
    route_id: str
    route_code: str
    vehicle_id: str
    bus_code: str
    is_ev: bool
    capacity: int
    expected_passengers: int
    reason: str


class FleetAllocationResponse(BaseModel):
    assignments: List[FleetAssignmentItem]
    unassigned_routes: List[dict]
    ev_assignments_count: int
    total_assignments: int
