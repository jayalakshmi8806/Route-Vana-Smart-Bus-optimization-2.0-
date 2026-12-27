"""Passenger demand forecasting and operator optimization recommendations."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd


def forecast_passenger_demand(df: pd.DataFrame) -> Dict[str, Any]:
    """Identify peak hours, high-demand stops, low-demand routes, and overcrowding risks."""
    if df.empty:
        return {
            "peak_hours_utc": [],
            "high_demand_stops": [],
            "low_demand_routes": [],
            "underutilized_routes": [],
            "overcrowding_risks": [],
            "recommendations": ["Collect boarding telemetry to generate demand forecasts."],
            "is_sample_data": False,
        }

    work = df.copy()
    work["timestamp"] = pd.to_datetime(work["timestamp"], utc=True)
    work["hour"] = work["timestamp"].dt.hour
    work["load_ratio"] = work["boardings"] / work["capacity"].clip(lower=1)

    hourly = work.groupby("hour")["boardings"].mean().sort_values(ascending=False)
    peak_hours = [
        {"hour_utc": int(h), "avg_boardings": round(float(val), 2)}
        for h, val in hourly.head(3).items()
    ]

    stop_demand = (
        work.groupby(["route_code", "stop_sequence"])["boardings"]
        .mean()
        .reset_index()
        .sort_values("boardings", ascending=False)
    )
    high_demand_stops = [
        {
            "route_code": str(row["route_code"]),
            "stop_sequence": int(row["stop_sequence"]),
            "avg_boardings": round(float(row["boardings"]), 2),
        }
        for _, row in stop_demand.head(3).iterrows()
    ]

    route_stats = (
        work.groupby("route_code")
        .agg(avg_boardings=("boardings", "mean"), avg_load_ratio=("load_ratio", "mean"), max_load_ratio=("load_ratio", "max"))
        .reset_index()
    )

    low_demand_routes = [
        {
            "route_code": str(row["route_code"]),
            "avg_boardings": round(float(row["avg_boardings"]), 2),
            "avg_load_ratio": round(float(row["avg_load_ratio"]), 3),
        }
        for _, row in route_stats.sort_values("avg_boardings", ascending=True).head(1).iterrows()
    ]

    underutilized = [
        str(row["route_code"])
        for _, row in route_stats[route_stats["avg_load_ratio"] < 0.35].iterrows()
    ]

    overcrowded = [
        {
            "route_code": str(row["route_code"]),
            "max_load_ratio": round(float(row["max_load_ratio"]), 3),
        }
        for _, row in route_stats[route_stats["max_load_ratio"] >= 0.85].iterrows()
    ]

    recommendations: List[str] = []
    if peak_hours:
        top_h = peak_hours[0]["hour_utc"]
        recommendations.append(
            f"Increase dispatch frequency around {top_h:02d}:00 UTC where average boardings peak."
        )
    if overcrowded:
        codes = ", ".join(item["route_code"] for item in overcrowded)
        recommendations.append(f"Deploy higher-capacity or supplemental EV buses on {codes} to prevent overcrowding.")
    if underutilized:
        codes = ", ".join(underutilized)
        recommendations.append(f"Consider widening off-peak headways or deploying smaller EV shuttles on {codes}.")

    return {
        "peak_hours_utc": peak_hours,
        "high_demand_stops": high_demand_stops,
        "low_demand_routes": low_demand_routes,
        "underutilized_routes": underutilized,
        "overcrowding_risks": overcrowded,
        "recommendations": recommendations,
        "is_sample_data": bool(work["is_sample_data"].all()) if "is_sample_data" in work.columns else False,
    }
