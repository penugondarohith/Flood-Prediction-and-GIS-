"""GIS map layers, observations, predictions, district-risk, and state-risk routes."""

from __future__ import annotations

from flask import Blueprint, jsonify

from services.analytics_service import get_district_risk_summary, get_state_risk_summary
from services.geo_service import (
    generate_model_predictions,
    get_prediction_model_status,
    load_flood_locations,
    load_model_predictions,
    load_observed_locations,
)

bp = Blueprint("gis_routes", __name__)


@bp.get("/api/flood-locations")
def flood_locations():
    return jsonify(load_flood_locations())


@bp.get("/api/flood/model-status")
def flood_model_status():
    return jsonify(get_prediction_model_status())


@bp.get("/api/flood/observations")
def flood_observations():
    return jsonify(load_observed_locations())


@bp.get("/api/flood/predictions")
def flood_predictions():
    return jsonify(load_model_predictions())


@bp.post("/api/flood/predictions/generate")
def generate_flood_predictions():
    result, status_code = generate_model_predictions()
    return jsonify(result), status_code


@bp.get("/api/district-risk")
def district_risk():
    return jsonify(get_district_risk_summary())


@bp.get("/api/state-risk")
def state_risk():
    return jsonify(get_state_risk_summary())
