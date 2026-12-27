"""Pydantic v2 schemas for RouteVana Green: EV prioritization and carbon estimation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class EmissionEstimateRequest(BaseModel):
    route_id: Optional[str] = None
    distance_km: Optional[float] = Field(default=None, gt=0.0, le=2000.0)
    selected_mode: Literal["electric_bus", "hybrid_bus", "cng_bus", "diesel_bus", "petrol_car"] = "electric_bus"
    bus_occupancy: float = Field(default=22.0, ge=1.0, le=120.0)
    car_occupancy: float = Field(default=1.2, ge=1.0, le=8.0)
    grid_intensity_kg_per_kwh: float = Field(default=0.42, ge=0.0, le=2.0)


class EmissionComparisonItem(BaseModel):
    mode: str
    label: str
    vehicle_category: str
    fuel_or_energy: str
    assumed_occupancy: float
    vehicle_emission_factor_kg_per_km: float
    passenger_emission_factor_kg_per_km: float
    estimated_trip_emissions_kg: float
    reference: str


class EmissionEstimateResponse(BaseModel):
    distance_km: float
    selected_mode: str
    estimated_trip_emissions_kg: float
    baseline_car_emissions_kg: float
    estimated_emissions_avoided_kg: float
    is_estimate: bool
    assumptions: Dict[str, Any]
    disclosure: str
    comparisons: List[EmissionComparisonItem]


class EVEnergyLogCreateRequest(BaseModel):
    vehicle_id: str
    route_id: Optional[str] = None
    energy_consumed_kwh: float = Field(gt=0.0, le=2000.0)
    distance_km: float = Field(gt=0.0, le=2000.0)
    soc_start_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    soc_end_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    recorded_at: Optional[datetime] = None


class EVEnergyLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    vehicle_id: str
    route_id: Optional[str] = None
    energy_consumed_kwh: float
    distance_km: float
    soc_start_percent: Optional[float] = None
    soc_end_percent: Optional[float] = None
    recorded_at: datetime


class EVStatusItem(BaseModel):
    vehicle_id: str
    bus_code: Optional[str] = None
    registration_plate: str
    status: str
    battery_capacity_kwh: Optional[float] = None
    battery_soc_percent: Optional[float] = None
    current_route_id: Optional[str] = None
    available_for_dispatch: bool


class EVRouteAssignRequest(BaseModel):
    route_id: str
    min_soc_percent: float = Field(default=25.0, ge=5.0, le=95.0)


class EVRouteAssignResponse(BaseModel):
    route_id: str
    route_code: str
    vehicle_id: str
    bus_code: str
    battery_soc_percent: Optional[float] = None
    reason: str


class EVAnalyticsResponse(BaseModel):
    total_fleet_vehicles: int
    total_ev_vehicles: int
    ev_fleet_share_percent: float
    active_ev_available: int
    charging_ev_count: int
    total_energy_kwh: float
    total_ev_distance_km: float
    avg_kwh_per_km: Optional[float] = None
