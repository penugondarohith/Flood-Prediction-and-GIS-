"""Compatibility wrapper delegating model registry, validation, and inference calls."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from config import MODELS_DIR  # re-exported for backwards compatibility & tests
from ml.predict import predict_single
from models import model_registry
from models.model_registry import (
    find_trained_model_path,
    get_expected_features,
    initialize_registry,
    load_model_and_pipeline,
    read_json_safe,
)
from models.schemas import CORE_FEATURES, LAND_COVER_CODES, validate_prediction_payload

REQUIRED_FEATURES = CORE_FEATURES


def get_model_metadata() -> dict[str, Any]:
    """Read metadata honoring any patched MODELS_DIR on this compatibility module."""
    if MODELS_DIR != model_registry.MODELS_DIR:
        status_path = MODELS_DIR / "model_training_status.json"
        if status_path.is_file():
            status = read_json_safe(status_path)
            if status and status.get("training_status") != "trained":
                return status
        meta_path = MODELS_DIR / "model_metadata.json"
        if meta_path.is_file():
            meta = read_json_safe(meta_path)
            if meta.get("training_status") == "trained":
                return meta
        return {"training_status": "blocked", "reason": "No trained model in configured directory."}
    return model_registry.get_model_metadata()


def _get_cached_model_and_pipeline(
    model_path: Path | None = None,
    pipeline_path: Path | None = None,
) -> tuple[Any, Any]:
    return load_model_and_pipeline(model_path, pipeline_path)


def initialize_model_service() -> dict[str, Any]:
    return initialize_registry()


def validate_prediction_input(payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    return validate_prediction_payload(payload, required_features=REQUIRED_FEATURES)


def get_feature_columns(metadata: dict[str, Any]) -> list[str]:
    return get_expected_features(metadata)


def run_prediction(cleaned: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None, int]:
    meta = get_model_metadata()
    if meta.get("training_status") != "trained":
        code = 500 if meta.get("training_status") == "failed" else 503
        return None, meta.get("reason") or "No validated trained flood model is available.", code
    return predict_single(cleaned)
