"""Historical flood records routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from services.phase6_service import get_historical_floods

bp = Blueprint("historical_flood_routes", __name__)


@bp.get("/api/historical-floods")
def historical_floods():
    limit = request.args.get("limit", default=200, type=int)
    return jsonify(get_historical_floods(limit=min(max(limit, 1), 2000)))
