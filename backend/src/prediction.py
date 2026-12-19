"""Reusable inference helpers for a trained Phase 3 model."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

import joblib
import pandas as pd

FEATURE_ORDER = ["rainfall", "elevation", "slope", "river_distance", "land_cover"]
LAND_COVER_CODES = {10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100}


def load_best_model(models_dir: Path) -> tuple[Any, Any, list[str], dict[str, Any]]:
    metadata = json.loads((models_dir / "model_metadata.json").read_text(encoding="utf-8"))
    status_path = models_dir / "model_training_status.json"
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    if metadata.get("training_status") != "trained" or status.get("training_status") != "trained":
        raise RuntimeError("A validated trained model is not available.")
    if metadata.get("input_features") != FEATURE_ORDER:
        raise ValueError("Trained model metadata does not match the current prediction feature schema.")
    if not isinstance(metadata.get("metrics"), dict) or not metadata["metrics"]:
        raise ValueError("Trained model evaluation metrics are unavailable.")
    model_filename = metadata.get("best_model_file")
    pipeline_filename = metadata.get("preprocessing_pipeline_file")
    if not isinstance(model_filename, str) or Path(model_filename).name != model_filename:
        raise ValueError("Trained model metadata contains an invalid model artifact name.")
    if not isinstance(pipeline_filename, str) or Path(pipeline_filename).name != pipeline_filename:
        raise ValueError("Trained model metadata contains an invalid preprocessing artifact name.")
    model_path = models_dir / model_filename
    pipeline_path = models_dir / pipeline_filename
    if not model_path.is_file() or not pipeline_path.is_file():
        raise FileNotFoundError("The trained model or its preprocessing pipeline artifact is missing.")
    model = joblib.load(model_path)
    preprocessing_pipeline = joblib.load(pipeline_path)
    return model, preprocessing_pipeline, list(metadata["input_features"]), metadata


def predict_features(
    model: Any,
    preprocessing_pipeline: Any,
    features: pd.DataFrame,
    feature_order: list[str],
) -> pd.DataFrame:
    missing = [name for name in feature_order if name not in features.columns]
    if missing:
        raise ValueError(f"Missing required features: {missing}")
    ordered = features[feature_order].apply(pd.to_numeric, errors="coerce")
    if ordered.isna().any().any():
        raise ValueError("Prediction features contain missing or non-numeric values.")
    land_cover = ordered["land_cover"]
    if not land_cover.mod(1).eq(0).all() or not land_cover.astype(int).isin(LAND_COVER_CODES).all():
        raise ValueError("Prediction features contain invalid ESA WorldCover 2021 class codes.")
    transformed = preprocessing_pipeline.transform(ordered)
    predicted = model.predict(transformed)
    classes = list(model.classes_)
    if 1 not in classes:
        raise ValueError("Trained model does not expose a flood class (1).")
    probability = model.predict_proba(transformed)[:, classes.index(1)]
    return pd.DataFrame({
        "predicted_class": predicted.astype(int),
        "predicted_label": ["Flood" if value == 1 else "No Flood" for value in predicted],
        "flood_probability": probability,
    }, index=features.index)
