"""Pydantic v2 schemas for arrival predictions, traffic intelligence, and demand analytics."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ArrivalPredictionResponse(BaseModel):
    route_id: str
    route_code: str
    stop_id: str
    stop_name: str
    vehicle_id: Optional[str] = None
    predicted_eta_minutes: float
    baseline_eta_minutes: float
    traffic_level: str
    traffic_data_source: str
    model_version: str
    is_experimental: bool
    trained_on_sample_data: bool
    validation_metrics: Optional[Dict[str, Any]] = None
    predicted_at: datetime


class TrafficSegmentResponse(BaseModel):
    route_id: str
    route_code: str
    route_name: str
    congestion_level: str
    average_speed_kmh: float
    predicted_delay_minutes: float
    congestion_index: float
    data_source: str  # observed vs model_estimated
    observed_at: datetime


class DemandForecastResponse(BaseModel):
    peak_hours_utc: List[Dict[str, Any]]
    high_demand_stops: List[Dict[str, Any]]
    low_demand_routes: List[Dict[str, Any]]
    underutilized_routes: List[str]
    overcrowding_risks: List[Dict[str, Any]]
    recommendations: List[str]
    is_sample_data: bool
    data_source: str
