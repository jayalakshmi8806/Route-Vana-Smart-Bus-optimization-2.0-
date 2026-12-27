"""Eco-Points & sustainability rewards endpoints with strict journey-verification anti-fraud."""

from __future__ import annotations

import secrets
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
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, RouteVanaError
from app.core.database import get_db
from app.core.security import UserRole, get_current_user, require_roles
from app.models.sustainability import EcoPoint, RewardCatalogue, RewardRedemption
from app.models.ticketing import Ticket, TripHistory
from app.models.transit import Route
from app.models.user import Passenger, User
from app.schemas.rewards import (
    ClaimJourneyPointsRequest,
    ClaimJourneyPointsResponse,
    EcoBalanceResponse,
    EcoPointLedgerItem,
    RedeemRewardRequest,
    RewardCatalogueCreateRequest,
    RewardCatalogueItemResponse,
    RewardRedemptionResponse,
)

router = APIRouter(prefix="/rewards", tags=["rewards"])

BASE_TRANSIT_POINTS = 20
EV_CORRIDOR_BONUS_POINTS = 15
CAMPAIGN_BONUS_POINTS = 10
MAX_DAILY_VERIFIED_AWARDS = 6


def _ensure_passenger_profile(db: Session, user: User) -> Passenger:
    if user.passenger_profile is not None:
        return user.passenger_profile
    passenger = Passenger(user_id=user.id, eco_points_balance=0)
    db.add(passenger)
    db.flush()
    return passenger


@router.get("/balance", response_model=EcoBalanceResponse)
def get_eco_points_balance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EcoBalanceResponse:
    passenger = _ensure_passenger_profile(db, current_user)
    db.commit()

    ledger = (
        db.query(EcoPoint)
        .filter(EcoPoint.user_id == current_user.id)
        .order_by(EcoPoint.created_at.desc())
        .all()
    )
    trips = db.query(TripHistory).filter(TripHistory.user_id == current_user.id).all()
    total_co2 = round(sum(t.estimated_co2_saved_kg for t in trips), 3)

    return EcoBalanceResponse(
        balance=passenger.eco_points_balance,
        verified_trips_count=len(trips),
        total_estimated_co2_saved_kg=total_co2,
        ledger=[EcoPointLedgerItem.model_validate(item) for item in ledger],
    )


