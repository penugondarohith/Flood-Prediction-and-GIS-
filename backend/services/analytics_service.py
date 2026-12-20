"""Analytics service producing district/state risk summaries, Plotly-compatible JSON, and dashboard metrics."""

from __future__ import annotations

import json
from typing import Any

from config import PROCESSED_DATA_DIR, REPORTS_DIR
from models.model_registry import get_model_metadata, read_json_safe
from services.geo_service import get_analytics_data, get_dashboard_stats, load_model_predictions


def get_risk_map_geojson() -> dict[str, Any]:
    return load_model_predictions()


def get_state_risk_summary() -> dict[str, Any]:
    """Aggregate validated model predictions by Indian state."""
    preds = load_model_predictions()
    if not preds.get("available"):
        return {
            "available": False,
            "states": [],
            "message": preds.get("message") or "No current validated prediction GeoJSON available.",
        }
    buckets: dict[str, dict[str, Any]] = {}
    for feat in preds.get("features", []):
        props = feat.get("properties") or {}
        state = str(props.get("state") or "Unknown")
        b = buckets.setdefault(
            state,
            {
                "state": state,
                "total_points": 0,
                "predicted_flood_count": 0,
                "probabilities": [],
                "rainfalls": [],
                "risk_counts": {"Low": 0, "Moderate": 0, "High": 0, "Very High": 0},
            },
        )
        b["total_points"] += 1
        if props.get("predicted_class") == 1:
            b["predicted_flood_count"] += 1
        if isinstance(props.get("flood_probability"), (int, float)):
            b["probabilities"].append(float(props["flood_probability"]))
        if isinstance(props.get("rainfall"), (int, float)):
            b["rainfalls"].append(float(props["rainfall"]))
        rk = str(props.get("risk_category") or "")
        if rk in b["risk_counts"]:
            b["risk_counts"][rk] += 1

    rows = []
    for b in buckets.values():
        probs = b.pop("probabilities")
        rains = b.pop("rainfalls")
        b["mean_flood_probability"] = round(sum(probs) / len(probs), 4) if probs else None
        b["max_flood_probability"] = round(max(probs), 4) if probs else None
        b["mean_rainfall_mm"] = round(sum(rains) / len(rains), 2) if rains else None
        b["flood_rate_pct"] = round((b["predicted_flood_count"] / max(1, b["total_points"])) * 100.0, 2)
        rows.append(b)
    rows.sort(key=lambda r: (r["mean_flood_probability"] or 0.0), reverse=True)
    return {"available": True, "count": len(rows), "states": rows}


def get_district_risk_summary() -> dict[str, Any]:
    """Return observed district flood-area data (from Survey of India / District_FloodedArea.csv)."""
    path = PROCESSED_DATA_DIR / "flood_locations.geojson"
    if not path.is_file():
        return {"available": False, "districts": [], "message": "District flood-area GeoJSON not found."}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = []
        for feat in data.get("features", []):
            props = dict(feat.get("properties") or {})
            geom = feat.get("geometry") or {}
            coords = geom.get("coordinates") if geom.get("type") == "Point" else None
            rows.append({
                "district": props.get("district") or props.get("Dist_Name") or props.get("name"),
                "state": props.get("state") or props.get("state_name"),
                "observed_flood_area_percent": props.get("observed_flood_area_percent"),
                "permanent_water_percent": props.get("permanent_water_percent"),
                "latitude": coords[1] if isinstance(coords, list) and len(coords) == 2 else None,
                "longitude": coords[0] if isinstance(coords, list) and len(coords) == 2 else None,
                "data_type": "observed_historical_district_flood_area",
            })
        return {"available": True, "count": len(rows), "districts": rows}
    except (json.JSONDecodeError, OSError) as exc:
        return {"available": False, "districts": [], "message": str(exc)}


def get_reports_summary() -> dict[str, Any]:
    model_meta = get_model_metadata()
    quality = read_json_safe(REPORTS_DIR / "data_quality_report.json")
    comparison = read_json_safe(REPORTS_DIR / "model_comparison.json")
    return {
        "model_status": model_meta.get("training_status", "not_run"),
        "selected_model": model_meta.get("selected_model"),
        "model_version": model_meta.get("model_version"),
        "data_quality_report_available": bool(quality),
        "model_comparison_available": bool(comparison),
        "evaluation_report_markdown_available": (REPORTS_DIR / "model_evaluation_report.md").is_file(),
        "artifacts": {
            "confusion_matrix_png": (REPORTS_DIR / "confusion_matrix.png").is_file(),
            "roc_pr_curves_png": (REPORTS_DIR / "roc_pr_curves.png").is_file(),
            "feature_importance_png": (REPORTS_DIR / "feature_importance.png").is_file(),
        },
        "data_quality": quality or None,
        "model_comparison": comparison or None,
    }


def get_plotly_analytics() -> dict[str, Any]:
    """Return both existing dashboard chart format and Plotly-compatible trace payloads."""
    base = get_analytics_data()
    fi = base.get("feature_importance") or []
    plotly_traces = {
        "feature_importance_bar": {
            "data": [{
                "type": "bar",
                "orientation": "h",
                "x": [item["importance"] for item in reversed(fi)],
                "y": [item["feature"] for item in reversed(fi)],
            }],
            "layout": {"title": "Feature Importance", "xaxis": {"title": "Normalized Importance"}},
        } if fi else None,
        "risk_distribution_bar": {
            "data": [{
                "type": "bar",
                "x": [d["name"] for d in base.get("risk_distribution", [])],
                "y": [d["count"] for d in base.get("risk_distribution", [])],
            }],
            "layout": {"title": "Flood Risk Distribution"},
        } if base.get("risk_distribution") else None,
    }
    out = dict(base)
    out["plotly"] = plotly_traces
    return out
