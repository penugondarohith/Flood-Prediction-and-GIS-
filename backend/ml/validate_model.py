"""Model artifact integrity and schema validation checks."""

from __future__ import annotations

from typing import Any

from models.model_registry import get_model_metadata, load_model_and_pipeline


def validate_active_model() -> dict[str, Any]:
    meta = get_model_metadata()
    if meta.get("training_status") != "trained":
        return {"valid": False, "status": meta.get("training_status"), "reason": meta.get("reason")}
    try:
        model, pipeline = load_model_and_pipeline()
    except Exception as exc:
        return {"valid": False, "status": "load_error", "reason": str(exc)}
    return {
        "valid": True,
        "status": "trained",
        "model_version": meta.get("model_version"),
        "selected_model": meta.get("selected_model"),
        "input_features": meta.get("input_features"),
        "has_predict_proba": hasattr(model, "predict_proba"),
        "has_transformer": hasattr(pipeline, "transform"),
        "geographic_scope_validated": bool(meta.get("geographic_scope_validated")),
    }