@router.post("/journeys/claim", response_model=ClaimJourneyPointsResponse, status_code=status.HTTP_201_CREATED)
def claim_verified_journey_points(
    payload: ClaimJourneyPointsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClaimJourneyPointsResponse:
    """Award Eco-Points strictly for a server-validated (`USED`) transit ticket.

    Never awards points on app open or for unvalidated/refunded tickets.
    """
    ticket = db.query(Ticket).filter(Ticket.id == payload.ticket_id).first()
    if ticket is None:
        raise NotFoundError(f"Ticket '{payload.ticket_id}' not found.", code="TICKET_NOT_FOUND")
    if ticket.user_id != current_user.id:
        raise AuthorizationError("Cannot claim Eco-Points for another user's ticket.", code="TICKET_OWNERSHIP_MISMATCH")
    if ticket.status != "USED":
        raise ConflictError(
            f"Ticket must be validated ('USED') before earning Eco-Points (current status: '{ticket.status}').",
            code="TICKET_NOT_VALIDATED_YET",
        )

    existing_trip = db.query(TripHistory).filter(TripHistory.ticket_id == ticket.id).first()
    if existing_trip is not None:
        raise ConflictError("Eco-Points have already been awarded for this journey.", code="POINTS_ALREADY_AWARDED")

    # Anti-fraud daily cap per UTC day
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_awards = (
        db.query(EcoPoint)
        .filter(
            EcoPoint.user_id == current_user.id,
            EcoPoint.is_verified_journey.is_(True),
            EcoPoint.created_at >= today_start,
        )
        .count()
    )
    if today_awards >= MAX_DAILY_VERIFIED_AWARDS:
        raise RouteVanaError(
            code="DAILY_REWARD_CAP_REACHED",
            message=f"Daily cap of {MAX_DAILY_VERIFIED_AWARDS} verified Eco-Points journeys reached.",
            status_code=429,
        )

    route = db.query(Route).filter(Route.id == ticket.route_id).first()
    distance_km = route.distance_km if route else 8.0
    is_ev_route = bool(route.ev_preferred) if route else False
    mode = "electric_bus" if is_ev_route else "diesel_bus"
    carbon_est = estimate_trip_emissions(distance_km=distance_km, selected_mode=mode)  # type: ignore[arg-type]
    co2_saved = float(carbon_est["estimated_emissions_avoided_kg"])  # type: ignore[arg-type]

    points = BASE_TRANSIT_POINTS
    breakdown = [f"Verified public transit trip: +{BASE_TRANSIT_POINTS} pts"]
    if is_ev_route:
        points += EV_CORRIDOR_BONUS_POINTS
        breakdown.append(f"EV lower-emission corridor bonus: +{EV_CORRIDOR_BONUS_POINTS} pts")
    if payload.campaign_code and payload.campaign_code.strip().upper() == "GREEN2026":
        points += CAMPAIGN_BONUS_POINTS
        breakdown.append(f"Sustainability campaign ({payload.campaign_code.strip().upper()}): +{CAMPAIGN_BONUS_POINTS} pts")

    now_utc = datetime.now(timezone.utc)
    trip = TripHistory(
        user_id=current_user.id,
        route_id=ticket.route_id,
        ticket_id=ticket.id,
        distance_km=distance_km,
        estimated_co2_saved_kg=co2_saved,
        boarded_at=ticket.validated_at or now_utc,
        completed_at=now_utc,
    )
    db.add(trip)
    db.flush()

    passenger = _ensure_passenger_profile(db, current_user)
    passenger.eco_points_balance += points

    db.add(
        EcoPoint(
            user_id=current_user.id,
            trip_id=trip.id,
            points_delta=points,
            activity_type="VERIFIED_GREEN_JOURNEY" if is_ev_route else "VERIFIED_TRANSIT_JOURNEY",
            is_verified_journey=True,
            notes=f"Ticket {ticket.ticket_code}",
        )
    )
    db.commit()
    db.refresh(passenger)

    return ClaimJourneyPointsResponse(
        trip_id=trip.id,
        points_awarded=points,
        new_balance=passenger.eco_points_balance,
        estimated_co2_saved_kg=co2_saved,
        breakdown=breakdown,
    )


@router.get("/catalogue", response_model=List[RewardCatalogueItemResponse])
def list_reward_catalogue(db: Session = Depends(get_db)) -> List[RewardCatalogueItemResponse]:
    rows = (
        db.query(RewardCatalogue)
        .filter(RewardCatalogue.is_active.is_(True))
        .order_by(RewardCatalogue.points_cost.asc())
        .all()
    )
    return [RewardCatalogueItemResponse.model_validate(row) for row in rows]


@router.post("/catalogue", response_model=RewardCatalogueItemResponse, status_code=status.HTTP_201_CREATED)
def create_reward_catalogue_item(
    payload: RewardCatalogueCreateRequest,
    _admin: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
    db: Session = Depends(get_db),
) -> RewardCatalogueItemResponse:
    item = RewardCatalogue(
        title=payload.title.strip(),
        description=payload.description.strip(),
        points_cost=payload.points_cost,
        partner_name=payload.partner_name.strip(),
        is_active=payload.is_active,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return RewardCatalogueItemResponse.model_validate(item)


@router.post("/redeem", response_model=RewardRedemptionResponse, status_code=status.HTTP_201_CREATED)
def redeem_eco_reward(
    payload: RedeemRewardRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RewardRedemptionResponse:
    reward = db.query(RewardCatalogue).filter(RewardCatalogue.id == payload.reward_id).first()
    if reward is None or not reward.is_active:
        raise NotFoundError("Active reward item not found.", code="REWARD_NOT_FOUND")

    passenger = _ensure_passenger_profile(db, current_user)
    if passenger.eco_points_balance < reward.points_cost:
        raise ConflictError(
            f"Insufficient Eco-Points (balance {passenger.eco_points_balance}, cost {reward.points_cost}).",
            code="INSUFFICIENT_ECO_POINTS",
        )

    passenger.eco_points_balance -= reward.points_cost
    now_utc = datetime.now(timezone.utc)
    voucher = f"RV-RWD-{secrets.token_hex(4).upper()}"

    redemption = RewardRedemption(
        user_id=current_user.id,
        reward_id=reward.id,
        points_spent=reward.points_cost,
        voucher_code=voucher,
        status="ISSUED",
        redeemed_at=now_utc,
    )
    db.add(redemption)
    db.add(
        EcoPoint(
            user_id=current_user.id,
            points_delta=-reward.points_cost,
            activity_type="REWARD_REDEMPTION",
            is_verified_journey=False,
            notes=f"Redeemed {reward.title} ({voucher})",
        )
    )
    db.commit()
    db.refresh(redemption)
    db.refresh(passenger)

    resp = RewardRedemptionResponse.model_validate(redemption)
    resp.new_balance = passenger.eco_points_balance
    return resp


@router.get("/redemptions", response_model=List[RewardRedemptionResponse])
def list_my_redemptions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[RewardRedemptionResponse]:
    rows = (
        db.query(RewardRedemption)
        .filter(RewardRedemption.user_id == current_user.id)
        .order_by(RewardRedemption.redeemed_at.desc())
        .all()
    )
    return [RewardRedemptionResponse.model_validate(row) for row in rows]
