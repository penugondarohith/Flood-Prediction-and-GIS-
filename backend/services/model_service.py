"""Model loading, input validation, and prediction service for Phase 4."""

import json
import math
from pathlib import Path
import threading
from typing import Any

import joblib
import pandas as pd

from config import MODELS_DIR, PROCESSED_DATA_DIR

REQUIRED_FEATURES = ["rainfall", "elevation", "slope", "river_distance", "land_cover"]
LAND_COVER_CODES = {10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100}

_MODEL_LOCK = threading.Lock()
_CACHED_MODEL: Any = None
_CACHED_MODEL_SIGNATURE: tuple[Path, int] | None = None
_CACHED_PIPELINE: Any = None
_CACHED_PIPELINE_SIGNATURE: tuple[Path, int] | None = None
_MODEL_LOAD_ERROR: str | None = None


def read_json_safe(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return content if isinstance(content, dict) else {}


def _failure(reason: str) -> dict[str, Any]:
    return {
        "training_status": "failed",
        "reason": reason,
        "missing_requirements": [],
    }


def _artifact_path(filename: Any) -> Path | None:
    if not isinstance(filename, str) or Path(filename).name != filename:
        return None
    path = MODELS_DIR / filename
    return path if path.is_file() else None


def get_model_metadata() -> dict[str, Any]:
    if _MODEL_LOAD_ERROR:
        return _failure(_MODEL_LOAD_ERROR)
    status_path = MODELS_DIR / "model_training_status.json"
    status = read_json_safe(status_path)
    if status and status.get("training_status") != "trained":
        return status

    metadata_path = MODELS_DIR / "model_metadata.json"
    if not metadata_path.exists():
        if status:
            return _failure("Training status says a model was trained, but model metadata is missing.")
        dataset_metadata = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
        dataset_status = dataset_metadata.get("data_preparation_status")
        if dataset_status == "dataset_unavailable":
            return {
                "training_status": "dataset_unavailable",
                "reason": "No supported training dataset is available. Run Phase 2 preprocessing.",
                "missing_requirements": dataset_metadata.get("warnings", []),
            }
        return {
            "training_status": "not_run" if dataset_status == "ready_for_modeling" else "blocked",
            "reason": (
                "Preprocessing completed; Phase 3 model training has not been run."
                if dataset_status == "ready_for_modeling"
                else "Phase 3 has not produced a trained model from validated data."
            ),
            "missing_requirements": dataset_metadata.get("warnings", []),
        }

    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        return _failure(f"Could not read model metadata: {error}")
    if not isinstance(metadata, dict) or metadata.get("training_status") != "trained":
        return _failure("Model metadata does not confirm successful training.")
    if status_path.exists() and status.get("training_status") != "trained":
        return status or _failure("Training status manifest is invalid.")

    if metadata.get("input_features") != REQUIRED_FEATURES:
        return _failure("Model input features do not match the current prediction schema.")
    model_path = _artifact_path(metadata.get("best_model_file"))
    pipeline_path = _artifact_path(metadata.get("preprocessing_pipeline_file"))
    if model_path is None:
        return _failure("The model artifact recorded in metadata is missing or invalid.")
    if pipeline_path is None:
        return _failure("The model preprocessing pipeline recorded in metadata is missing or invalid.")
    if not isinstance(metadata.get("metrics"), dict) or not metadata["metrics"]:
        return _failure("Model evaluation metrics are missing.")
    return metadata


def find_trained_model_path() -> Path | None:
    metadata = get_model_metadata()
    if metadata.get("training_status") != "trained":
        return None
    return _artifact_path(metadata.get("best_model_file"))


def _get_cached_model_and_pipeline(model_path: Path, pipeline_path: Path) -> tuple[Any, Any]:
    global _CACHED_MODEL, _CACHED_MODEL_SIGNATURE, _CACHED_PIPELINE, _CACHED_PIPELINE_SIGNATURE, _MODEL_LOAD_ERROR
    model_signature = (model_path, model_path.stat().st_mtime_ns)
    pipeline_signature = (pipeline_path, pipeline_path.stat().st_mtime_ns)
    with _MODEL_LOCK:
        if _CACHED_MODEL is None or _CACHED_MODEL_SIGNATURE != model_signature:
            _CACHED_MODEL = joblib.load(model_path)
            _CACHED_MODEL_SIGNATURE = model_signature
        if _CACHED_PIPELINE is None or _CACHED_PIPELINE_SIGNATURE != pipeline_signature:
            _CACHED_PIPELINE = joblib.load(pipeline_path)
            _CACHED_PIPELINE_SIGNATURE = pipeline_signature
        _MODEL_LOAD_ERROR = None
        return _CACHED_MODEL, _CACHED_PIPELINE


def initialize_model_service() -> dict[str, Any]:
    """Load verified artifacts during Flask startup when training is available."""
    global _MODEL_LOAD_ERROR
    metadata = get_model_metadata()
    if metadata.get("training_status") != "trained":
        return metadata
    model_path = _artifact_path(metadata.get("best_model_file"))
    pipeline_path = _artifact_path(metadata.get("preprocessing_pipeline_file"))
    if model_path is None or pipeline_path is None:
        _MODEL_LOAD_ERROR = "The trained model or its preprocessing pipeline is unavailable at startup."
        return _failure(_MODEL_LOAD_ERROR)
    try:
        _get_cached_model_and_pipeline(model_path, pipeline_path)
    except Exception as error:
        _MODEL_LOAD_ERROR = f"Failed to load trained model artifacts at startup: {error}"
        return _failure(_MODEL_LOAD_ERROR)
    return metadata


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
            value = float(payload[field])
        except (TypeError, ValueError):
            return None, f"Field '{field}' must be a valid number."
        if not math.isfinite(value) or value < min_val or value > max_val:
            return None, f"Field '{field}' must be a finite number between {min_val} and {max_val}."
        cleaned[field] = value

    for coordinate, (minimum, maximum) in (
        ("latitude", (-90.0, 90.0)),
        ("longitude", (-180.0, 180.0)),
    ):
        raw_value = payload.get(coordinate)
        if raw_value is not None and raw_value != "":
            try:
                value = float(raw_value)
            except (TypeError, ValueError):
                return None, f"Field '{coordinate}' must be a valid number."
            if not math.isfinite(value) or value < minimum or value > maximum:
                return None, f"Field '{coordinate}' must be a finite number between {minimum} and {maximum}."
            cleaned[coordinate] = value
        else:
            cleaned[coordinate] = None

    raw_land_cover = payload.get("land_cover")
    if raw_land_cover is None or raw_land_cover == "":
        return None, "Missing required field: 'land_cover'. Use an ESA WorldCover 2021 class code."
    try:
        land_cover = float(raw_land_cover)
    except (TypeError, ValueError):
        return None, "Field 'land_cover' must be an ESA WorldCover 2021 class code."
    if not math.isfinite(land_cover) or not land_cover.is_integer() or int(land_cover) not in LAND_COVER_CODES:
        return None, "Field 'land_cover' must be one of the ESA WorldCover 2021 class codes."
    cleaned["land_cover"] = int(land_cover)
    return cleaned, None


def get_feature_columns(metadata: dict[str, Any]) -> list[str]:
    features = metadata.get("input_features") or metadata.get("feature_columns")
    if isinstance(features, list) and features:
        return [str(feature) for feature in features]
    return REQUIRED_FEATURES.copy()


def run_prediction(cleaned: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None, int]:
    metadata = get_model_metadata()
    training_status = metadata.get("training_status", "not_run")
    if training_status != "trained":
        code = 500 if training_status == "failed" else 503
        return None, metadata.get("reason") or "No validated trained flood model is available.", code

    model_path = _artifact_path(metadata.get("best_model_file"))
    pipeline_path = _artifact_path(metadata.get("preprocessing_pipeline_file"))
    if model_path is None or pipeline_path is None:
        return None, "The validated model artifact or its preprocessing pipeline is unavailable.", 500
    try:
        model, pipeline = _get_cached_model_and_pipeline(model_path, pipeline_path)
    except Exception as error:
        return None, f"Failed to load trained model or preprocessing pipeline: {error}", 500

    feature_columns = get_feature_columns(metadata)
    row = {column: cleaned[column] for column in feature_columns}
    frame = pd.DataFrame([row], columns=feature_columns)
    try:
        transformed = pipeline.transform(frame)
        predicted_class = int(model.predict(transformed)[0])
    except Exception as error:
        return None, f"Model prediction failed: {error}", 500
    if predicted_class not in (0, 1):
        return None, "The trained model returned a non-binary flood classification.", 500

    flood_probability = None
    if hasattr(model, "predict_proba"):
        try:
            classes = list(model.classes_)
            flood_index = classes.index(1)
            flood_probability = float(model.predict_proba(transformed)[0][flood_index])
        except (AttributeError, ValueError, IndexError, TypeError) as error:
            return None, f"Could not obtain the model's flood probability: {error}", 500

    thresholds = metadata.get("calibrated_risk_thresholds")
    risk_category = None
    if isinstance(thresholds, dict) and flood_probability is not None:
        if flood_probability >= thresholds.get("high", 0.7):
            risk_category = "High"
        elif flood_probability >= thresholds.get("moderate", 0.4):
            risk_category = "Moderate"
        else:
            risk_category = "Low"

    return {
        "predicted_class": predicted_class,
        "predicted_label": "Flood" if predicted_class == 1 else "No Flood",
        "flood_probability": round(flood_probability, 4) if flood_probability is not None else None,
        "risk_category": risk_category,
        "model_used": metadata.get("selected_model", model_path.stem),
        "inputs": cleaned,
    }, None, 200
