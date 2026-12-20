"""Historical satellite flood detection routes (Sentinel-1 SAR RTC — Module A)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from services.phase7_service import check_satellite_availability, get_flood_extent
from services.satellite_service import SatelliteFloodDetectionService

bp = Blueprint("satellite_routes", __name__)


@bp.get("/api/satellite/availability")
def satellite_availability():
    lat = request.args.get("lat", default=26.1445, type=float)
    lon = request.args.get("lon", default=91.7362, type=float)
    data, status = check_satellite_availability(lat, lon)
    return jsonify(data), status


@bp.get("/api/satellite/events")
def satellite_events():
    svc = SatelliteFloodDetectionService()
    return jsonify({"count": len(svc.list_events()), "events": svc.list_events()})


@bp.get("/api/flood-extent")
def flood_extent():
    return jsonify(get_flood_extent())
