"""Time-series feature engineering, scaling, and sequential window construction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS: List[str] = [
    "distance_to_stop_km",
    "speed_kmh",
    "rolling_speed_kmh",
    "traffic_congestion_index",
    "weather_rain_flag",
    "historical_segment_time_min",
    "stop_sequence",
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "distance_x_congestion",
]


def engineer_time_series_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add cyclical time features, rolling speed per route, and interaction terms."""
    out = df.copy()
    out = out.sort_values(["route_code", "timestamp", "stop_sequence"]).reset_index(drop=True)

    hours = out["timestamp"].dt.hour + out["timestamp"].dt.minute / 60.0
    dow = out["timestamp"].dt.dayofweek

    out["hour_sin"] = np.sin(2.0 * np.pi * hours / 24.0)
    out["hour_cos"] = np.cos(2.0 * np.pi * hours / 24.0)
    out["dow_sin"] = np.sin(2.0 * np.pi * dow / 7.0)
    out["dow_cos"] = np.cos(2.0 * np.pi * dow / 7.0)
    out["rolling_speed_kmh"] = (
        out.groupby("route_code")["speed_kmh"]
        .transform(lambda s: s.rolling(window=4, min_periods=1).mean())
    )
    out["distance_x_congestion"] = out["distance_to_stop_km"] * out["traffic_congestion_index"]
    return out


@dataclass
class SequenceSplit:
    X_train: np.ndarray
    y_train: np.ndarray
    raw_train_df: pd.DataFrame
    X_val: np.ndarray
    y_val: np.ndarray
    raw_val_df: pd.DataFrame
    scaler: StandardScaler


def build_chronological_sequences(
    featured_df: pd.DataFrame,
    seq_len: int = 6,
    train_ratio: float = 0.8,
) -> SequenceSplit:
    """Split each route chronologically BEFORE fitting scaler and building LSTM windows."""
    train_frames: List[pd.DataFrame] = []
    val_frames: List[pd.DataFrame] = []

    for _route_code, grp in featured_df.groupby("route_code", sort=False):
        grp_sorted = grp.sort_values("timestamp").reset_index(drop=True)
        split_idx = int(len(grp_sorted) * train_ratio)
        split_idx = max(seq_len + 2, min(split_idx, len(grp_sorted) - seq_len - 1))
        train_frames.append(grp_sorted.iloc[:split_idx].copy())
        val_frames.append(grp_sorted.iloc[split_idx:].copy())

    train_df = pd.concat(train_frames, ignore_index=True)
    val_df = pd.concat(val_frames, ignore_index=True)

    scaler = StandardScaler()
    scaler.fit(train_df[FEATURE_COLUMNS].to_numpy(dtype=np.float32))

    def _make_windows(frames: List[pd.DataFrame]) -> Tuple[np.ndarray, np.ndarray, pd.DataFrame]:
        xs: List[np.ndarray] = []
        ys: List[float] = []
        target_rows: List[pd.DataFrame] = []
        for frame in frames:
            scaled_x = scaler.transform(frame[FEATURE_COLUMNS].to_numpy(dtype=np.float32))
            targets = frame["actual_arrival_minutes"].to_numpy(dtype=np.float32)
            for end_idx in range(seq_len - 1, len(frame)):
                start_idx = end_idx - seq_len + 1
                xs.append(scaled_x[start_idx : end_idx + 1])
                ys.append(float(targets[end_idx]))
                target_rows.append(frame.iloc[[end_idx]])
        return (
            np.stack(xs).astype(np.float32),
            np.array(ys, dtype=np.float32),
            pd.concat(target_rows, ignore_index=True),
        )

    X_train, y_train, raw_train = _make_windows(train_frames)
    X_val, y_val, raw_val = _make_windows(val_frames)

    return SequenceSplit(
        X_train=X_train,
        y_train=y_train,
        raw_train_df=raw_train,
        X_val=X_val,
        y_val=y_val,
        raw_val_df=raw_val,
        scaler=scaler,
    )


def scaler_to_dict(scaler: StandardScaler) -> Dict[str, List[float]]:
    return {
        "mean": [float(v) for v in scaler.mean_],
        "scale": [float(v) for v in scaler.scale_],
        "features": list(FEATURE_COLUMNS),
    }
