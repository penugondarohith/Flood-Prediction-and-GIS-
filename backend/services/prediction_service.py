"""Prediction service wrapping validation, India-boundary checks, ML inference, and DB persistence."""

from __future__ import annotations

from typing import Any

from database.repositories import AlertRepository, PredictionRepository
from ml.predict import predict_single
from models.model_registry import get_expected_features, get_model_metadata
from models.schemas import validate_prediction_payload
from services.geospatial_service import is_within_india, locate_state_district


def validate_input(payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    meta = get_model_metadata()
    required = get_expected_features(meta) if meta.get("training_status") == "trained" else None
    return validate_prediction_payload(payload, required_features=required)


def predict_and_record(
    payload: dict[str, Any],
    enforce_india_boundary: bool = False,
    create_alert: bool = False,
) -> tuple[dict[str, Any], int]:
    cleaned, err = validate_input(payload)
    if err or cleaned is None:
        return {"error": err}, 400

    lat = cleaned.get("latitude")
    lon = cleaned.get("longitude")
    if lat is not None and lon is not None:
        try:
            inside = is_within_india(float(lat), float(lon))
        except Exception:
            inside = None
        if inside is False and enforce_india_boundary:
            return {
                "error": "Coordinates are outside the supported India boundary.",
                "geographic_scope": "India",
                "latitude": lat,
                "longitude": lon,
            }, 400
        location_admin = locate_state_district(float(lat), float(lon)) if inside else {}
    else:
        location_admin = {}

    result, pred_err, status_code = predict_single(cleaned)
    if pred_err or result is None:
        return {
            "error": pred_err,
            "training_status": get_model_metadata().get("training_status", "blocked"),
        }, status_code

    if location_admin:
        result["administrative_location"] = location_admin

    record_id = PredictionRepository.save({
        "latitude": cleaned.get("latitude"),
        "longitude": cleaned.get("longitude"),
        "rainfall": cleaned["rainfall"],
        "elevation": cleaned["elevation"],
        "slope": cleaned["slope"],
        "river_distance": cleaned["river_distance"],
        "land_cover": cleaned.get("land_cover"),
        "predicted_class": result["predicted_class"],
        "predicted_label": result["predicted_label"],
        "flood_probability": result["flood_probability"],
        "risk_category": result["risk_category"],
        "model_version": result.get("model_version"),
        "prediction_horizon": result.get("prediction_horizon"),
    })
    result["prediction_id"] = record_id
    if payload.get("location_name"):
        result["location_name"] = payload["location_name"]

    if create_alert and (
        result.get("risk_category") in ("Moderate", "High", "Very High", "Critical")
        or result.get("predicted_class") == 1
    ):
        AlertRepository.create_if_new({
            "location_name": payload.get("location_name") or location_admin.get("district") or "Custom Coordinates",
            "latitude": cleaned.get("latitude"),
            "longitude": cleaned.get("longitude"),
            "risk_level": result.get("risk_category") or "High",
            "flood_probability": result.get("flood_probability"),
            "explanation": f"Model-generated assessment: {result['predicted_label']} (not an official government warning).",
        })

    return result, 200
