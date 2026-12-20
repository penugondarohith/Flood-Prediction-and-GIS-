"""Model training, status, history, metrics, and evaluation routes."""

from __future__ import annotations

from flask import Blueprint, jsonify

from config import REPORTS_DIR
from models.model_registry import get_model_metadata, read_json_safe
from services.training_service import get_training_history, get_training_status, trigger_training

bp = Blueprint("training_routes", __name__)


@bp.post("/api/train")
def train_model():
    result, code = trigger_training()
    return jsonify(result), code


@bp.get("/api/training/status")
def training_status():
    return jsonify(get_training_status())


@bp.get("/api/training/history")
def training_history():
    history = get_training_history(limit=50)
    return jsonify({"count": len(history), "history": history})


@bp.get("/api/model/evaluation")
def model_evaluation():
    comparison = read_json_safe(REPORTS_DIR / "model_comparison.json")
    meta = get_model_metadata()
    if meta.get("training_status") != "trained" and not comparison:
        return jsonify({
            "available": False,
            "training_status": meta.get("training_status", "not_run"),
            "reason": meta.get("reason") or "No trained model evaluation available yet.",
        }), 503
    return jsonify({
        "available": True,
        "training_status": meta.get("training_status"),
        "selected_model": meta.get("selected_model"),
        "model_version": meta.get("model_version"),
        "split_strategy": meta.get("split_strategy"),
        "split_counts": meta.get("split_counts"),
        "calibrated_risk_thresholds": meta.get("calibrated_risk_thresholds"),
        "test_metrics": meta.get("metrics", {}),
        "validation_metrics": meta.get("validation_metrics", {}),
        "feature_importance": meta.get("feature_importance", {}),
        "comparison": comparison or None,
    })


@bp.get("/api/models/status")
def models_status():
    metadata = get_model_metadata()
    trained = metadata.get("training_status") == "trained"
    missing_requirements = metadata.get("missing_requirements", [])
    if not isinstance(missing_requirements, list):
        missing_requirements = []
    return jsonify({
        "models_trained": trained,
        "available_models": metadata.get("available_models", []) if trained else [],
        "best_model": metadata.get("selected_model"),
        "model_version": metadata.get("model_version"),
        "training_status": metadata.get("training_status", "not_run"),
        "reason": metadata.get("reason"),
        "missing_requirements": missing_requirements,
        "metrics_available": bool(metadata.get("metrics")) if trained else False,
    })


@bp.get("/api/models/metrics")
def model_metrics():
    metadata = get_model_metadata()
    metrics = metadata.get("metrics", {}) or {}
    return jsonify({
        "training_status": metadata.get("training_status", "not_run"),
        "logistic_regression": metrics.get("Logistic Regression"),
        "decision_tree": metrics.get("Decision Tree"),
        "random_forest": metrics.get("Random Forest"),
        "gradient_boosting": metrics.get("Gradient Boosting"),
        "xgboost": metrics.get("XGBoost"),
        "best_model": metadata.get("selected_model"),
        "validation_metrics": metadata.get("validation_metrics", {}),
    })


@bp.get("/api/models/feature-importance")
def model_feature_importance():
    metadata = get_model_metadata()
    imp = metadata.get("feature_importance", {}) or {}
    return jsonify({
        "training_status": metadata.get("training_status", "not_run"),
        "features": list(imp.keys()),
        "importance": imp,
    })
