"""Clearly-labelled sample/synthetic historical transit telemetry generator.

Used ONLY when real historical bus GPS / arrival / boarding logs are unavailable.
All downstream predictions trained on this data are marked `is_experimental=True`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd


def generate_sample_transit_dataset(
    days: int = 21,
    seed: int = 42,
    inject_dirty_records: bool = True,
    output_csv: Optional[Path] = None,
) -> pd.DataFrame:
    """Generate chronological synthetic bus stop arrival & boarding telemetry."""
    rng = np.random.default_rng(seed)
    start = datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc)

    route_specs = [
        ("EV-12", 45, 3.2),
        ("R-04", 45, 2.4),
        ("EV-22", 50, 4.1),
    ]

    rows = []
    total_steps = days * 64  # 15-min intervals across 16 active service hours/day
    for step in range(total_steps):
        day_idx = step // 64
        slot_in_day = step % 64
        ts = start + timedelta(days=day_idx, minutes=slot_in_day * 15)
        hour = ts.hour + ts.minute / 60.0
        dow = ts.weekday()

        # Morning (8-10) and evening (17-19:30) peaks
        morning_peak = np.exp(-0.5 * ((hour - 8.75) / 1.1) ** 2)
        evening_peak = np.exp(-0.5 * ((hour - 17.75) / 1.2) ** 2)
        weekend_factor = 0.65 if dow >= 5 else 1.0
        rain_flag = int(rng.random() < 0.12)

        for route_code, capacity, base_dist in route_specs:
            stop_seq = (step % 4) + 1
            dist_km = round(float(base_dist * (0.4 + 0.25 * stop_seq)), 2)

            congestion = float(
                np.clip(
                    (0.18 + 0.58 * max(morning_peak, evening_peak) * weekend_factor + 0.12 * rain_flag + rng.normal(0, 0.05)),
                    0.05,
                    0.98,
                )
            )
            speed_kmh = float(np.clip(42.0 * (1.0 - 0.55 * congestion) + rng.normal(0, 2.2), 10.0, 52.0))
            hist_seg_min = round((dist_km / max(speed_kmh, 8.0)) * 60.0 * (1.0 + 0.18 * congestion), 2)

            boardings = int(
                np.clip(
                    rng.poisson(lam=max(2.0, (8.0 + 26.0 * max(morning_peak, evening_peak)) * weekend_factor)),
                    0,
                    capacity,
                )
            )
            dwell_min = 0.08 * boardings + (0.6 if congestion > 0.65 else 0.15)
            actual_arrival_min = round(
                float(max(1.0, (dist_km / speed_kmh) * 60.0 + dwell_min + 2.4 * (congestion**1.6) + rng.normal(0, 0.35))),
                2,
            )

            rows.append(
                {
                    "timestamp": ts.isoformat(),
                    "route_code": route_code,
                    "stop_sequence": stop_seq,
                    "distance_to_stop_km": dist_km,
                    "speed_kmh": round(speed_kmh, 2),
                    "traffic_congestion_index": round(congestion, 3),
                    "weather_rain_flag": rain_flag,
                    "historical_segment_time_min": hist_seg_min,
                    "boardings": boardings,
                    "capacity": capacity,
                    "actual_arrival_minutes": actual_arrival_min,
                    "is_sample_data": True,
                }
            )

    df = pd.DataFrame(rows)

    if inject_dirty_records and len(df) > 25:
        # Inject realistic data quality defects for preprocessing verification
        df.loc[3, "speed_kmh"] = np.nan
        df.loc[7, "historical_segment_time_min"] = np.nan
        df.loc[11, "speed_kmh"] = -15.0  # impossible negative speed
        df.loc[15, "speed_kmh"] = 240.0  # sensor spike outlier
        df = pd.concat([df, df.iloc[[20]]], ignore_index=True)  # duplicate row

    if output_csv is not None:
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_csv, index=False)

    return df
