"""Inference helper validating feature schema, model provenance, and uncertainty."""

from __future__ import annotations

from typing import Any

import pandas as pd

from models.model_registry import get_expected_features, get_model_metadata, load_model_and_pipeline
from models.schemas import classify_probability_risk


def predict_single(cleaned: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None, int]:
    metadata = get_model_metadata()
    status = metadata.get("training_status", "not_run")
    if status != "trained":
        return None, metadata.get("reason") or "No validated trained model is available.", (500 if status == "failed" else 503)

    try:
        model, pipeline = load_model_and_pipeline()
    except Exception as exc:
        return None, f"Failed to load trained model artifacts: {exc}", 500

    features = get_expected_features(metadata)
    missing = [f for f in features if f not in cleaned or cleaned[f] is None]
    if missing:
        return None, f"Missing required model input features: {', '.join(missing)}", 400

    frame = pd.DataFrame([{f: cleaned[f] for f in features}], columns=features)
    try:
        X = pipeline.transform(frame)
        pred_class = int(model.predict(X)[0])
    except Exception as exc:
        return None, f"Model inference failed: {exc}", 500

    if pred_class not in (0, 1):
        return None, "Model returned a non-binary classification.", 500

    prob = None
    if hasattr(model, "predict_proba"):
        classes = list(model.classes_)
        idx1 = classes.index(1)
        prob = float(model.predict_proba(X)[0][idx1])

    thresholds = metadata.get("calibrated_risk_thresholds")
    risk_category = classify_probability_risk(prob, thresholds)

    return {
        "predicted_class": pred_class,
        "predicted_label": "Flood" if pred_class == 1 else "No Flood",
        "flood_probability": round(prob, 4) if prob is not None else None,
        "risk_category": risk_category,
        "risk_thresholds_used": thresholds,
        "model_used": metadata.get("selected_model"),
        "model_version": metadata.get("model_version"),
        "prediction_horizon": "current_or_supplied_environmental_snapshot",
        "inputs": cleaned,
        "uncertainty_note": (
            "Probability reflects model fit to Sentinel-1 SAR historical flood observations across India; "
            "it is not an official government warning."
        ),
    }, None, 200
