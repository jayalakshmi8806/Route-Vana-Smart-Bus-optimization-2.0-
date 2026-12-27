"""Pydantic v2 schemas for real-time GPS vehicle tracking."""

from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

OccupancyLevel = Literal["EMPTY", "LOW", "MODERATE", "HIGH", "FULL", "UNKNOWN"]


class LocationUpdateRequest(BaseModel):
    vehicle_id: str
    route_id: Optional[str] = None
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    speed_kmh: float = Field(default=0.0, ge=0.0, le=250.0)
    heading_deg: Optional[float] = Field(default=None, ge=0.0, le=360.0)
    occupancy_level: OccupancyLevel = "UNKNOWN"
    occupancy_count: Optional[int] = Field(default=None, ge=0)
    is_simulated: bool = False
    recorded_at: Optional[datetime] = None


class VehicleTrackingResponse(BaseModel):
    vehicle_id: str
    bus_code: Optional[str] = None
    route_id: Optional[str] = None
    route_code: Optional[str] = None
    is_ev: bool = False
    latitude: float
    longitude: float
    speed_kmh: float
    heading_deg: Optional[float] = None
    next_stop_id: Optional[str] = None
    next_stop_name: Optional[str] = None
    route_progress_pct: float = 0.0
    estimated_eta_minutes: Optional[float] = None
    occupancy_level: OccupancyLevel = "UNKNOWN"
    capacity: int = 45
    is_simulated: bool
    data_source: str
    last_updated_at: datetime


class RouteLiveTrackingResponse(BaseModel):
    route_id: str
    route_code: str
    route_name: str
    active_vehicles: List[VehicleTrackingResponse]
    contains_simulated_data: bool
