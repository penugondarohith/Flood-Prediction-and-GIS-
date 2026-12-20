"""Weather, environmental monitoring, geocoding, alerts, and notifications routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from database.repositories import AlertRepository
from services.phase6_service import fetch_weather, search_locations
from services.phase7_service import get_environmental_fusion_status

bp = Blueprint("weather_routes", __name__)


@bp.get("/api/weather")
def weather():
    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    if lat is None or lon is None:
        return jsonify({"error": "Query parameters 'lat' and 'lon' are required."}), 400
    force_refresh = request.args.get("refresh", default="false").lower() in ("1", "true", "yes")
    data, status = fetch_weather(lat, lon, force_refresh=force_refresh)
    return jsonify(data), status


@bp.get("/api/location-search")
def location_search():
    q = request.args.get("q", "")
    data, status = search_locations(q)
    return jsonify(data), status


@bp.get("/api/environmental-data")
def environmental_data():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    return jsonify(get_environmental_fusion_status(lat, lon))


@bp.get("/api/alerts")
def alerts():
    return jsonify({"alerts": AlertRepository.list_recent(limit=50)})


@bp.post("/api/alerts/acknowledge")
def alerts_acknowledge():
    payload = request.get_json(silent=True) or {}
    alert_id = payload.get("alert_id")
    if not isinstance(alert_id, int):
        return jsonify({"error": "Integer 'alert_id' is required."}), 400
    if not AlertRepository.acknowledge(alert_id):
        return jsonify({"error": "Alert not found."}), 404
    return jsonify({"acknowledged": True, "alert_id": alert_id})


@bp.get("/api/notifications")
def notifications():
    return jsonify({"notifications": AlertRepository.notifications(limit=50)})


@bp.route("/api/alert-preferences", methods=["GET", "POST"])
def alert_preferences():
    if request.method == "GET":
        return jsonify(AlertRepository.preferences())
    payload = request.get_json(silent=True) or {}
    return jsonify(AlertRepository.save_preferences(payload))
