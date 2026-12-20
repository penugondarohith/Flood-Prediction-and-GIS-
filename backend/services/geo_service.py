"""Geospatial data, dashboard statistics, and analytics service for Phase 4."""

import json
from pathlib import Path
from typing import Any

from config import PROCESSED_DATA_DIR
from flood_prediction.service import (
    ASIA_BOUNDARY_PATH,
    PREDICTION_INPUTS_PATH,
    PREDICTIONS_OUTPUT_PATH,
)
from services.model_service import get_model_metadata, read_json_safe

OBSERVATIONS_PATH = PROCESSED_DATA_DIR / "flood_locations.geojson"
LEGACY_PREDICTIONS_PATH = PROCESSED_DATA_DIR / "flood_predictions.geojson"


def _asia_scope_validated(metadata: dict[str, Any]) -> bool:
    scope = " ".join(
        str(metadata.get("geographic_scope") or "")
        .strip()
        .lower()
        .replace("_", " ")
        .replace(",", " ")
        .split()
    )
    return (
        scope in {"asia", "asia including india"}
        and metadata.get("geographic_scope_validated") is True
    )


def _model_version(metadata: dict[str, Any]) -> str | None:
    version = metadata.get("model_version")
    if version:
        return str(version)
    model_name = metadata.get("selected_model")
    training_date = metadata.get("training_date_utc")
    if model_name and training_date:
        return f"{model_name}@{training_date}"
    return str(model_name) if model_name else None


def _is_current_prediction_file(path: Path, metadata: dict[str, Any] | None = None) -> bool:
    metadata = metadata or get_model_metadata()
    if metadata.get("training_status") != "trained" or not _asia_scope_validated(metadata):
        return False
    training_date = metadata.get("training_date_utc")
    if not training_date:
        return False
    expected_model_version = _model_version(metadata)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    if not isinstance(data, dict):
        return False
    features = data.get("features")
    if data.get("type") != "FeatureCollection" or not isinstance(features, list) or not features:
        return False
    for feature in features:
        properties = feature.get("properties") if isinstance(feature, dict) else None
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if not isinstance(properties, dict):
            return False
        coordinates = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if (
            properties.get("data_type") != "model_predictions"
            or properties.get("prediction_type") != "flood_classification"
            or properties.get("model_training_date_utc") != training_date
            or properties.get("model_version") != expected_model_version
            or not properties.get("country")
            or not properties.get("input_data_timestamp")
            or not (properties.get("state") or properties.get("admin_region"))
            or not isinstance(geometry, dict)
            or geometry.get("type") != "Point"
            or not isinstance(coordinates, list)
            or len(coordinates) != 2
            or not all(isinstance(value, (int, float)) for value in coordinates)
            or not -180 <= coordinates[0] <= 180
            or not -90 <= coordinates[1] <= 90
            or properties.get("predicted_class") not in (0, 1)
        ):
            return False
    return True


def _unavailable_geojson(data_type: str, message: str) -> dict[str, Any]:
    return {
        "available": False,
        "data_type": data_type,
        "type": "FeatureCollection",
        "features": [],
        "count": 0,
        "message": message,
    }


