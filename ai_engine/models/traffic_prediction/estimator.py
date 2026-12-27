"""Traffic congestion estimation distinguishing observed telemetry from model estimates."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class TrafficEstimate:
    congestion_level: str  # LOW, MODERATE, HEAVY
    average_speed_kmh: float
    predicted_delay_minutes: float
    congestion_index: float
    data_source: str  # observed vs model_estimated


def estimate_traffic_state(
    observed_speed_kmh: Optional[float],
    hour_utc: int,
    is_weekend: bool = False,
    route_distance_km: float = 10.0,
) -> TrafficEstimate:
    """Estimate road segment traffic state from observed speed or time-of-day model."""
    if observed_speed_kmh is not None and observed_speed_kmh > 0:
        speed = float(observed_speed_kmh)
        source = "observed"
    else:
        # Time-based estimate when no recent live probe speed exists
        morning_peak = math.exp(-0.5 * ((hour_utc - 8.5) / 1.4) ** 2)
        evening_peak = math.exp(-0.5 * ((hour_utc - 17.5) / 1.5) ** 2)
        weekend_scale = 0.65 if is_weekend else 1.0
        peak_intensity = max(morning_peak, evening_peak) * weekend_scale
        speed = round(40.0 * (1.0 - 0.52 * peak_intensity), 2)
        source = "model_estimated"

    free_flow_kmh = 42.0
    congestion_index = round(max(0.0, min(1.0, 1.0 - (speed / free_flow_kmh))), 3)

    if speed >= 28.0:
        level = "LOW"
    elif speed >= 18.0:
        level = "MODERATE"
    else:
        level = "HEAVY"

    free_flow_min = (route_distance_km / free_flow_kmh) * 60.0
    actual_min = (route_distance_km / max(speed, 6.0)) * 60.0
    delay_min = round(max(0.0, actual_min - free_flow_min), 1)

    return TrafficEstimate(
        congestion_level=level,
        average_speed_kmh=round(speed, 2),
        predicted_delay_minutes=delay_min,
        congestion_index=congestion_index,
        data_source=source,
    )
