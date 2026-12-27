"""Training & chronological evaluation pipeline for RouteVana LSTM arrival prediction."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

AI_ENGINE_ROOT = Path(__file__).resolve().parents[3]
if str(AI_ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ENGINE_ROOT))

from ai_engine.data.sample_transit_generator import generate_sample_transit_dataset
from ai_engine.evaluation.metrics import compute_regression_metrics, speed_distance_baseline_predict
from ai_engine.feature_engineering.features import (
    FEATURE_COLUMNS,
    build_chronological_sequences,
    engineer_time_series_features,
    scaler_to_dict,
)
from ai_engine.models.lstm.model import BusArrivalLSTM
from ai_engine.preprocessing.cleaner import clean_telemetry_dataframe

DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parents[2] / "artifacts"


def train_and_evaluate(
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    days: int = 21,
    epochs: int = 25,
    seq_len: int = 6,
    seed: int = 42,
    dataset_csv: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run full EDA -> cleaning -> feature engineering -> LSTM training -> chronological evaluation."""
    torch.manual_seed(seed)
    np.random.seed(seed)

    if dataset_csv is not None and dataset_csv.is_file():
        import pandas as pd

        raw_df = pd.read_csv(dataset_csv)
        is_sample = False
    else:
        raw_df = generate_sample_transit_dataset(days=days, seed=seed, inject_dirty_records=True)
        is_sample = True

    clean_df, eda_summary = clean_telemetry_dataframe(raw_df)
    featured_df = engineer_time_series_features(clean_df)
    split = build_chronological_sequences(featured_df, seq_len=seq_len, train_ratio=0.8)

    model = BusArrivalLSTM(input_size=len(FEATURE_COLUMNS), hidden_size=48, num_layers=2, dropout=0.1)
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-3)
    criterion = nn.SmoothL1Loss()

    train_loader = DataLoader(
        TensorDataset(torch.from_numpy(split.X_train), torch.from_numpy(split.y_train)),
        batch_size=64,
        shuffle=False,
    )

    model.train()
    final_loss = 0.0
    for _epoch in range(epochs):
        epoch_losses = []
        for batch_x, batch_y in train_loader:
            optimizer.zero_grad()
            preds = model(batch_x)
            loss = criterion(preds, batch_y)
            loss.backward()
            optimizer.step()
            epoch_losses.append(float(loss.item()))
        final_loss = float(np.mean(epoch_losses))

    model.eval()
    with torch.no_grad():
        val_preds = model(torch.from_numpy(split.X_val)).numpy()

    lstm_metrics = compute_regression_metrics(split.y_val, val_preds)
    baseline_preds = speed_distance_baseline_predict(split.raw_val_df)
    baseline_metrics = compute_regression_metrics(split.y_val, baseline_preds)

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    model_path = artifacts_dir / "lstm_arrival.pt"
    scaler_path = artifacts_dir / "lstm_scaler.json"
    metrics_path = artifacts_dir / "arrival_model_metrics.json"

    torch.save(
        {
            "state_dict": model.state_dict(),
            "input_size": len(FEATURE_COLUMNS),
            "hidden_size": 48,
            "num_layers": 2,
            "seq_len": seq_len,
        },
        model_path,
    )
    scaler_path.write_text(json.dumps(scaler_to_dict(split.scaler), indent=2), encoding="utf-8")

    report: Dict[str, Any] = {
        "model_version": "lstm-arrival-v1",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "is_experimental": True,
        "trained_on_sample_data": is_sample,
        "seq_len": seq_len,
        "epochs": epochs,
        "train_sequences": int(len(split.X_train)),
        "val_sequences": int(len(split.X_val)),
        "final_train_loss": round(final_loss, 4),
        "eda": eda_summary,
        "validation_metrics": {
            "lstm": lstm_metrics,
            "baseline_speed_distance": baseline_metrics,
            "mae_improvement_minutes": round(
                baseline_metrics["mae_minutes"] - lstm_metrics["mae_minutes"], 4
            ),
        },
    }
    metrics_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Train RouteVana LSTM Arrival Prediction Model")
    parser.add_argument("--days", type=int, default=21)
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    args = parser.parse_args()

    report = train_and_evaluate(artifacts_dir=args.artifacts_dir, days=args.days, epochs=args.epochs)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
