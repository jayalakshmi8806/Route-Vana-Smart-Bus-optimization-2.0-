"""RouteVana Green endpoints: EV prioritization, energy tracking, and carbon estimation."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.green.carbon_estimator import estimate_trip_emissions
from app.core.database import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import Bus, EVEnergyLog, Vehicle
from app.models.transit import Route
from app.models.user import User
from app.schemas.green import (
    EmissionEstimateRequest,
    EmissionEstimateResponse,
    EVAnalyticsResponse,
    EVEnergyLogCreateRequest,
    EVEnergyLogResponse,
    EVRouteAssignRequest,
    EVRouteAssignResponse,
    EVStatusItem,
)

router = APIRouter(tags=["emissions", "green-ev"])


@router.post("/emissions/estimate", response_model=EmissionEstimateResponse)
def estimate_carbon_emissions(
    payload: EmissionEstimateRequest,
    db: Session = Depends(get_db),
) -> EmissionEstimateResponse:
    distance_km = payload.distance_km
    selected_mode = payload.selected_mode

    if payload.route_id:
        route = db.query(Route).filter(Route.id == payload.route_id).first()
        if route is None:
            raise NotFoundError(f"Route '{payload.route_id}' not found.", code="ROUTE_NOT_FOUND")
        if distance_km is None:
            distance_km = max(0.5, route.distance_km)

    if distance_km is None:
        raise ConflictError("Either distance_km or route_id is required.", code="MISSING_DISTANCE")

    est = estimate_trip_emissions(
        distance_km=distance_km,
        selected_mode=selected_mode,
        bus_occupancy=payload.bus_occupancy,
        car_occupancy=payload.car_occupancy,
        grid_intensity_kg_per_kwh=payload.grid_intensity_kg_per_kwh,
    )
    return EmissionEstimateResponse(**est)  # type: ignore[arg-type]


@router.get("/green/ev/status", response_model=List[EVStatusItem])
def list_ev_fleet_status(
    min_soc_percent: float = 25.0,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[EVStatusItem]:
    query = db.query(Vehicle, Bus).outerjoin(Bus, Bus.vehicle_id == Vehicle.id).filter(Vehicle.is_ev.is_(True))
    if current_user.role == UserRole.OPERATOR and current_user.operator_profile is not None:
        query = query.filter(Vehicle.operator_id == current_user.operator_profile.id)

    rows = query.order_by(Vehicle.battery_soc_percent.desc()).all()
    return [
        EVStatusItem(
            vehicle_id=v.id,
            bus_code=b.bus_code if b else None,
            registration_plate=v.registration_plate,
            status=v.status,
            battery_capacity_kwh=v.battery_capacity_kwh,
            battery_soc_percent=v.battery_soc_percent,
            current_route_id=b.current_route_id if b else None,
            available_for_dispatch=(v.status == "ACTIVE" and (v.battery_soc_percent or 0.0) >= min_soc_percent),
        )
        for v, b in rows
    ]


@router.post("/green/ev/energy-logs", response_model=EVEnergyLogResponse, status_code=status.HTTP_201_CREATED)
def record_ev_energy_usage(
    payload: EVEnergyLogCreateRequest,
    _user: User = Depends(require_roles(UserRole.DRIVER, UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> EVEnergyLogResponse:
    vehicle = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
    if vehicle is None:
        raise NotFoundError(f"Vehicle '{payload.vehicle_id}' not found.", code="VEHICLE_NOT_FOUND")
    if not vehicle.is_ev:
        raise ConflictError("Energy usage logs can only be recorded for EV vehicles.", code="NOT_AN_EV_VEHICLE")

    if payload.route_id and not db.query(Route).filter(Route.id == payload.route_id).first():
        raise NotFoundError(f"Route '{payload.route_id}' not found.", code="ROUTE_NOT_FOUND")

    recorded_at = payload.recorded_at or datetime.now(timezone.utc)
    log = EVEnergyLog(
        vehicle_id=vehicle.id,
        route_id=payload.route_id,
        energy_consumed_kwh=payload.energy_consumed_kwh,
        distance_km=payload.distance_km,
        soc_start_percent=payload.soc_start_percent,
        soc_end_percent=payload.soc_end_percent,
        recorded_at=recorded_at,
    )
    db.add(log)
    if payload.soc_end_percent is not None:
        vehicle.battery_soc_percent = payload.soc_end_percent
    db.commit()
    db.refresh(log)
    return EVEnergyLogResponse.model_validate(log)


@router.post("/green/ev/assign", response_model=EVRouteAssignResponse)
def prioritize_ev_for_route(
    payload: EVRouteAssignRequest,
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> EVRouteAssignResponse:
    route = db.query(Route).filter(Route.id == payload.route_id).first()
    if route is None:
        raise NotFoundError(f"Route '{payload.route_id}' not found.", code="ROUTE_NOT_FOUND")

    query = (
        db.query(Bus, Vehicle)
        .join(Vehicle, Bus.vehicle_id == Vehicle.id)
        .filter(Vehicle.is_ev.is_(True), Vehicle.status == "ACTIVE")
    )
    if current_user.role == UserRole.OPERATOR and current_user.operator_profile is not None:
        query = query.filter(Vehicle.operator_id == current_user.operator_profile.id)

    candidates = [
        (b, v)
        for b, v in query.all()
        if (v.battery_soc_percent or 0.0) >= payload.min_soc_percent
    ]
    if not candidates:
        raise ConflictError(
            "No eligible EV bus meets the minimum battery SoC and ACTIVE status.",
            code="NO_ELIGIBLE_EV",
        )

    # Prioritize highest SoC unassigned EV (or highest SoC overall if all assigned)
    candidates.sort(key=lambda pair: (pair[0].current_route_id is None, pair[1].battery_soc_percent or 0.0), reverse=True)
    chosen_bus, chosen_vehicle = candidates[0]
    chosen_bus.current_route_id = route.id
    db.commit()

    return EVRouteAssignResponse(
        route_id=route.id,
        route_code=route.route_code,
        vehicle_id=chosen_vehicle.id,
        bus_code=chosen_bus.bus_code,
        battery_soc_percent=chosen_vehicle.battery_soc_percent,
        reason=f"Prioritized EV {chosen_bus.bus_code} (SoC {chosen_vehicle.battery_soc_percent or 0:.0f}%) for route {route.route_code}.",
    )


@router.get("/green/ev/analytics", response_model=EVAnalyticsResponse)
def get_ev_utilization_analytics(
    current_user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> EVAnalyticsResponse:
    v_query = db.query(Vehicle)
    if current_user.role == UserRole.OPERATOR and current_user.operator_profile is not None:
        v_query = v_query.filter(Vehicle.operator_id == current_user.operator_profile.id)

    vehicles = v_query.all()
    total_fleet = len(vehicles)
    evs = [v for v in vehicles if v.is_ev]
    total_ev = len(evs)
    share = round((total_ev / total_fleet) * 100.0, 1) if total_fleet else 0.0
    active_avail = sum(1 for v in evs if v.status == "ACTIVE" and (v.battery_soc_percent or 0.0) >= 25.0)
    charging = sum(1 for v in evs if v.status == "CHARGING")

    ev_ids = {v.id for v in evs}
    logs = db.query(EVEnergyLog).filter(EVEnergyLog.vehicle_id.in_(ev_ids)).all() if ev_ids else []
    total_kwh = round(sum(l.energy_consumed_kwh for l in logs), 2)
    total_km = round(sum(l.distance_km for l in logs), 2)
    avg_kwh_km = round(total_kwh / total_km, 3) if total_km > 0 else None

    return EVAnalyticsResponse(
        total_fleet_vehicles=total_fleet,
        total_ev_vehicles=total_ev,
        ev_fleet_share_percent=share,
        active_ev_available=active_avail,
        charging_ev_count=charging,
        total_energy_kwh=total_kwh,
        total_ev_distance_km=total_km,
        avg_kwh_per_km=avg_kwh_km,
    )
