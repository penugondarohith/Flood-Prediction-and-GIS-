"""Dashboard, analytics, feature importance, and reports routes."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify

from models.model_registry import get_model_metadata
from services.analytics_service import get_plotly_analytics, get_reports_summary
from services.geo_service import get_dashboard_stats
from services.phase6_service import export_predictions_csv
from services.phase7_service import get_advanced_analytics

bp = Blueprint("analytics_routes", __name__)


@bp.get("/api/dashboard")
def dashboard():
    return jsonify(get_dashboard_stats())


@bp.get("/api/dashboard/overview")
def dashboard_overview():
    return jsonify(get_dashboard_stats())


@bp.get("/api/analytics")
def analytics():
    return jsonify(get_plotly_analytics())


@bp.get("/api/advanced-analytics")
def advanced_analytics():
    return jsonify(get_advanced_analytics())


@bp.get("/api/feature-importance")
def feature_importance():
    meta = get_model_metadata()
    imp = meta.get("feature_importance", {}) or {}
    return jsonify({
        "training_status": meta.get("training_status", "not_run"),
        "selected_model": meta.get("selected_model"),
        "features": list(imp.keys()),
        "importance": imp,
    })


@bp.get("/api/reports")
def reports():
    return jsonify(get_reports_summary())


@bp.get("/api/reports/csv")
def reports_csv():
    csv_text = export_predictions_csv()
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=flood_predictions_report.csv"},
    )
