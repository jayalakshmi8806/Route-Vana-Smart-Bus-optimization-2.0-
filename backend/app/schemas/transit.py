"""Pydantic v2 schemas for buses, routes, bus stops, route_stops, and schedules."""

from __future__ import annotations

import re
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

TIME_HHMMSS_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d$")


class BusStopCreateRequest(BaseModel):
    stop_code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    shelter_available: bool = True
    wheelchair_accessible: bool = True


class BusStopResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    stop_code: str
    name: str
    latitude: float
    longitude: float
    shelter_available: bool
    wheelchair_accessible: bool
    created_at: datetime


class NearbyBusStopResponse(BusStopResponse):
    distance_m: float


class RouteStopInput(BaseModel):
    stop_id: str
    stop_sequence: int = Field(ge=1)
    distance_from_start_km: float = Field(default=0.0, ge=0.0)
    scheduled_offset_min: int = Field(default=0, ge=0)


class RouteStopDetail(BaseModel):
    stop_id: str
    stop_code: str
    stop_name: str
    latitude: float
    longitude: float
    stop_sequence: int
    distance_from_start_km: float
    scheduled_offset_min: int
    wheelchair_accessible: bool


class ScheduleCreateRequest(BaseModel):
    route_id: str
    bus_id: Optional[str] = None
    day_type: Literal["WEEKDAY", "WEEKEND", "HOLIDAY"] = "WEEKDAY"
    departure_time: str
    headway_minutes: int = Field(default=15, ge=1, le=240)
    is_active: bool = True

    @field_validator("departure_time")
    @classmethod
    def validate_departure_time(cls, value: str) -> str:
        if not TIME_HHMMSS_RE.match(value):
            raise ValueError("departure_time must be in HH:MM:SS 24-hour format")
        return value


class ScheduleUpdateRequest(BaseModel):
    bus_id: Optional[str] = None
    day_type: Optional[Literal["WEEKDAY", "WEEKEND", "HOLIDAY"]] = None
    departure_time: Optional[str] = None
    headway_minutes: Optional[int] = Field(default=None, ge=1, le=240)
    is_active: Optional[bool] = None

    @field_validator("departure_time")
    @classmethod
    def validate_departure_time(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not TIME_HHMMSS_RE.match(value):
            raise ValueError("departure_time must be in HH:MM:SS 24-hour format")
        return value


class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    route_id: str
    bus_id: Optional[str] = None
    day_type: str
    departure_time: str
    headway_minutes: int
    is_active: bool


class RouteCreateRequest(BaseModel):
    route_code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    origin_name: str = Field(min_length=2, max_length=120)
    destination_name: str = Field(min_length=2, max_length=120)
    distance_km: float = Field(ge=0.0)
    estimated_duration_min: int = Field(ge=1)
    base_fare: float = Field(ge=0.0)
    ev_preferred: bool = True
    is_active: bool = True
    polyline_encoded: Optional[str] = None
    stops: List[RouteStopInput] = Field(default_factory=list)


class RouteUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    distance_km: Optional[float] = Field(default=None, ge=0.0)
    estimated_duration_min: Optional[int] = Field(default=None, ge=1)
    base_fare: Optional[float] = Field(default=None, ge=0.0)
    ev_preferred: Optional[bool] = None
    is_active: Optional[bool] = None
    polyline_encoded: Optional[str] = None


class RouteSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    route_code: str
    name: str
    origin_name: str
    destination_name: str
    distance_km: float
    estimated_duration_min: int
    base_fare: float
    ev_preferred: bool
    is_active: bool
    stop_names: List[str] = Field(default_factory=list)
    departure_times: List[str] = Field(default_factory=list)


class RouteDetailResponse(RouteSummaryResponse):
    polyline_encoded: Optional[str] = None
    stops: List[RouteStopDetail] = Field(default_factory=list)
    schedules: List[ScheduleResponse] = Field(default_factory=list)


class BusCreateRequest(BaseModel):
    operator_id: Optional[str] = None
    registration_plate: str = Field(min_length=2, max_length=32)
    bus_code: str = Field(min_length=2, max_length=32)
    vehicle_type: str = Field(default="city_bus", max_length=32)
    fuel_type: Literal["diesel", "cng", "electric", "hybrid"] = "diesel"
    is_ev: Optional[bool] = None
    battery_capacity_kwh: Optional[float] = Field(default=None, gt=0)
    battery_soc_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    capacity: int = Field(default=45, ge=1, le=300)
    current_route_id: Optional[str] = None
    current_driver_id: Optional[str] = None
    wheelchair_accessible: bool = True
    air_conditioned: bool = True


class BusUpdateRequest(BaseModel):
    current_route_id: Optional[str] = None
    current_driver_id: Optional[str] = None
    status: Optional[Literal["ACTIVE", "MAINTENANCE", "CHARGING", "INACTIVE"]] = None
    battery_soc_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    wheelchair_accessible: Optional[bool] = None
    air_conditioned: Optional[bool] = None


class BusResponse(BaseModel):
    bus_id: str
    vehicle_id: str
    operator_id: str
    bus_code: str
    registration_plate: str
    vehicle_type: str
    fuel_type: str
    is_ev: bool
    battery_capacity_kwh: Optional[float] = None
    battery_soc_percent: Optional[float] = None
    capacity: int
    status: str
    current_route_id: Optional[str] = None
    current_driver_id: Optional[str] = None
    wheelchair_accessible: bool
    air_conditioned: bool
