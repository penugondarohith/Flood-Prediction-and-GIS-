"""Geospatial data, dashboard statistics, and analytics service for Phase 4."""

import json
from pathlib import Path
from typing import Any

from config import PROCESSED_DATA_DIR
from database.db import get_prediction_history
from services.model_service import get_model_metadata, read_json_safe

GEOJSON_CANDIDATES = (
    PROCESSED_DATA_DIR / "flood_locations.geojson",
    PROCESSED_DATA_DIR / "flood_predictions.geojson",
)


def find_geojson_path() -> Path | None:
    for path in GEOJSON_CANDIDATES:
        if path.exists():
            return path
    for path in sorted(PROCESSED_DATA_DIR.glob("*.geojson")):
        return path
    return None


def load_flood_locations() -> dict[str, Any]:
    path = find_geojson_path()
    if path is None:
        return {
            "available": False,
            "type": "FeatureCollection",
            "features": [],
            "message": "No GeoJSON prediction file found in backend/data/processed/.",
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        features = data.get("features", [])
        return {
            "available": True,
            "source_file": path.name,
            "type": data.get("type", "FeatureCollection"),
            "features": features,
            "count": len(features),
        }
    except (json.JSONDecodeError, OSError) as exc:
        return {
            "available": False,
            "type": "FeatureCollection",
            "features": [],
            "message": f"Failed to read GeoJSON file: {exc}",
        }


def _safe_avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def get_dashboard_stats() -> dict[str, Any]:
    geo = load_flood_locations()
    features = geo.get("features", [])
    history = get_prediction_history(limit=1)

    low_risk = 0
    moderate_risk = 0
    high_risk = 0
    flood_risk_count = 0
    rainfalls: list[float] = []
    elevations: list[float] = []
    river_distances: list[float] = []

    for feat in features:
        props = feat.get("properties") or {}
        risk = str(props.get("risk_category", "")).strip().lower()
        pred_class = props.get("predicted_class")
        if risk == "low":
            low_risk += 1
        elif risk in ("moderate", "medium"):
            moderate_risk += 1
            flood_risk_count += 1
        elif risk in ("high", "very high", "very_high"):
            high_risk += 1
            flood_risk_count += 1
        elif pred_class == 1:
            flood_risk_count += 1

        for key, bucket in (
            ("rainfall", rainfalls),
            ("elevation", elevations),
            ("river_distance", river_distances),
        ):
            val = props.get(key)
            if isinstance(val, (int, float)):
                bucket.append(float(val))

    latest = history[0] if history else None

    return {
        "geojson_available": geo.get("available", False),
        "total_monitored_locations": len(features),
        "flood_risk_locations": flood_risk_count,
        "low_risk_locations": low_risk,
        "moderate_risk_locations": moderate_risk,
        "high_risk_locations": high_risk,
        "latest_prediction": latest,
        "average_rainfall_mm": _safe_avg(rainfalls),
        "average_elevation_m": _safe_avg(elevations),
        "average_river_distance_m": _safe_avg(river_distances),
    }


def get_analytics_data() -> dict[str, Any]:
    geo = load_flood_locations()
    features = geo.get("features", [])
    model_meta = get_model_metadata()
    eda = read_json_safe(PROCESSED_DATA_DIR / "eda_summary.json")

    flood_counts = {"Observed Flood Area": 0, "No Observed Flood Area": 0}
    risk_counts = {"Low": 0, "Moderate": 0, "High": 0, "Very High": 0}
    rainfall_vs_prob: list[dict[str, Any]] = []
    elevation_vs_prob: list[dict[str, Any]] = []
    river_vs_prob: list[dict[str, Any]] = []

    for feat in features:
        props = feat.get("properties") or {}
        pred = props.get("predicted_class")
        observed_area = props.get("observed_flood_area_percent")
        if pred == 1:
            flood_counts["Observed Flood Area"] += 1
        elif pred == 0:
            flood_counts["No Observed Flood Area"] += 1
        elif isinstance(observed_area, (int, float)):
            if float(observed_area) > 0:
                flood_counts["Observed Flood Area"] += 1
            else:
                flood_counts["No Observed Flood Area"] += 1

        risk = str(props.get("risk_category") or props.get("observed_flood_area_category") or "").strip().title()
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

    return {
        "geojson_available": geo.get("available", False),
        "flood_distribution": [
            {"name": k, "count": v} for k, v in flood_counts.items()
        ] if features else [],
        "risk_distribution": [
            {"name": k, "count": v} for k, v in risk_counts.items()
        ] if features else [],
        "rainfall_vs_probability": rainfall_vs_prob,
        "elevation_vs_probability": elevation_vs_prob,
        "river_distance_vs_probability": river_vs_prob,
        "feature_importance": feature_importance,
        "historical_trends": eda.get("historical_trends", []),
    }
