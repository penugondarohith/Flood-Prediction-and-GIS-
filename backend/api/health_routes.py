"""System health, runtime status, and model metadata endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, jsonify

from config import PROCESSED_DATA_DIR
from database.db import get_db_info
from models.model_registry import get_model_metadata, read_json_safe

bp = Blueprint("health_routes", __name__)
PROJECT_NAME = "Flood Prediction and GIS Using Machine Learning"


@bp.get("/")
def index():
    meta = get_model_metadata()
    return jsonify({
        "project": PROJECT_NAME,
        "status": "API running",
        "version": "2.0",
        "model_status": meta.get("training_status", "not_run"),
        "selected_model": meta.get("selected_model"),
    })


@bp.get("/api/health")
def health():
    return jsonify({
        "status": "healthy",
        "service": "flask-backend",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@bp.get("/api/system/status")
def system_status():
    model_meta = get_model_metadata()
    ds_meta = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
    return jsonify({
        "status": "operational",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": get_db_info(),
        "dataset": {
            "status": ds_meta.get("data_preparation_status", "not_run"),
            "record_count": ds_meta.get("number_of_records", 0),
            "flood_observations": ds_meta.get("flood_observations", 0),
            "non_flood_observations": ds_meta.get("non_flood_observations", 0),
            "states_covered": ds_meta.get("geographic_coverage", {}).get("states_count", 0),
        },
        "model": {
            "training_status": model_meta.get("training_status", "not_run"),
            "selected_model": model_meta.get("selected_model"),
            "model_version": model_meta.get("model_version"),
            "geographic_scope_validated": bool(model_meta.get("geographic_scope_validated")),
        },
        "satellite_flood_extent_available": (PROCESSED_DATA_DIR / "flood_extent.geojson").is_file(),
    })


@bp.get("/api/model-info")
def model_info():
    model_meta = get_model_metadata()
    dataset_meta = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
    dataset_source = dataset_meta.get("dataset_source")
    available_features = dataset_meta.get("feature_names", [])
    datasets = []
    if dataset_source:
        datasets.append(str(dataset_source))
    if available_features:
        datasets.append("Available environmental features: " + ", ".join(available_features))
    return jsonify({
        "model_name": model_meta.get("selected_model"),
        "model_version": model_meta.get("model_version"),
        "training_status": model_meta.get("training_status", "not_run"),
        "reason": model_meta.get("reason"),
        "metrics": model_meta.get("metrics", {}),
        "validation_metrics": model_meta.get("validation_metrics", {}),
        "feature_columns": model_meta.get("input_features") or model_meta.get("feature_columns", []),
        "calibrated_risk_thresholds": model_meta.get("calibrated_risk_thresholds"),
        "split_strategy": model_meta.get("split_strategy"),
        "split_counts": model_meta.get("split_counts"),
        "geographic_scope": model_meta.get("geographic_scope"),
        "geographic_scope_india_states": model_meta.get("geographic_scope_india_states", []),
        "last_updated": model_meta.get("training_date_utc") or model_meta.get("last_updated"),
        "limitations": model_meta.get("limitations", [
            "Model predictions depend on the availability and quality of environmental datasets.",
            "Predicted probability is not an official government warning.",
        ]),
        "datasets": datasets,
        "training_records": model_meta.get("training_record_count", 0),
        "missing_requirements": model_meta.get("missing_requirements", []),
    })