def load_observed_locations() -> dict[str, Any]:
    if not OBSERVATIONS_PATH.is_file():
        return _unavailable_geojson(
            "unavailable",
            "No observed-location GeoJSON is available.",
        )
    try:
        data = json.loads(OBSERVATIONS_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Observation data must be a GeoJSON FeatureCollection.")
        features = data.get("features")
        if data.get("type") != "FeatureCollection" or not isinstance(features, list):
            raise ValueError("Observation data must be a GeoJSON FeatureCollection.")
        sanitized = []
        for feature in features:
            if (
                not isinstance(feature, dict)
                or not isinstance(feature.get("geometry"), dict)
                or not isinstance(feature.get("properties") or {}, dict)
            ):
                raise ValueError("Observation features must contain geometry and object properties.")
            clean_feature = dict(feature)
            properties = dict(feature.get("properties") or {})
            for key in (
                "risk_category",
                "observed_flood_area_category",
                "flood_probability",
                "predicted_class",
                "predicted_label",
                "model_used",
                "model_training_date_utc",
            ):
                properties.pop(key, None)
            clean_feature["properties"] = properties
            sanitized.append(clean_feature)
        return {
            "available": True,
            "data_type": "observed_locations",
            "source_file": OBSERVATIONS_PATH.name,
            "type": "FeatureCollection",
            "features": sanitized,
            "count": len(sanitized),
            "message": "Observed district flood-area records; these are not model predictions.",
        }
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        return _unavailable_geojson("unavailable", f"Failed to read observed GeoJSON: {exc}")


def load_model_predictions() -> dict[str, Any]:
    metadata = get_model_metadata()
    if metadata.get("training_status") != "trained":
        return _unavailable_geojson(
            "model_predictions",
            metadata.get("reason") or "No validated trained flood model is available.",
        )
    if not _asia_scope_validated(metadata):
        return _unavailable_geojson(
            "model_predictions",
            "The trained model is not validated for the Asia study region.",
        )

    for path in (PREDICTIONS_OUTPUT_PATH, LEGACY_PREDICTIONS_PATH):
        if path.is_file() and _is_current_prediction_file(path, metadata):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                timestamp_value = data.get("prediction_generated_at_utc") or data.get("generated_at")
                generated_at = timestamp_value if isinstance(timestamp_value, str) else None
                features = []
                for feature in data["features"]:
                    clean_feature = dict(feature)
                    properties = dict(feature["properties"])
                    if (
                        generated_at
                        and not properties.get("prediction_generated_at_utc")
                    ):
                        properties["prediction_generated_at_utc"] = generated_at
                    clean_feature["properties"] = properties
                    features.append(clean_feature)
            except (json.JSONDecodeError, OSError, KeyError) as exc:
                return _unavailable_geojson(
                    "model_predictions",
                    f"Failed to read model-prediction GeoJSON: {exc}",
                )
            return {
                "available": True,
                "data_type": "model_predictions",
                "source_file": path.name,
                "type": "FeatureCollection",
                "features": features,
                "count": len(features),
                "prediction_generated_at_utc": generated_at,
                "message": "Current predictions from the validated Asia-scope model.",
            }
    return _unavailable_geojson(
        "model_predictions",
        "No current prediction GeoJSON matches the validated model version.",
    )


def get_prediction_model_status() -> dict[str, Any]:
    metadata = get_model_metadata()
    predictions = load_model_predictions()
    training_status = metadata.get("training_status", "not_run")
    geographic_scope_validated = _asia_scope_validated(metadata)
    missing_requirements = list(metadata.get("missing_requirements") or [])
    if training_status != "trained" and not metadata.get("reason"):
        missing_requirements.append("A trained model and preprocessing pipeline are required.")
    if training_status == "trained" and not geographic_scope_validated:
        missing_requirements.append(
            "Model metadata must confirm validated training samples within the Asia study region."
        )
    if not predictions["available"]:
        if not ASIA_BOUNDARY_PATH.is_file():
            missing_requirements.append("The Flood Prediction module has no Asia study-area boundary.")
        if not PREDICTION_INPUTS_PATH.is_file():
            missing_requirements.append(
                "A feature-complete, location- and timestamp-matched prediction input GeoJSON is unavailable."
            )
        missing_requirements.append("No current model-prediction GeoJSON is available.")

    if predictions["available"]:
        status = "ready"
    elif training_status != "trained":
        status = "blocked"
    elif not geographic_scope_validated:
        status = "geography_unverified"
    elif not ASIA_BOUNDARY_PATH.is_file() or not PREDICTION_INPUTS_PATH.is_file():
        status = "prediction_inputs_unavailable"
    else:
        status = "predictions_not_generated"

    return {
        "status": status,
        "training_status": training_status,
        "requested_geographic_scope": "Asia, including India",
        "model_geographic_scope": metadata.get("geographic_scope"),
        "geographic_scope_validated": geographic_scope_validated,
        "model_version": _model_version(metadata),
        "model_training_date_utc": metadata.get("training_date_utc"),
        "prediction_data_available": predictions["available"],
        "prediction_count": predictions.get("count", 0),
        "prediction_inputs_available": PREDICTION_INPUTS_PATH.is_file(),
        "can_generate_predictions": (
            training_status == "trained"
            and geographic_scope_validated
            and ASIA_BOUNDARY_PATH.is_file()
            and PREDICTION_INPUTS_PATH.is_file()
        ),
        "reason": metadata.get("reason") or predictions.get("message"),
        "missing_requirements": list(dict.fromkeys(missing_requirements)),
    }


def generate_model_predictions() -> tuple[dict[str, Any], int]:
    status = get_prediction_model_status()
    if status["prediction_data_available"] and not status["prediction_inputs_available"]:
        return {
            "status": "already_current",
            "message": "Current predictions already exist for the active model.",
            "prediction_count": status["prediction_count"],
            "model_version": status["model_version"],
        }, 200
    if status["training_status"] != "trained":
        return {
            "status": "blocked",
            "reason": status["reason"],
            "missing_requirements": status["missing_requirements"],
        }, 503
    if not status["can_generate_predictions"]:
        return {
            "status": "blocked",
            "reason": "Validated Asia-scope model, boundary, and feature-complete prediction inputs are required.",
            "missing_requirements": status["missing_requirements"],
        }, 409

    try:
        from src.generate_geospatial_predictions import generate_geospatial_predictions

        result = generate_geospatial_predictions()
    except (FileNotFoundError, OSError, RuntimeError, ValueError) as error:
        return {
            "status": "blocked",
            "reason": str(error),
            "missing_requirements": [str(error)],
        }, 409
    return result, 200


def find_geojson_path() -> Path | None:
    metadata = get_model_metadata()
    if metadata.get("training_status") == "trained" and _asia_scope_validated(metadata):
        for path in (PREDICTIONS_OUTPUT_PATH, LEGACY_PREDICTIONS_PATH):
            if path.is_file() and _is_current_prediction_file(path, metadata):
                return path
    return OBSERVATIONS_PATH if OBSERVATIONS_PATH.is_file() else None


def load_flood_locations() -> dict[str, Any]:
    predictions = load_model_predictions()
    if predictions["available"]:
        return predictions
    return load_observed_locations()


def _safe_avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def get_dashboard_stats() -> dict[str, Any]:
    observations = load_observed_locations()
    prediction_geo = load_model_predictions()
    model_status = get_prediction_model_status()
    predictions = prediction_geo.get("features", [])
    model_predictions_available = prediction_geo.get("available", False)

    low_risk = 0
    moderate_risk = 0
    high_risk = 0
    very_high_risk = 0
    flood_risk_count = 0
    prediction_timestamps: list[str] = []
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
        elif risk == "high":
            high_risk += 1
        elif risk in ("very high", "very_high"):
            very_high_risk += 1
        timestamp = props.get("prediction_generated_at_utc")
        if isinstance(timestamp, str) and timestamp:
            prediction_timestamps.append(timestamp)

        for key, bucket in (
            ("rainfall", rainfalls),
            ("elevation", elevations),
            ("river_distance", river_distances),
        ):
            val = props.get(key)
            if isinstance(val, (int, float)):
                bucket.append(float(val))

    return {
        "geojson_available": observations.get("available", False) or model_predictions_available,
        "geojson_data_type": (
            "model_predictions" if model_predictions_available
            else observations.get("data_type", "unavailable")
        ),
        "model_predictions_available": model_predictions_available,
        "observation_data_available": observations.get("available", False),
        "risk_classification_available": any(
            (feature.get("properties") or {}).get("risk_category") for feature in predictions
        ),
        "total_monitored_locations": len(predictions),
        "prediction_count": len(predictions),
        "observed_location_count": observations.get("count", 0),
        "predicted_flood_count": flood_risk_count,
        "predicted_no_flood_count": sum(
            (feature.get("properties") or {}).get("predicted_class") == 0
            for feature in predictions
        ),
        "flood_risk_locations": flood_risk_count,
        "low_risk_locations": low_risk,
        "moderate_risk_locations": moderate_risk,
        "high_risk_locations": high_risk,
        "very_high_risk_locations": very_high_risk,
        "latest_prediction_timestamp": (
            prediction_geo.get("prediction_generated_at_utc")
            or (max(prediction_timestamps) if prediction_timestamps else None)
        ),
        "latest_prediction": None,
        "average_rainfall_mm": _safe_avg(rainfalls),
        "average_elevation_m": _safe_avg(elevations),
        "average_river_distance_m": _safe_avg(river_distances),
        "prediction_status": model_status,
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
