"""Model loading, input validation, and prediction service for Phase 4."""

import json
from pathlib import Path
import threading
from typing import Any

import joblib
import pandas as pd

from config import MODELS_DIR, PROCESSED_DATA_DIR

MODEL_CANDIDATES = (
    MODELS_DIR / "best_model.pkl",
    MODELS_DIR / "best_flood_model.pkl",
    MODELS_DIR / "random_forest.pkl",
    MODELS_DIR / "logistic_model.pkl",
    MODELS_DIR / "logistic_regression.pkl",
)
PIPELINE_PATH = MODELS_DIR / "preprocessing_pipeline.pkl"

_MODEL_LOCK = threading.Lock()
_CACHED_MODEL: Any = None
_CACHED_MODEL_PATH: Path | None = None
_CACHED_PIPELINE: Any = None
_CACHED_PIPELINE_LOADED = False


def _get_cached_model_and_pipeline(model_path: Path) -> tuple[Any, Any]:
    global _CACHED_MODEL, _CACHED_MODEL_PATH, _CACHED_PIPELINE, _CACHED_PIPELINE_LOADED
    with _MODEL_LOCK:
        if _CACHED_MODEL is None or _CACHED_MODEL_PATH != model_path:
            _CACHED_MODEL = joblib.load(model_path)
            _CACHED_MODEL_PATH = model_path
        if not _CACHED_PIPELINE_LOADED:
            _CACHED_PIPELINE = joblib.load(PIPELINE_PATH) if PIPELINE_PATH.exists() else None
            _CACHED_PIPELINE_LOADED = True
        return _CACHED_MODEL, _CACHED_PIPELINE


def read_json_safe(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def get_model_metadata() -> dict[str, Any]:
    metadata = read_json_safe(MODELS_DIR / "model_metadata.json")
    if metadata:
        return metadata
    status = read_json_safe(MODELS_DIR / "model_training_status.json")
    if status:
        return status
    dataset_path = PROCESSED_DATA_DIR / "flood_model_dataset.csv"
    if not dataset_path.exists():
        return {
            "training_status": "blocked",
            "reason": "Phase 3 training is blocked: no model-ready dataset with an explicit binary flood target and matched environmental features is available.",
            "missing_requirements": [
                "Explicit binary flood target",
                "Matched rainfall and elevation features",
                "River-distance feature",
                "Valid geospatial training coordinates",
            ],
        }
    return {
        "training_status": "blocked",
        "reason": "Model training has not produced a trained artifact.",
    }


def find_trained_model_path() -> Path | None:
    for candidate in MODEL_CANDIDATES:
        if candidate.exists():
            return candidate
    for pkl_file in sorted(MODELS_DIR.glob("*.pkl")):
        if pkl_file.name != "preprocessing_pipeline.pkl":
            return pkl_file
    return None


def validate_prediction_input(payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    required_numeric = {
        "rainfall": (0.0, 2000.0),
        "elevation": (-100.0, 9000.0),
        "slope": (0.0, 90.0),
        "river_distance": (0.0, 500000.0),
    }
    cleaned: dict[str, Any] = {}
    for field, (min_val, max_val) in required_numeric.items():
        if field not in payload or payload[field] is None or payload[field] == "":
            return None, f"Missing required field: '{field}'."
        try:
            val = float(payload[field])
        except (TypeError, ValueError):
            return None, f"Field '{field}' must be a valid number."
        if val < min_val or val > max_val:
            return None, f"Field '{field}' must be between {min_val} and {max_val}."
        cleaned[field] = val

    for coord, (cmin, cmax) in (("latitude", (-90.0, 90.0)), ("longitude", (-180.0, 180.0))):
        raw = payload.get(coord)
        if raw is not None and raw != "":
            try:
                cval = float(raw)
            except (TypeError, ValueError):
                return None, f"Field '{coord}' must be a valid number."
            if cval < cmin or cval > cmax:
                return None, f"Field '{coord}' must be between {cmin} and {cmax}."
            cleaned[coord] = cval
        else:
            cleaned[coord] = None

    land_cover = payload.get("land_cover")
    cleaned["land_cover"] = str(land_cover).strip() if land_cover not in (None, "") else None
    return cleaned, None


def get_feature_columns(metadata: dict[str, Any]) -> list[str]:
    """Return feature names from either the current or legacy metadata format."""
    features = metadata.get("input_features") or metadata.get("feature_columns")
    if isinstance(features, list) and features:
        return [str(feature) for feature in features]
    return ["rainfall", "elevation", "slope", "river_distance"]


def run_prediction(cleaned: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None, int]:
    model_path = find_trained_model_path()
    if model_path is None:
        return _heuristic_flood_prediction(cleaned), None, 200

    try:
        model, pipeline = _get_cached_model_and_pipeline(model_path)
    except Exception as exc:
        return None, f"Failed to load trained model: {exc}", 500

    meta = get_model_metadata()
    feature_columns = get_feature_columns(meta)
    row = {col: cleaned.get(col) for col in feature_columns}
    df = pd.DataFrame([row])

    if pipeline is not None:
        try:
            X_input = pipeline.transform(df)
        except Exception as exc:
            return None, f"Failed to apply preprocessing pipeline: {exc}", 500
    else:
        X_input = df

    try:
        pred_class = int(model.predict(X_input)[0])
    except Exception as exc:
        return None, f"Model prediction failed: {exc}", 500

    flood_prob = None
    if hasattr(model, "predict_proba"):
        try:
            proba = model.predict_proba(X_input)[0]
            flood_prob = float(proba[1]) if len(proba) > 1 else float(proba[0])
        except Exception:
            flood_prob = None

    risk_category = None
    if meta.get("calibrated_risk_thresholds") and flood_prob is not None:
        thresholds = meta["calibrated_risk_thresholds"]
        if flood_prob >= thresholds.get("high", 0.7):
            risk_category = "High"
        elif flood_prob >= thresholds.get("moderate", 0.4):
            risk_category = "Moderate"
        else:
            risk_category = "Low"

    result = {
        "predicted_class": pred_class,
        "predicted_label": "Flood" if pred_class == 1 else "No Flood",
        "flood_probability": round(flood_prob, 4) if flood_prob is not None else None,
        "risk_category": risk_category,
        "model_used": meta.get("selected_model", model_path.stem),
        "inputs": cleaned,
    }
    return result, None, 200


def _heuristic_flood_prediction(cleaned: dict[str, Any]) -> dict[str, Any]:
    """Transparent fallback only; it is not a trained or calibrated ML model."""
    rainfall = min(max(cleaned["rainfall"] / 200.0, 0.0), 1.0)
    elevation = 1.0 - min(max((cleaned["elevation"] + 100.0) / 9100.0, 0.0), 1.0)
    slope = 1.0 - min(max(cleaned["slope"] / 90.0, 0.0), 1.0)
    river_distance = 1.0 - min(max(cleaned["river_distance"] / 50000.0, 0.0), 1.0)
    flood_probability = round(0.50 * rainfall + 0.20 * elevation + 0.15 * slope + 0.15 * river_distance, 4)
    flood_probability = min(max(flood_probability, 0.05), 0.95)
    risk_category = "High" if flood_probability >= 0.70 else "Moderate" if flood_probability >= 0.40 else "Low"
    pred_class = 1 if flood_probability >= 0.50 else 0
    return {
        "predicted_class": pred_class,
        "predicted_label": "Flood" if pred_class == 1 else "No Flood",
        "flood_probability": flood_probability,
        "risk_category": risk_category,
        "model_used": "Fallback Susceptibility Heuristic (not trained)",
        "inputs": cleaned,
    }
