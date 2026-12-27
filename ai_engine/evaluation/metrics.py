"""Evaluation metrics and baseline estimators for arrival prediction."""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    y_t = np.asarray(y_true, dtype=np.float64)
    y_p = np.asarray(y_pred, dtype=np.float64)
    err = y_p - y_t
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    denom = np.maximum(np.abs(y_t), 1e-6)
    mape = float(np.mean(np.abs(err) / denom) * 100.0)
    return {
        "mae_minutes": round(mae, 4),
        "rmse_minutes": round(rmse, 4),
        "mape_percent": round(mape, 2),
    }


def speed_distance_baseline_predict(raw_df: pd.DataFrame) -> np.ndarray:
    """Simple physical baseline: (distance_to_stop_km / speed_kmh) * 60."""
    dist = raw_df["distance_to_stop_km"].to_numpy(dtype=np.float64)
    speed = np.maximum(raw_df["speed_kmh"].to_numpy(dtype=np.float64), 5.0)
    return (dist / speed) * 60.0
