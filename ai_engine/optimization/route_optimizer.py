"""Deterministic graph & constraint-based transit route optimizer.

Strictly separated from ML prediction modules (LSTM / traffic / demand).
Uses Dijkstra's algorithm and A* search with admissible Haversine heuristics
over multi-criteria edge costs (time, congestion, demand, capacity, vehicle
availability, operating cost, EV availability, and estimated emissions).
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional, Set, Tuple

AlgorithmType = Literal["dijkstra", "astar"]
OptimizationPriority = Literal["balanced", "fastest", "greenest", "lowest_cost"]

EARTH_RADIUS_KM = 6371.0
MAX_TRANSIT_SPEED_KMH = 70.0  # Admissible upper bound for A* heuristic


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lambda / 2.0) ** 2)
    return EARTH_RADIUS_KM * (2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)))


@dataclass(frozen=True)
class StopNode:
    stop_id: str
    stop_code: str
    name: str
    latitude: float
    longitude: float
    wheelchair_accessible: bool = True


@dataclass(frozen=True)
class TransitEdge:
    from_stop_id: str
    to_stop_id: str
    route_id: str
    route_code: str
    route_name: str
    distance_km: float
    base_time_min: float
    congestion_index: float = 0.2      # 0..1
    occupancy_ratio: float = 0.35      # 0..1
    capacity: int = 45
    vehicle_available: bool = True
    is_ev: bool = False
    operating_cost_per_km: float = 1.4
    emission_kg_per_km: float = 0.08   # per-passenger documented proxy
    is_transfer: bool = False


@dataclass(frozen=True)
class OptimizationWeights:
    time_weight: float
    emission_weight: float
    cost_weight: float
    crowd_weight: float
    ev_bonus: float

    @classmethod
    def for_priority(cls, priority: OptimizationPriority, prefer_ev: bool = True) -> "OptimizationWeights":
        ev_bonus = 0.35 if prefer_ev else 0.0
        if priority == "fastest":
            return cls(time_weight=1.0, emission_weight=0.15, cost_weight=0.1, crowd_weight=0.35, ev_bonus=ev_bonus)
        if priority == "greenest":
            return cls(time_weight=0.35, emission_weight=3.2, cost_weight=0.1, crowd_weight=0.4, ev_bonus=ev_bonus + 0.5)
        if priority == "lowest_cost":
            return cls(time_weight=0.45, emission_weight=0.25, cost_weight=1.6, crowd_weight=0.3, ev_bonus=ev_bonus)
        return cls(time_weight=0.75, emission_weight=1.1, cost_weight=0.35, crowd_weight=0.55, ev_bonus=ev_bonus)


@dataclass
class RoutePathResult:
    rank: int
    algorithm_used: AlgorithmType
    stop_ids: List[str]
    stop_names: List[str]
    route_codes: List[str]
    segments: List[TransitEdge]
    total_distance_km: float
    total_time_min: float
    estimated_emissions_kg: float
    estimated_operating_cost: float
    transfers: int
    uses_ev: bool
    objective_score: float
    explanations: List[str] = field(default_factory=list)


class TransitGraph:
    """Directed multi-graph of bus stops and route/transfer segments."""

    def __init__(self) -> None:
        self.nodes: Dict[str, StopNode] = {}
        self.adj: Dict[str, List[TransitEdge]] = {}

    def add_node(self, node: StopNode) -> None:
        self.nodes[node.stop_id] = node
        self.adj.setdefault(node.stop_id, [])

    def add_edge(self, edge: TransitEdge) -> None:
        self.adj.setdefault(edge.from_stop_id, []).append(edge)

    def add_walk_transfers(self, max_transfer_km: float = 0.25) -> None:
        """Connect nearby stops across different routes with low-speed walking transfers."""
        node_list = list(self.nodes.values())
        for i, n1 in enumerate(node_list):
            for n2 in node_list[i + 1 :]:
                dist_km = haversine_km(n1.latitude, n1.longitude, n2.latitude, n2.longitude)
                if 0.0 < dist_km <= max_transfer_km:
                    walk_min = max(1.5, round((dist_km / 4.5) * 60.0, 2))
                    for a, b in ((n1, n2), (n2, n1)):
                        self.add_edge(
                            TransitEdge(
                                from_stop_id=a.stop_id,
                                to_stop_id=b.stop_id,
                                route_id="TRANSFER",
                                route_code="WALK",
                                route_name="Walk Transfer",
                                distance_km=round(dist_km, 3),
                                base_time_min=walk_min,
                                congestion_index=0.0,
                                occupancy_ratio=0.0,
                                capacity=999,
                                vehicle_available=True,
                                is_ev=True,
                                operating_cost_per_km=0.0,
                                emission_kg_per_km=0.0,
                                is_transfer=True,
                            )
                        )


def compute_edge_cost(
    edge: TransitEdge,
    weights: OptimizationWeights,
    prev_route_id: Optional[str] = None,
    penalized_route_ids: Optional[Set[str]] = None,
) -> float:
    """Compute strictly non-negative multi-objective traversal cost for an edge."""
    if edge.is_transfer:
        return round(edge.base_time_min * weights.time_weight + 2.0, 4)

    effective_time = edge.base_time_min * (1.0 + 0.65 * edge.congestion_index)
    emissions = edge.distance_km * edge.emission_kg_per_km
    op_cost = edge.distance_km * edge.operating_cost_per_km
    crowd_penalty = max(0.0, edge.occupancy_ratio - 0.5) * 8.0
    transfer_penalty = 2.5 if (prev_route_id is not None and prev_route_id != edge.route_id) else 0.0
    ev_discount = weights.ev_bonus * edge.distance_km if edge.is_ev else 0.0
    diversity_penalty = 25.0 if (penalized_route_ids and edge.route_id in penalized_route_ids) else 0.0

    raw_score = (
        weights.time_weight * effective_time
        + weights.emission_weight * emissions
        + weights.cost_weight * op_cost
        + weights.crowd_weight * crowd_penalty
        + transfer_penalty
        + diversity_penalty
        - ev_discount
    )
    # Keep edge weights strictly positive (>= 0.05 * distance) so A* heuristic remains admissible
    floor = max(0.05 * edge.distance_km, 0.05)
    return round(max(floor, raw_score), 4)


def _admissible_heuristic(
    graph: TransitGraph,
    node_id: str,
    goal_id: str,
    weights: OptimizationWeights,
) -> float:
    n1 = graph.nodes.get(node_id)
    n2 = graph.nodes.get(goal_id)
    if n1 is None or n2 is None:
        return 0.0
    dist_km = haversine_km(n1.latitude, n1.longitude, n2.latitude, n2.longitude)
    min_possible_time = (dist_km / MAX_TRANSIT_SPEED_KMH) * 60.0
    return min(0.05 * dist_km, weights.time_weight * min_possible_time)


def find_optimal_path(
    graph: TransitGraph,
    origin_stop_id: str,
    destination_stop_id: str,
    algorithm: AlgorithmType = "astar",
    priority: OptimizationPriority = "balanced",
    prefer_ev: bool = True,
    require_accessible: bool = False,
    max_transfers: int = 2,
    penalized_route_ids: Optional[Set[str]] = None,
) -> Tuple[Optional[RoutePathResult], int]:
    """Run Dijkstra or A* search respecting vehicle availability, capacity, and accessibility."""
    if origin_stop_id not in graph.nodes or destination_stop_id not in graph.nodes:
        return None, 0

    weights = OptimizationWeights.for_priority(priority, prefer_ev=prefer_ev)

    # State: (stop_id, current_route_id, transfers_used)
    start_state = (origin_stop_id, None, 0)
    best_g: Dict[Tuple[str, Optional[str], int], float] = {start_state: 0.0}
    parent: Dict[Tuple[str, Optional[str], int], Tuple[Tuple[str, Optional[str], int], TransitEdge]] = {}

    counter = 0
    start_h = _admissible_heuristic(graph, origin_stop_id, destination_stop_id, weights) if algorithm == "astar" else 0.0
    heap: List[Tuple[float, float, int, Tuple[str, Optional[str], int]]] = [(start_h, 0.0, counter, start_state)]
    expansions = 0

    while heap:
        _f, g, _cnt, state = heapq.heappop(heap)
        stop_id, curr_route, transfers = state
        if g > best_g.get(state, float("inf")) + 1e-9:
            continue

        expansions += 1
        if stop_id == destination_stop_id:
            # Reconstruct path
            edges: List[TransitEdge] = []
            cur = state
            while cur in parent:
                prev_state, edge = parent[cur]
                edges.append(edge)
                cur = prev_state
            edges.reverse()
            return _assemble_result(graph, origin_stop_id, edges, algorithm, priority, g), expansions

        for edge in graph.adj.get(stop_id, []):
            if not edge.vehicle_available or edge.occupancy_ratio >= 0.99 or edge.capacity <= 0:
                continue
            target_node = graph.nodes.get(edge.to_stop_id)
            if target_node is None:
                continue
            if require_accessible and not target_node.wheelchair_accessible:
                continue

            next_transfers = transfers
            if curr_route is not None and curr_route != edge.route_id and not edge.is_transfer:
                next_transfers += 1
            elif edge.is_transfer and curr_route is not None:
                next_transfers += 1
            if next_transfers > max_transfers:
                continue

            step_cost = compute_edge_cost(edge, weights, prev_route_id=curr_route, penalized_route_ids=penalized_route_ids)
            next_g = g + step_cost
            next_route = curr_route if edge.is_transfer else edge.route_id
            next_state = (edge.to_stop_id, next_route, next_transfers)

            if next_g + 1e-9 < best_g.get(next_state, float("inf")):
                best_g[next_state] = next_g
                parent[next_state] = (state, edge)
                h = _admissible_heuristic(graph, edge.to_stop_id, destination_stop_id, weights) if algorithm == "astar" else 0.0
                counter += 1
                heapq.heappush(heap, (next_g + h, next_g, counter, next_state))

    return None, expansions


def _assemble_result(
    graph: TransitGraph,
    origin_stop_id: str,
    edges: List[TransitEdge],
    algorithm: AlgorithmType,
    priority: OptimizationPriority,
    objective_score: float,
) -> RoutePathResult:
    stop_ids = [origin_stop_id] + [e.to_stop_id for e in edges]
    stop_names = [graph.nodes[sid].name for sid in stop_ids]
    transit_edges = [e for e in edges if not e.is_transfer]

    route_codes: List[str] = []
    for e in transit_edges:
        if not route_codes or route_codes[-1] != e.route_code:
            route_codes.append(e.route_code)

    total_dist = round(sum(e.distance_km for e in edges), 2)
    total_time = round(
        sum(
            e.base_time_min if e.is_transfer else e.base_time_min * (1.0 + 0.65 * e.congestion_index)
            for e in edges
        ),
        1,
    )
    total_emissions = round(sum(e.distance_km * e.emission_kg_per_km for e in transit_edges), 3)
    total_cost = round(sum(e.distance_km * e.operating_cost_per_km for e in transit_edges), 2)
    transfers = max(0, len(route_codes) - 1)
    uses_ev = any(e.is_ev for e in transit_edges) and all(e.is_ev for e in transit_edges)

    explanations = [
        f"Computed via {algorithm.upper()} graph search under '{priority}' optimization profile.",
        f"Estimated travel time {total_time} min across {total_dist} km with {transfers} transfer(s).",
    ]
    if uses_ev:
        explanations.append("Prioritized zero-tailpipe EV corridor to minimize estimated trip emissions.")
    elif any(e.is_ev for e in transit_edges):
        explanations.append("Includes partial EV transit leg alongside standard bus service.")
    if transit_edges:
        avg_cong = sum(e.congestion_index for e in transit_edges) / len(transit_edges)
        explanations.append(f"Accounts for segment congestion index ({avg_cong:.2f}) and vehicle seat capacity.")

    return RoutePathResult(
        rank=1,
        algorithm_used=algorithm,
        stop_ids=stop_ids,
        stop_names=stop_names,
        route_codes=route_codes,
        segments=edges,
        total_distance_km=total_dist,
        total_time_min=total_time,
        estimated_emissions_kg=total_emissions,
        estimated_operating_cost=total_cost,
        transfers=transfers,
        uses_ev=uses_ev,
        objective_score=round(objective_score, 3),
        explanations=explanations,
    )


def recommend_routes(
    graph: TransitGraph,
    origin_stop_id: str,
    destination_stop_id: str,
    algorithm: AlgorithmType = "astar",
    priority: OptimizationPriority = "balanced",
    prefer_ev: bool = True,
    require_accessible: bool = False,
    max_transfers: int = 2,
    k_alternatives: int = 3,
) -> List[RoutePathResult]:
    """Return top-k distinct route recommendations with comparative explanations."""
    results: List[RoutePathResult] = []
    seen_signatures: Set[Tuple[str, ...]] = set()
    penalized: Set[str] = set()

    for attempt in range(k_alternatives + 2):
        if len(results) >= k_alternatives:
            break
        res, _expansions = find_optimal_path(
            graph=graph,
            origin_stop_id=origin_stop_id,
            destination_stop_id=destination_stop_id,
            algorithm=algorithm,
            priority=priority,
            prefer_ev=prefer_ev,
            require_accessible=require_accessible,
            max_transfers=max_transfers,
            penalized_route_ids=penalized if attempt > 0 else None,
        )
        if res is None:
            break

        sig = tuple(res.route_codes)
        if sig not in seen_signatures:
            seen_signatures.add(sig)
            res.rank = len(results) + 1
            results.append(res)

        for e in res.segments:
            if not e.is_transfer:
                penalized.add(e.route_id)

    if len(results) > 1:
        best = results[0]
        for alt in results[1:]:
            time_diff = round(alt.total_time_min - best.total_time_min, 1)
            em_diff = round(alt.estimated_emissions_kg - best.estimated_emissions_kg, 3)
            alt.explanations.append(
                f"Alternative #{alt.rank}: {time_diff:+.1f} min travel time and {em_diff:+.3f} kg CO2e vs. top choice."
            )

    return results
