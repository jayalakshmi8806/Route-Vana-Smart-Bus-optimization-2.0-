"""RouteVana City administration analytics, operator management, and service alerts endpoints."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_engine.green.carbon_estimator import estimate_trip_emissions
from ai_engine.models.traffic_prediction.estimator import estimate_traffic_state
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import UserRole, require_roles
from app.models.fleet import EVEnergyLog, Vehicle
from app.models.sustainability import Notification
from app.models.telemetry import VehicleLocation
from app.models.ticketing import Payment, Ticket
from app.models.transit import BusStop, Route
from app.models.user import Operator, User
from app.schemas.fleet_city import (
    CityAnalyticsResponse,
    OperatorStatusUpdateRequest,
    OperatorSummaryResponse,
    ServiceAlertCreateRequest,
    ServiceAlertResponse,
)
from app.schemas.predictions import TrafficSegmentResponse
from app.services.fleet_city_service import (
    build_route_performance,
    get_latest_vehicle_snapshots,
)

router = APIRouter(tags=["city-analytics", "alerts"])


@router.get("/analytics/city", response_model=CityAnalyticsResponse)
def get_city_analytics(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> CityAnalyticsResponse:
    operators = db.query(Operator, User).join(User, Operator.user_id == User.id).all()
    vehicles = db.query(Vehicle).all()
    routes = db.query(Route).filter(Route.is_active.is_(True)).order_by(Route.route_code.asc()).all()
    total_stops = db.query(BusStop).count()

    live = get_latest_vehicle_snapshots(db)
    device_gps_count = sum(1 for item in live if not item.is_simulated)
    simulated_gps_count = sum(1 for item in live if item.is_simulated)

    total_vehicles = len(vehicles)
    ev_vehicles = sum(1 for v in vehicles if v.is_ev)
    ev_share = round((ev_vehicles / total_vehicles) * 100.0, 1) if total_vehicles else 0.0

    tickets = db.query(Ticket).all()
    confirmed_payments = (
        db.query(Payment).filter(Payment.status.in_(["SUCCEEDED", "PAID", "SANDBOX_PAID"])).all()
    )
    confirmed_total = round(sum(p.amount for p in confirmed_payments), 2)

    ev_logs = db.query(EVEnergyLog).all()
    total_ev_energy_kwh = round(sum(log.energy_consumed_kwh for log in ev_logs), 2)

    # Estimate avoided CO2 using documented carbon estimator factors over completed/active tickets
    route_distance_map = {r.id: max(1.0, r.distance_km) for r in routes}
    total_avoided_kg = 0.0
    for ticket in tickets:
        dist_km = route_distance_map.get(ticket.route_id, 5.0)
        est = estimate_trip_emissions(distance_km=dist_km, selected_mode="electric_bus")
        total_avoided_kg += max(0.0, float(est["estimated_emissions_avoided_kg"]))

    now_utc = datetime.now(timezone.utc)
    traffic_segments: List[TrafficSegmentResponse] = []
    for route in routes:
        recent_real = (
            db.query(VehicleLocation)
            .filter(VehicleLocation.route_id == route.id, VehicleLocation.is_simulated.is_(False))
            .order_by(VehicleLocation.recorded_at.desc())
            .limit(5)
            .all()
        )
        obs_speed = (
            float(sum(loc.speed_kmh for loc in recent_real) / len(recent_real))
            if recent_real
            else None
        )
        est = estimate_traffic_state(
            observed_speed_kmh=obs_speed,
            hour_utc=now_utc.hour,
            is_weekend=now_utc.weekday() >= 5,
            route_distance_km=max(route.distance_km, 1.0),
        )
        traffic_segments.append(
            TrafficSegmentResponse(
                route_id=route.id,
                route_code=route.route_code,
                route_name=route.name,
                congestion_level=est.congestion_level,
                average_speed_kmh=est.average_speed_kmh,
                predicted_delay_minutes=est.predicted_delay_minutes,
                congestion_index=est.congestion_index,
                data_source=est.data_source,
                observed_at=now_utc,
            )
        )

    alerts = (
        db.query(Notification)
        .filter(Notification.user_id.is_(None))
        .order_by(Notification.created_at.desc())
        .limit(10)
        .all()
    )

    return CityAnalyticsResponse(
        total_operators=len(operators),
        active_operators=sum(1 for _op, user in operators if user.is_active),
        total_routes=len(routes),
        total_stops=total_stops,
        total_vehicles=total_vehicles,
        active_vehicles=sum(1 for v in vehicles if v.status == "ACTIVE"),
        ev_vehicles=ev_vehicles,
        ev_fleet_share_percent=ev_share,
        device_gps_count=device_gps_count,
        simulated_gps_count=simulated_gps_count,
        tickets_issued=len(tickets),
        confirmed_payments_total=confirmed_total,
        total_ev_energy_kwh=total_ev_energy_kwh,
        estimated_network_co2_avoided_kg=round(total_avoided_kg, 2),
        emission_estimate_note=(
            "Modelled estimate based on documented DEFRA/IEA bus vs. single-occupancy car emission "
            "factors across issued tickets; not a tailpipe sensor measurement."
        ),
        live_vehicles=live,
        traffic_segments=traffic_segments,
        route_performance=build_route_performance(db),
        recent_alerts=[ServiceAlertResponse.model_validate(a) for a in alerts],
    )


@router.get("/city/operators", response_model=List[OperatorSummaryResponse])
def list_city_operators(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[OperatorSummaryResponse]:
    rows = db.query(Operator, User).join(User, Operator.user_id == User.id).order_by(Operator.agency_name.asc()).all()
    summaries: List[OperatorSummaryResponse] = []
    for op, user in rows:
        vehicles = db.query(Vehicle).filter(Vehicle.operator_id == op.id).all()
        summaries.append(
            OperatorSummaryResponse(
                operator_id=op.id,
                user_id=user.id,
                agency_name=op.agency_name,
                license_number=op.license_number,
                region_code=op.region_code,
                is_active=user.is_active,
                vehicle_count=len(vehicles),
                ev_count=sum(1 for v in vehicles if v.is_ev),
                active_vehicle_count=sum(1 for v in vehicles if v.status == "ACTIVE"),
            )
        )
    return summaries


@router.patch("/city/operators/{operator_id}", response_model=OperatorSummaryResponse)
def update_city_operator(
    operator_id: str,
    payload: OperatorStatusUpdateRequest,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OperatorSummaryResponse:
    row = (
        db.query(Operator, User)
        .join(User, Operator.user_id == User.id)
        .filter(Operator.id == operator_id)
        .first()
    )
    if row is None:
        raise NotFoundError(f"Operator '{operator_id}' not found.", code="OPERATOR_NOT_FOUND")
    op, user = row

    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.region_code is not None:
        op.region_code = payload.region_code.strip()

    db.commit()
    db.refresh(op)
    db.refresh(user)
    vehicles = db.query(Vehicle).filter(Vehicle.operator_id == op.id).all()
    return OperatorSummaryResponse(
        operator_id=op.id,
        user_id=user.id,
        agency_name=op.agency_name,
        license_number=op.license_number,
        region_code=op.region_code,
        is_active=user.is_active,
        vehicle_count=len(vehicles),
        ev_count=sum(1 for v in vehicles if v.is_ev),
        active_vehicle_count=sum(1 for v in vehicles if v.status == "ACTIVE"),
    )


@router.get("/notifications/alerts", response_model=List[ServiceAlertResponse])
def list_service_alerts(
    category: Optional[str] = None,
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[ServiceAlertResponse]:
    query = db.query(Notification).filter(Notification.user_id.is_(None))
    if category:
        query = query.filter(Notification.category == category)
    rows = query.order_by(Notification.created_at.desc()).limit(limit).all()
    return [ServiceAlertResponse.model_validate(row) for row in rows]


@router.post("/notifications/alerts", response_model=ServiceAlertResponse, status_code=status.HTTP_201_CREATED)
def publish_service_alert(
    payload: ServiceAlertCreateRequest,
    _user: User = Depends(require_roles(UserRole.OPERATOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ServiceAlertResponse:
    if payload.user_id is not None and db.query(User).filter(User.id == payload.user_id).first() is None:
        raise NotFoundError(f"User '{payload.user_id}' not found.", code="USER_NOT_FOUND")

    alert = Notification(
        user_id=payload.user_id,
        category=payload.category,
        title=payload.title.strip(),
        body=payload.body.strip(),
        is_read=False,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return ServiceAlertResponse.model_validate(alert)
