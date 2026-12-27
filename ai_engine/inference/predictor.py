"""Inference wrapper loading trained LSTM arrival artifacts with safe baseline fallback."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import torch

from ai_engine.models.lstm.model import BusArrivalLSTM

DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


class ArrivalPredictorService:
    """Loads saved LSTM arrival artifacts and serves single-step/windowed inference."""

    def __init__(self, artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR) -> None:
        self.artifacts_dir = artifacts_dir
        self._model: Optional[BusArrivalLSTM] = None
        self._mean: Optional[np.ndarray] = None
        self._scale: Optional[np.ndarray] = None
        self._seq_len: int = 6
        self._metrics_report: Optional[Dict[str, Any]] = None

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True

        model_path = self.artifacts_dir / "lstm_arrival.pt"
        scaler_path = self.artifacts_dir / "lstm_scaler.json"
        metrics_path = self.artifacts_dir / "arrival_model_metrics.json"

        if not (model_path.is_file() and scaler_path.is_file()):
            return False

        checkpoint = torch.load(model_path, map_location="cpu", weights_only=True)
        model = BusArrivalLSTM(
            input_size=int(checkpoint["input_size"]),
            hidden_size=int(checkpoint["hidden_size"]),
            num_layers=int(checkpoint["num_layers"]),
        )
        model.load_state_dict(checkpoint["state_dict"])
        model.eval()

        scaler_data = json.loads(scaler_path.read_text(encoding="utf-8"))
        self._mean = np.array(scaler_data["mean"], dtype=np.float32)
        self._scale = np.maximum(np.array(scaler_data["scale"], dtype=np.float32), 1e-6)
        self._seq_len = int(checkpoint.get("seq_len", 6))
        self._model = model

        if metrics_path.is_file():
            self._metrics_report = json.loads(metrics_path.read_text(encoding="utf-8"))
        return True

    def predict_arrival(
        self,
        distance_km: float,
        speed_kmh: float,
        congestion_index: float,
        stop_sequence: int = 1,
        rain_flag: int = 0,
        recent_speeds_kmh: Optional[List[float]] = None,
        at_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        ts = at_time or datetime.now(timezone.utc)
        effective_speed = max(float(speed_kmh), 5.0)
        baseline_eta = round((max(float(distance_km), 0.1) / effective_speed) * 60.0, 2)

        if not self._ensure_loaded() or self._model is None or self._mean is None or self._scale is None:
            return {
                "predicted_eta_minutes": baseline_eta,
                "baseline_eta_minutes": baseline_eta,
                "model_version": "speed-distance-baseline-fallback",
                "is_experimental": True,
                "trained_on_sample_data": True,
                "validation_metrics": None,
            }

        speeds = recent_speeds_kmh if recent_speeds_kmh else [effective_speed]
        padded_speeds = ([speeds[0]] * max(0, self._seq_len - len(speeds)) + speeds)[-self._seq_len :]

        hour = ts.hour + ts.minute / 60.0
        dow = ts.weekday()
        hour_sin = math.sin(2.0 * math.pi * hour / 24.0)
        hour_cos = math.cos(2.0 * math.pi * hour / 24.0)
        dow_sin = math.sin(2.0 * math.pi * dow / 7.0)
        dow_cos = math.cos(2.0 * math.pi * dow / 7.0)

        seq_rows = []
        for idx, s in enumerate(padded_speeds):
            rolling = float(np.mean(padded_speeds[: idx + 1]))
            hist_seg = (max(float(distance_km), 0.1) / max(s, 5.0)) * 60.0 * (1.0 + 0.18 * congestion_index)
            seq_rows.append(
                [
                    float(distance_km),
                    float(s),
                    rolling,
                    float(congestion_index),
                    float(rain_flag),
                    float(hist_seg),
                    float(stop_sequence),
                    hour_sin,
                    hour_cos,
                    dow_sin,
                    dow_cos,
                    float(distance_km) * float(congestion_index),
                ]
            )

        arr = np.array(seq_rows, dtype=np.float32)
        scaled = (arr - self._mean) / self._scale
        tensor_x = torch.from_numpy(scaled).unsqueeze(0)

        with torch.no_grad():
            pred_min = float(self._model(tensor_x).item())

        val_metrics = (self._metrics_report or {}).get("validation_metrics")
        return {
            "predicted_eta_minutes": round(max(0.5, pred_min), 2),
            "baseline_eta_minutes": baseline_eta,
            "model_version": (self._metrics_report or {}).get("model_version", "lstm-arrival-v1"),
            "is_experimental": True,
            "trained_on_sample_data": bool((self._metrics_report or {}).get("trained_on_sample_data", True)),
            "validation_metrics": val_metrics,
        }
