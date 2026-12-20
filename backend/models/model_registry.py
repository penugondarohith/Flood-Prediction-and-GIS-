"""Thread-safe model registry for loading, caching, versioning, and validating ML artifacts."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import joblib

from config import LEGACY_MODELS_DIR, MODELS_DIR, PROCESSED_DATA_DIR
from models.schemas import CORE_FEATURES

_LOCK = threading.Lock()
_CACHED_MODEL: Any = None
_CACHED_MODEL_SIG: tuple[Path, int] | None = None
_CACHED_PIPELINE: Any = None
_CACHED_PIPELINE_SIG: tuple[Path, int] | None = None
_LOAD_ERROR: str | None = None


def read_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _search_dirs() -> list[Path]:
    dirs = [MODELS_DIR]
    if LEGACY_MODELS_DIR != MODELS_DIR:
        dirs.append(LEGACY_MODELS_DIR)
    return dirs


def _resolve_artifact(filename: Any, base_dir: Path | None = None) -> Path | None:
    if not isinstance(filename, str) or not filename or Path(filename).name != filename:
        return None
    candidates = [base_dir] if base_dir else _search_dirs()
    for d in candidates:
        p = d / filename
        if p.is_file():
            return p
    return None


def _failure(reason: str) -> dict[str, Any]:
    return {
        "training_status": "failed",
        "reason": reason,
        "missing_requirements": [],
    }


def get_model_metadata() -> dict[str, Any]:
    """Return validated model metadata from artifacts/models (with legacy fallback)."""
    if _LOAD_ERROR:
        return _failure(_LOAD_ERROR)

    status_path = next((d / "model_training_status.json" for d in _search_dirs() if (d / "model_training_status.json").is_file()), None)
    status = read_json_safe(status_path) if status_path else {}
    if status and status.get("training_status") != "trained":
        return status

    metadata_path = next((d / "model_metadata.json" for d in _search_dirs() if (d / "model_metadata.json").is_file()), None)
    if metadata_path is None:
        if status:
            return _failure("Training status indicates trained, but model_metadata.json is missing.")
        ds_meta = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
        ds_status = ds_meta.get("data_preparation_status")
        if ds_status == "dataset_unavailable":
            return {
                "training_status": "dataset_unavailable",
                "reason": "No supported training dataset is available. Run data acquisition and preprocessing.",
                "missing_requirements": ds_meta.get("warnings", []),
            }
        return {
            "training_status": "not_run" if ds_status == "ready_for_modeling" else "blocked",
            "reason": (
                "Preprocessing completed; model training has not been run."
                if ds_status == "ready_for_modeling"
                else "No trained model exists yet from validated data."
            ),
            "missing_requirements": ds_meta.get("warnings", []),
        }

    metadata = read_json_safe(metadata_path)
    if not metadata or metadata.get("training_status") != "trained":
        return _failure("Model metadata does not confirm successful training.")

    input_features = metadata.get("input_features")
    if not isinstance(input_features, list) or not input_features:
        return _failure("Model input features are missing from metadata.")

    model_path = _resolve_artifact(metadata.get("best_model_file"), metadata_path.parent)
    pipeline_path = _resolve_artifact(metadata.get("preprocessing_pipeline_file"), metadata_path.parent)
    if model_path is None:
        return _failure("The model artifact recorded in metadata is missing.")
    if pipeline_path is None:
        return _failure("The preprocessing pipeline recorded in metadata is missing.")
    if not isinstance(metadata.get("metrics"), dict) or not metadata["metrics"]:
        return _failure("Model evaluation metrics are missing.")

    metadata["_artifact_dir"] = str(metadata_path.parent)
    return metadata


def find_trained_model_path() -> Path | None:
    metadata = get_model_metadata()
    if metadata.get("training_status") != "trained":
        return None
    artifact_dir = Path(metadata["_artifact_dir"]) if metadata.get("_artifact_dir") else None
    return _resolve_artifact(metadata.get("best_model_file"), artifact_dir)


def load_model_and_pipeline(
    model_path: Path | None = None,
    pipeline_path: Path | None = None,
) -> tuple[Any, Any]:
    """Load and cache Joblib model and preprocessing pipeline with mtime invalidation."""
    global _CACHED_MODEL, _CACHED_MODEL_SIG, _CACHED_PIPELINE, _CACHED_PIPELINE_SIG, _LOAD_ERROR

    if model_path is None or pipeline_path is None:
        metadata = get_model_metadata()
        if metadata.get("training_status") != "trained":
            raise RuntimeError(metadata.get("reason") or "No trained model is available.")
        base = Path(metadata["_artifact_dir"]) if metadata.get("_artifact_dir") else None
        model_path = model_path or _resolve_artifact(metadata.get("best_model_file"), base)
        pipeline_path = pipeline_path or _resolve_artifact(metadata.get("preprocessing_pipeline_file"), base)
        if model_path is None or pipeline_path is None:
            raise FileNotFoundError("Model or preprocessing pipeline artifact is missing.")

    m_sig = (model_path, model_path.stat().st_mtime_ns)
    p_sig = (pipeline_path, pipeline_path.stat().st_mtime_ns)

    with _LOCK:
        if _CACHED_MODEL is None or _CACHED_MODEL_SIG != m_sig:
            _CACHED_MODEL = joblib.load(model_path)
            _CACHED_MODEL_SIG = m_sig
        if _CACHED_PIPELINE is None or _CACHED_PIPELINE_SIG != p_sig:
            _CACHED_PIPELINE = joblib.load(pipeline_path)
            _CACHED_PIPELINE_SIG = p_sig
        _LOAD_ERROR = None
        return _CACHED_MODEL, _CACHED_PIPELINE


def clear_cache() -> None:
    global _CACHED_MODEL, _CACHED_MODEL_SIG, _CACHED_PIPELINE, _CACHED_PIPELINE_SIG, _LOAD_ERROR
    with _LOCK:
        _CACHED_MODEL = None
        _CACHED_MODEL_SIG = None
        _CACHED_PIPELINE = None
        _CACHED_PIPELINE_SIG = None
        _LOAD_ERROR = None


def initialize_registry() -> dict[str, Any]:
    global _LOAD_ERROR
    clear_cache()
    metadata = get_model_metadata()
    if metadata.get("training_status") != "trained":
        return metadata
    try:
        load_model_and_pipeline()
    except Exception as exc:
        _LOAD_ERROR = f"Failed to load trained model artifacts at startup: {exc}"
        return _failure(_LOAD_ERROR)
    return metadata


def save_training_status(payload: dict[str, Any]) -> None:
    """Persist training status to both canonical artifacts/models and legacy backend/models."""
    _write_json(MODELS_DIR / "model_training_status.json", payload)
    if LEGACY_MODELS_DIR != MODELS_DIR:
        _write_json(LEGACY_MODELS_DIR / "model_training_status.json", payload)


def save_model_metadata(payload: dict[str, Any]) -> None:
    _write_json(MODELS_DIR / "model_metadata.json", payload)
    if LEGACY_MODELS_DIR != MODELS_DIR:
        _write_json(LEGACY_MODELS_DIR / "model_metadata.json", payload)


def get_expected_features(metadata: dict[str, Any] | None = None) -> list[str]:
    meta = metadata or get_model_metadata()
    features = meta.get("input_features") or meta.get("feature_columns")
    if isinstance(features, list) and features:
        return [str(f) for f in features]
    return CORE_FEATURES.copy()
