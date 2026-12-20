"""Prediction, location validation, explainability, prediction history, and risk-map routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from database.repositories import PredictionRepository
from flood_prediction.service import get_prediction_status, validate_india_location
from models.schemas import validate_prediction_payload
from services.analytics_service import get_risk_map_geojson
from services.phase6_service import explain_prediction
from services.prediction_service import predict_and_record

bp = Blueprint("prediction_routes", __name__)


@bp.post("/api/predict")
def predict():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    result, code = predict_and_record(payload, enforce_india_boundary=False, create_alert=False)
    return jsonify(result), code


@bp.post("/api/location-predict")
def location_predict():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    result, code = predict_and_record(payload, enforce_india_boundary=True, create_alert=True)
    return jsonify(result), code


@bp.get("/api/prediction-history")
def prediction_history():
    limit = request.args.get("limit", default=100, type=int)
    history = PredictionRepository.list_recent(limit=min(max(limit, 1), 500))
    return jsonify({"count": len(history), "history": history})


@bp.get("/api/risk-map")
def risk_map():
    return jsonify(get_risk_map_geojson())


@bp.post("/api/explain-prediction")
def explain_prediction_endpoint():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    cleaned, err = validate_prediction_payload(payload)
    if err or cleaned is None:
        return jsonify({"error": err}), 400
    data, status = explain_prediction(cleaned)
    return jsonify(data), status


@bp.get("/api/india-prediction/status")
def india_prediction_status():
    return jsonify(get_prediction_status())


@bp.post("/api/india-prediction/validate-location")
def india_prediction_validate_location():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"valid": False, "error": "Request body must be valid JSON."}), 400
    data, status = validate_india_location(payload)
    return jsonify(data), status
