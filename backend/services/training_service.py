"""Training orchestration service tracking run state and delegating to ml.train."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from database.repositories import TrainingRunRepository
from ml.train import train_and_evaluate_models
from models.model_registry import get_model_metadata

_LAST_TRAINING_STATE: dict[str, Any] = {
    "status": "idle",
    "last_run": None,
    "message": "Ready to train when verified dataset is available.",
}


def get_training_status() -> dict[str, Any]:
    meta = get_model_metadata()
    return {
        "training_status": meta.get("training_status", "not_run"),
        "selected_model": meta.get("selected_model"),
        "model_version": meta.get("model_version"),
        "training_date_utc": meta.get("training_date_utc"),
        "reason": meta.get("reason"),
        "missing_requirements": meta.get("missing_requirements", []),
        "last_orchestration": _LAST_TRAINING_STATE,
    }


def trigger_training() -> tuple[dict[str, Any], int]:
    _LAST_TRAINING_STATE.update({
        "status": "running",
        "last_run": datetime.now(timezone.utc).isoformat(),
        "message": "Training models on verified dataset...",
    })
    meta = train_and_evaluate_models()
    ok = meta.get("training_status") == "trained"
    _LAST_TRAINING_STATE.update({
        "status": meta.get("training_status", "failed"),
        "last_run": datetime.now(timezone.utc).isoformat(),
        "message": (
            f"Trained {meta.get('selected_model')} ({meta.get('model_version')})."
            if ok
            else meta.get("reason", "Training blocked.")
        ),
    })
    return meta, (200 if ok else 409)


def get_training_history(limit: int = 50) -> list[dict[str, Any]]:
    return TrainingRunRepository.list_recent(limit=limit)
