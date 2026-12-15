"""Reusable inference helpers for a trained Phase 3 model."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

import joblib
import pandas as pd


def load_best_model(models_dir: Path) -> tuple[Any, list[str]]:
    metadata = json.loads((models_dir / "model_metadata.json").read_text(encoding="utf-8"))
    model = joblib.load(models_dir / "best_model.pkl")
    return model, list(metadata["input_features"])


def predict_features(model: Any, features: pd.DataFrame, feature_order: list[str]) -> pd.DataFrame:
    missing = [name for name in feature_order if name not in features.columns]
    if missing:
        raise ValueError(f"Missing required features: {missing}")
    ordered = features[feature_order].apply(pd.to_numeric, errors="coerce")
    if ordered.isna().any().any():
        raise ValueError("Prediction features contain missing or non-numeric values.")
    predicted = model.predict(ordered)
    probability = model.predict_proba(ordered)[:, 1]
    return pd.DataFrame({
        "predicted_class": predicted.astype(int),
        "predicted_label": ["Flood" if value == 1 else "No Flood" for value in predicted],
        "flood_probability": probability,
    }, index=features.index)
