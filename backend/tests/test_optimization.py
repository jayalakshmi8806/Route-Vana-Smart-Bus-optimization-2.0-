"""Unit and integration tests for Phase 7 route & fleet optimization."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.optimization.fleet_optimizer import (
    AvailableVehicleSpec,
    RouteDemandSpec,
    optimize_fleet_allocation,
)
from ai_engine.optimization.route_optimizer import (
    StopNode,
    TransitEdge,
    TransitGraph,
    find_optimal_path,
    recommend_routes,
)
from app.models.fleet import Bus, Vehicle
from app.models.transit import BusStop, Route, RouteStop
from app.models.user import Operator


def _build_two_corridor_graph() -> TransitGraph:
    g = TransitGraph()
    g.add_node(StopNode("A", "S-A", "Origin A", 12.970, 77.570, wheelchair_accessible=True))
    g.add_node(StopNode("B", "S-B", "Mid B (Diesel)", 12.978, 77.580, wheelchair_accessible=False))
    g.add_node(StopNode("C", "S-C", "Mid C (EV)", 12.982, 77.585, wheelchair_accessible=True))
    g.add_node(StopNode("D", "S-D", "Destination D", 12.990, 77.600, wheelchair_accessible=True))

    # Faster diesel direct corridor (high emissions, inaccessible mid stop)
    g.add_edge(TransitEdge("A", "B", "r-fast", "R-FAST", "Fast Diesel", 2.0, 5.0, congestion_index=0.1, is_ev=False, emission_kg_per_km=0.085))
    g.add_edge(TransitEdge("B", "D", "r-fast", "R-FAST", "Fast Diesel", 2.5, 6.0, congestion_index=0.1, is_ev=False, emission_kg_per_km=0.085))

    # Green EV corridor (slightly longer time, low emissions, wheelchair accessible)
    g.add_edge(TransitEdge("A", "C", "r-ev", "EV-GREEN", "Green EV", 2.3, 7.0, congestion_index=0.15, is_ev=True, emission_kg_per_km=0.025))
    g.add_edge(TransitEdge("C", "D", "r-ev", "EV-GREEN", "Green EV", 2.7, 7.5, congestion_index=0.15, is_ev=True, emission_kg_per_km=0.025))
    return g


def test_astar_matches_dijkstra_and_respects_priorities_and_constraints() -> None:
    graph = _build_two_corridor_graph()

    # A* and Dijkstra produce identical optimal score for fastest & greenest profiles
    for profile in ("fastest", "greenest", "balanced"):
        d_res, _ = find_optimal_path(graph, "A", "D", algorithm="dijkstra", priority=profile)  # type: ignore[arg-type]
        a_res, _ = find_optimal_path(graph, "A", "D", algorithm="astar", priority=profile)  # type: ignore[arg-type]
        assert d_res is not None and a_res is not None
        assert d_res.objective_score == a_res.objective_score
        assert d_res.route_codes == a_res.route_codes

    # Greenest chooses EV-GREEN; Fastest (without EV preference) chooses R-FAST
    greenest, _ = find_optimal_path(graph, "A", "D", algorithm="astar", priority="greenest", prefer_ev=True)
    fastest, _ = find_optimal_path(graph, "A", "D", algorithm="astar", priority="fastest", prefer_ev=False)
    assert greenest is not None and fastest is not None
    assert greenest.route_codes == ["EV-GREEN"]
    assert fastest.route_codes == ["R-FAST"]

    # Accessibility constraint forces EV-GREEN even under fastest profile because B is inaccessible
    accessible, _ = find_optimal_path(
        graph, "A", "D", algorithm="astar", priority="fastest", prefer_ev=False, require_accessible=True
    )
    assert accessible is not None
    assert accessible.route_codes == ["EV-GREEN"]

    # Ranked k-alternatives returns both distinct corridors with comparative explanation
    alts = recommend_routes(graph, "A", "D", algorithm="astar", priority="balanced", k_alternatives=3)
    assert len(alts) == 2
    assert alts[0].rank == 1 and alts[1].rank == 2
    assert any("Alternative #2" in exp for exp in alts[1].explanations)


def test_fleet_optimizer_prioritizes_ev_with_adequate_soc() -> None:
    routes = [
        RouteDemandSpec("r1", "EV-12", expected_passengers=35, ev_preferred=True),
        RouteDemandSpec("r2", "R-04", expected_passengers=28, ev_preferred=False),
    ]
    vehicles = [
        AvailableVehicleSpec("v-low-soc", "EV-LOW", 45, is_ev=True, battery_soc_percent=12.0, operating_cost_per_km=0.95),
        AvailableVehicleSpec("v-ev-ok", "EV-OK", 45, is_ev=True, battery_soc_percent=85.0, operating_cost_per_km=0.95),
        AvailableVehicleSpec("v-diesel", "DS-01", 40, is_ev=False, battery_soc_percent=None, operating_cost_per_km=1.55),
    ]
    result = optimize_fleet_allocation(routes, vehicles, min_ev_soc_percent=25.0)
    assert result["total_assignments"] == 2
    assert result["ev_assignments_count"] == 1
    first = result["assignments"][0]
    assert first["route_code"] == "EV-12"
    assert first["bus_code"] == "EV-OK"


def test_optimization_endpoints_end_to_end(client: TestClient, db_session: Session) -> None:
    op_res = client.post("/api/v1/auth/session", headers={"Authorization": "Bearer operator-token"})
    op = Operator(user_id=op_res.json()["user"]["id"], agency_name="Opt Transit", license_number="LIC-OPT-1")
    db_session.add(op)
    db_session.flush()

    s1 = BusStop(stop_code="OPT-1", name="Central", latitude=12.970, longitude=77.570)
    s2 = BusStop(stop_code="OPT-2", name="Park", latitude=12.980, longitude=77.585)
    s3 = BusStop(stop_code="OPT-3", name="Campus", latitude=12.990, longitude=77.605)
    db_session.add_all([s1, s2, s3])
    db_session.flush()

    r_ev = Route(
        route_code="EV-12",
        name="Central — Campus EV",
        origin_name="Central",
        destination_name="Campus",
        distance_km=6.0,
        estimated_duration_min=18,
        base_fare=1.75,
        ev_preferred=True,
    )
    r_ds = Route(
        route_code="R-04",
        name="Central — Campus Direct",
        origin_name="Central",
        destination_name="Campus",
        distance_km=5.2,
        estimated_duration_min=14,
        base_fare=1.50,
        ev_preferred=False,
    )
    db_session.add_all([r_ev, r_ds])
    db_session.flush()

    db_session.add_all([
        RouteStop(route_id=r_ev.id, stop_id=s1.id, stop_sequence=1, distance_from_start_km=0.0, scheduled_offset_min=0),
        RouteStop(route_id=r_ev.id, stop_id=s2.id, stop_sequence=2, distance_from_start_km=3.0, scheduled_offset_min=9),
        RouteStop(route_id=r_ev.id, stop_id=s3.id, stop_sequence=3, distance_from_start_km=6.0, scheduled_offset_min=18),
        RouteStop(route_id=r_ds.id, stop_id=s1.id, stop_sequence=1, distance_from_start_km=0.0, scheduled_offset_min=0),
        RouteStop(route_id=r_ds.id, stop_id=s3.id, stop_sequence=2, distance_from_start_km=5.2, scheduled_offset_min=14),
    ])

    v_ev = Vehicle(operator_id=op.id, registration_plate="RV-OPT-EV", fuel_type="electric", is_ev=True, battery_soc_percent=90.0, capacity=45)
    v_ds = Vehicle(operator_id=op.id, registration_plate="RV-OPT-DS", fuel_type="diesel", is_ev=False, capacity=45)
    db_session.add_all([v_ev, v_ds])
    db_session.flush()
    db_session.add_all([
        Bus(vehicle_id=v_ev.id, bus_code="BUS-OPT-EV", current_route_id=r_ev.id),
        Bus(vehicle_id=v_ds.id, bus_code="BUS-OPT-DS", current_route_id=r_ds.id),
    ])
    db_session.commit()

    rec_res = client.post(
        "/api/v1/optimization/routes/recommend",
        json={
            "origin_stop_id": s1.id,
            "destination_stop_id": s3.id,
            "algorithm": "astar",
            "priority": "greenest",
            "prefer_ev": True,
            "k_alternatives": 3,
        },
    )
    assert rec_res.status_code == 200
    recs = rec_res.json()["recommendations"]
    assert len(recs) == 2
    assert recs[0]["route_codes"] == ["EV-12"]
    assert recs[0]["uses_ev"] is True

    # Same origin & destination rejected
    same_stop = client.post(
        "/api/v1/optimization/routes/recommend",
        json={"origin_stop_id": s1.id, "destination_stop_id": s1.id},
    )
    assert same_stop.status_code == 409

    # Passenger cannot run fleet allocation
    pax_denied = client.post(
        "/api/v1/optimization/fleet/allocate",
        headers={"Authorization": "Bearer passenger-token"},
        json={},
    )
    assert pax_denied.status_code == 403

    op_alloc = client.post(
        "/api/v1/optimization/fleet/allocate",
        headers={"Authorization": "Bearer operator-token"},
        json={"route_demands": [{"route_id": r_ev.id, "expected_passengers": 30}]},
    )
    assert op_alloc.status_code == 200
    assert op_alloc.json()["ev_assignments_count"] == 1
