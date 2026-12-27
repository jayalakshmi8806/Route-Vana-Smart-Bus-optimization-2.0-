"""Pydantic v2 schemas for RouteVana Fleet (operator) and RouteVana City (admin) APIs."""

from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.predictions import TrafficSegmentResponse
from app.schemas.tracking import VehicleTrackingResponse


class DriverSummaryResponse(BaseModel):
    driver_id: str
    user_id: str
    full_name: str
    email: Optional[str] = None
    driver_license_no: str
    duty_status: str
    operator_id: Optional[str] = None


class MaintenanceCreateRequest(BaseModel):
    vehicle_id: str
    service_type: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=3, max_length=1000)
    serviced_at: Optional[datetime] = None
    next_due_at: Optional[datetime] = None
    status: Literal["OPEN", "IN_PROGRESS", "COMPLETED"] = "COMPLETED"
    set_vehicle_maintenance: bool = False


class MaintenanceUpdateRequest(BaseModel):
    status: Optional[Literal["OPEN", "IN_PROGRESS", "COMPLETED"]] = None
    next_due_at: Optional[datetime] = None
    description: Optional[str] = Field(default=None, min_length=3, max_length=1000)


class MaintenanceRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    vehicle_id: str
    bus_code: Optional[str] = None
    registration_plate: Optional[str] = None
    service_type: str
    description: str
    serviced_at: datetime
    next_due_at: Optional[datetime] = None
    status: str


class PassengerLoadCreateRequest(BaseModel):
    vehicle_id: str
    route_id: str
    stop_id: Optional[str] = None
    boardings: int = Field(default=0, ge=0, le=500)
    alightings: int = Field(default=0, ge=0, le=500)
    occupancy_count: int = Field(ge=0, le=500)
    data_source: Literal["observed", "estimated", "apc_sensor"] = "observed"
    recorded_at: Optional[datetime] = None


class PassengerLoadResponse(BaseModel):
    id: str
    vehicle_id: str
    bus_code: Optional[str] = None
    route_id: str
    route_code: Optional[str] = None
    stop_id: Optional[str] = None
    boardings: int
    alightings: int
    occupancy_count: int
    capacity: int
    occupancy_ratio: float
    data_source: str
    recorded_at: datetime


class RoutePerformanceItem(BaseModel):
    route_id: str
    route_code: str
    route_name: str
    ev_preferred: bool
    active_buses: int
    scheduled_departures: int
    tickets_issued: int
    avg_occupancy_pct: Optional[float] = None
    latest_congestion_level: str
    traffic_data_source: str


class FleetOverviewResponse(BaseModel):
    operator_id: Optional[str] = None
    total_vehicles: int
    active_vehicles: int
    maintenance_vehicles: int
    charging_vehicles: int
    ev_vehicles: int
    open_maintenance_count: int
    live_vehicles: List[VehicleTrackingResponse]
    contains_simulated_data: bool
    route_performance: List[RoutePerformanceItem]


class OperatorSummaryResponse(BaseModel):
    operator_id: str
    user_id: str
    agency_name: str
    license_number: str
    region_code: str
    is_active: bool
    vehicle_count: int
    ev_count: int
    active_vehicle_count: int


class OperatorStatusUpdateRequest(BaseModel):
    is_active: Optional[bool] = None
    region_code: Optional[str] = Field(default=None, min_length=2, max_length=32)


class ServiceAlertCreateRequest(BaseModel):
    category: Literal["SERVICE_ALERT", "DELAY_WARNING", "EV_NOTICE", "SYSTEM"] = "SERVICE_ALERT"
    title: str = Field(min_length=3, max_length=160)
    body: str = Field(min_length=3, max_length=2000)
    user_id: Optional[str] = None


class ServiceAlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: Optional[str] = None
    category: str
    title: str
    body: str
    is_read: bool
    created_at: datetime


class CityAnalyticsResponse(BaseModel):
    total_operators: int
    active_operators: int
    total_routes: int
    total_stops: int
    total_vehicles: int
    active_vehicles: int
    ev_vehicles: int
    ev_fleet_share_percent: float
    device_gps_count: int
    simulated_gps_count: int
    tickets_issued: int
    confirmed_payments_total: float
    total_ev_energy_kwh: float
    estimated_network_co2_avoided_kg: float
    emission_estimate_note: str
    live_vehicles: List[VehicleTrackingResponse]
    traffic_segments: List[TrafficSegmentResponse]
    route_performance: List[RoutePerformanceItem]
    recent_alerts: List[ServiceAlertResponse]
