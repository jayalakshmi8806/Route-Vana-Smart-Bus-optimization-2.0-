"""Pydantic v2 schemas for RouteVana Eco-Points, verified journeys, and rewards."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class EcoPointLedgerItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    trip_id: Optional[str] = None
    points_delta: int
    activity_type: str
    is_verified_journey: bool
    notes: Optional[str] = None
    created_at: datetime


class EcoBalanceResponse(BaseModel):
    balance: int
    verified_trips_count: int
    total_estimated_co2_saved_kg: float
    ledger: List[EcoPointLedgerItem]


class ClaimJourneyPointsRequest(BaseModel):
    ticket_id: str
    campaign_code: Optional[str] = Field(default=None, max_length=32)


class ClaimJourneyPointsResponse(BaseModel):
    trip_id: str
    points_awarded: int
    new_balance: int
    estimated_co2_saved_kg: float
    breakdown: List[str]


class RewardCatalogueCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=500)
    points_cost: int = Field(ge=1, le=100000)
    partner_name: str = Field(min_length=2, max_length=120)
    is_active: bool = True


class RewardCatalogueItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    points_cost: int
    partner_name: str
    is_active: bool


class RedeemRewardRequest(BaseModel):
    reward_id: str


class RewardRedemptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reward_id: str
    points_spent: int
    voucher_code: str
    status: str
    redeemed_at: datetime
    new_balance: Optional[int] = None
