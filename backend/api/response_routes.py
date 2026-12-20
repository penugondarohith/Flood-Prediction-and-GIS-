"""Disaster response, impact assessment, emergency shelters/resources, and evacuation routing routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from database.repositories import EmergencyRepository
from services.phase7_service import generate_decision_support_report, get_impact_assessment
from services.phase8_service import get_response_dashboard, get_situation_summary, plan_evacuation_route

bp = Blueprint("response_routes", __name__)


@bp.get("/api/impact-assessment")
def impact_assessment():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    data, status = get_impact_assessment(lat, lon)
    return jsonify(data), status


@bp.post("/api/decision-support")
def decision_support():
    payload = request.get_json(silent=True) or {}
    lat = float(payload.get("latitude", 26.1445))
    lon = float(payload.get("longitude", 91.7362))
    return jsonify(generate_decision_support_report(lat, lon))


@bp.get("/api/response/dashboard")
def response_dashboard():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    return jsonify(get_response_dashboard(lat, lon))


@bp.get("/api/response/situation-summary")
def response_situation_summary():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    return jsonify(get_situation_summary(lat, lon))


@bp.route("/api/emergency/shelters", methods=["GET", "POST"])
def emergency_shelters():
    if request.method == "GET":
        return jsonify({"shelters": EmergencyRepository.shelters()})
    payload = request.get_json(silent=True) or {}
    if not payload.get("name") or payload.get("latitude") is None or payload.get("longitude") is None:
        return jsonify({"error": "Fields 'name', 'latitude', and 'longitude' are required."}), 400
    shelter_id = EmergencyRepository.add_shelter(payload)
    return jsonify({"id": shelter_id, "created": True}), 201


@bp.route("/api/emergency/resources", methods=["GET", "POST"])
def emergency_resources():
    if request.method == "GET":
        return jsonify({"resources": EmergencyRepository.resources()})
    payload = request.get_json(silent=True) or {}
    if not payload.get("resource_name"):
        return jsonify({"error": "Field 'resource_name' is required."}), 400
    res_id = EmergencyRepository.add_resource(payload)
    return jsonify({"id": res_id, "created": True}), 201


@bp.post("/api/routes/plan")
def routes_plan():
    payload = request.get_json(silent=True) or {}
    try:
        slat = float(payload["start_lat"])
        slon = float(payload["start_lon"])
        elat = float(payload["end_lat"])
        elon = float(payload["end_lon"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Valid 'start_lat', 'start_lon', 'end_lat', 'end_lon' are required."}), 400
    data, status = plan_evacuation_route(slat, slon, elat, elon)
    return jsonify(data), status
