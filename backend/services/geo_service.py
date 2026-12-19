"""Geospatial data, dashboard statistics, and analytics service for Phase 4."""

import json
from pathlib import Path
from typing import Any

from config import PROCESSED_DATA_DIR
from database.db import get_prediction_history
from services.model_service import get_model_metadata, read_json_safe


def _is_current_prediction_file(path: Path) -> bool:
    metadata = get_model_metadata()
    training_date = metadata.get("training_date_utc")
    if not training_date:
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    features = data.get("features") if isinstance(data, dict) else None
    if not isinstance(features, list) or not features:
        return False
    for feature in features:
        properties = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(properties, dict):
            return False
        if (
            properties.get("data_type") != "model_predictions"
            or properties.get("model_training_date_utc") != training_date
        ):
            return False
    return True


def find_geojson_path() -> Path | None:
    model_ready = get_model_metadata().get("training_status") == "trained"
    prediction_path = PROCESSED_DATA_DIR / "flood_predictions.geojson"
    location_path = PROCESSED_DATA_DIR / "flood_locations.geojson"
    if model_ready and prediction_path.is_file() and _is_current_prediction_file(prediction_path):
        return prediction_path
    return location_path if location_path.is_file() else None


def load_flood_locations() -> dict[str, Any]:
    path = find_geojson_path()
    if path is None:
        return {
            "available": False,
            "data_type": "unavailable",
            "type": "FeatureCollection",
            "features": [],
            "message": "No observed-location or current model-prediction GeoJSON is available.",
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        features = data.get("features", [])
        if not isinstance(features, list):
            raise ValueError("GeoJSON 'features' must be a list.")
        if any(
            not isinstance(feature, dict)
            or not isinstance(feature.get("properties") or {}, dict)
            for feature in features
        ):
            raise ValueError("GeoJSON features must contain object properties.")
        data_type = "model_predictions" if path.name == "flood_predictions.geojson" else "observed_locations"
        if data_type == "observed_locations":
            sanitized = []
            for feature in features:
                clean_feature = dict(feature)
                properties = dict(feature.get("properties") or {})
                properties.pop("risk_category", None)
                properties.pop("observed_flood_area_category", None)
                properties.pop("flood_probability", None)
                clean_feature["properties"] = properties
                sanitized.append(clean_feature)
            features = sanitized
        return {
            "available": True,
            "data_type": data_type,
            "source_file": path.name,
            "type": data.get("type", "FeatureCollection"),
            "features": features,
            "count": len(features),
            "message": (
                "Predicted locations produced by the trained model."
                if data_type == "model_predictions"
                else "Observed geographic records; these are not model predictions."
            ),
        }
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        return {
            "available": False,
            "data_type": "unavailable",
            "type": "FeatureCollection",
            "features": [],
            "message": f"Failed to read GeoJSON file: {exc}",
        }


def _safe_avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def get_dashboard_stats() -> dict[str, Any]:
    geo = load_flood_locations()
    features = geo.get("features", [])
    model_predictions_available = geo.get("data_type") == "model_predictions"
    predictions = features if model_predictions_available else []
    history = get_prediction_history(limit=1) if get_model_metadata().get("training_status") == "trained" else []

    low_risk = 0
    moderate_risk = 0
    high_risk = 0
    flood_risk_count = 0
    rainfalls: list[float] = []
    elevations: list[float] = []
    river_distances: list[float] = []

    for feat in predictions:
        props = feat.get("properties") or {}
        risk = str(props.get("risk_category", "")).strip().lower()
        pred_class = props.get("predicted_class")
        if pred_class == 1:
            flood_risk_count += 1
        if risk == "low":
            low_risk += 1
        elif risk in ("moderate", "medium"):
            moderate_risk += 1
        elif risk in ("high", "very high", "very_high"):
            high_risk += 1

        for key, bucket in (
            ("rainfall", rainfalls),
            ("elevation", elevations),
            ("river_distance", river_distances),
        ):
            val = props.get(key)
            if isinstance(val, (int, float)):
                bucket.append(float(val))

    latest = history[0] if history else None

    return {
        "geojson_available": geo.get("available", False),
        "geojson_data_type": geo.get("data_type", "unavailable"),
        "model_predictions_available": model_predictions_available,
        "risk_classification_available": any(
            (feature.get("properties") or {}).get("risk_category") for feature in predictions
        ),
        "total_monitored_locations": len(predictions),
        "observed_location_count": len(features) if geo.get("data_type") == "observed_locations" else 0,
        "flood_risk_locations": flood_risk_count,
        "low_risk_locations": low_risk,
        "moderate_risk_locations": moderate_risk,
        "high_risk_locations": high_risk,
        "latest_prediction": latest,
        "average_rainfall_mm": _safe_avg(rainfalls),
        "average_elevation_m": _safe_avg(elevations),
        "average_river_distance_m": _safe_avg(river_distances),
    }


def get_analytics_data() -> dict[str, Any]:
    geo = load_flood_locations()
    features = geo.get("features", [])
    model_meta = get_model_metadata()
    eda = read_json_safe(PROCESSED_DATA_DIR / "eda_summary.json")
    model_predictions_available = geo.get("data_type") == "model_predictions"

    flood_counts = {"Model Predicted Flood": 0, "Model Predicted No Flood": 0}
    risk_counts = {"Low": 0, "Moderate": 0, "High": 0, "Very High": 0}
    rainfall_vs_prob: list[dict[str, Any]] = []
    elevation_vs_prob: list[dict[str, Any]] = []
    river_vs_prob: list[dict[str, Any]] = []

    for feat in features if model_predictions_available else []:
        props = feat.get("properties") or {}
        pred = props.get("predicted_class")
        if pred == 1:
            flood_counts["Model Predicted Flood"] += 1
        elif pred == 0:
            flood_counts["Model Predicted No Flood"] += 1

        risk = str(props.get("risk_category") or "").strip().title()
        if risk in risk_counts:
            risk_counts[risk] += 1

        prob = props.get("flood_probability")
        if isinstance(prob, (int, float)):
            if isinstance(props.get("rainfall"), (int, float)):
                rainfall_vs_prob.append({"rainfall": props["rainfall"], "probability": round(prob * 100, 2)})
            if isinstance(props.get("elevation"), (int, float)):
                elevation_vs_prob.append({"elevation": props["elevation"], "probability": round(prob * 100, 2)})
            if isinstance(props.get("river_distance"), (int, float)):
                river_vs_prob.append({"river_distance": props["river_distance"], "probability": round(prob * 100, 2)})

    feature_importance = [
        {"feature": k, "importance": v}
        for k, v in (model_meta.get("feature_importance") or {}).items()
    ]
    risk_classification_available = model_predictions_available and any(
        (feature.get("properties") or {}).get("risk_category") for feature in features
    )

    return {
        "geojson_available": geo.get("available", False),
        "geojson_data_type": geo.get("data_type", "unavailable"),
        "model_predictions_available": model_predictions_available,
        "risk_classification_available": risk_classification_available,
        "data_message": geo.get("message"),
        "flood_distribution": [
            {"name": k, "count": v} for k, v in flood_counts.items()
        ] if model_predictions_available else [],
        "risk_distribution": [
            {"name": k, "count": v} for k, v in risk_counts.items()
        ] if risk_classification_available else [],
        "rainfall_vs_probability": rainfall_vs_prob,
        "elevation_vs_probability": elevation_vs_prob,
        "river_distance_vs_probability": river_vs_prob,
        "feature_importance": feature_importance if model_meta.get("training_status") == "trained" else [],
        "historical_trends": eda.get("historical_trends", []),
    }
