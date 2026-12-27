"""Data cleaning and Exploratory Data Analysis (EDA) for transit telemetry."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import pandas as pd


def clean_telemetry_dataframe(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Clean missing/invalid transit records chronologically and emit an EDA report."""
    df = raw_df.copy()
    raw_count = len(df)

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp", "route_code", "actual_arrival_minutes"])

    # Remove duplicates by (timestamp, route_code, stop_sequence)
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["timestamp", "route_code", "stop_sequence"], keep="first")
    duplicates_removed = before_dedup - len(df)

    # Remove physically impossible speed outliers (< 2 km/h or > 120 km/h when present)
    outlier_mask = df["speed_kmh"].notna() & ((df["speed_kmh"] < 2.0) | (df["speed_kmh"] > 120.0))
    outliers_removed = int(outlier_mask.sum())
    df = df.loc[~outlier_mask].copy()

    # Repair missing numerical telemetry per route median
    missing_repaired = 0
    for col in ("speed_kmh", "historical_segment_time_min", "traffic_congestion_index"):
        missing_count = int(df[col].isna().sum())
        if missing_count > 0:
            missing_repaired += missing_count
            medians = df.groupby("route_code")[col].transform("median")
            df[col] = df[col].fillna(medians).fillna(df[col].median())

    df = df.sort_values(["route_code", "timestamp", "stop_sequence"]).reset_index(drop=True)

    hourly_cong = df.groupby(df["timestamp"].dt.hour)["traffic_congestion_index"].mean()
    peak_hours = [int(h) for h in hourly_cong.sort_values(ascending=False).head(3).index.tolist()]

    eda_summary: Dict[str, Any] = {
        "row_count_raw": raw_count,
        "row_count_clean": len(df),
        "duplicates_removed": duplicates_removed,
        "outliers_removed": outliers_removed,
        "missing_values_repaired": missing_repaired,
        "routes_present": sorted(df["route_code"].unique().tolist()),
        "date_range": {
            "start": df["timestamp"].min().isoformat() if len(df) else None,
            "end": df["timestamp"].max().isoformat() if len(df) else None,
        },
        "mean_actual_arrival_minutes": round(float(df["actual_arrival_minutes"].mean()), 3) if len(df) else 0.0,
        "mean_speed_kmh": round(float(df["speed_kmh"].mean()), 3) if len(df) else 0.0,
        "top_congestion_hours_utc": peak_hours,
        "is_sample_data": bool(df["is_sample_data"].all()) if "is_sample_data" in df.columns else False,
    }
    return df, eda_summary
