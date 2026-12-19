"""Phase 6 services: Weather (Open-Meteo), Location Search, XAI, Historical Floods, and Reports."""

import csv
import io
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from config import RAW_DATA_DIR
from database.db import get_prediction_history
from services.model_service import (
    _get_cached_model_and_pipeline,
    find_trained_model_path,
    get_model_metadata,
)

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


def fetch_weather(latitude: float, longitude: float) -> tuple[dict[str, Any], int]:
    """Fetch current weather observations/forecasts from Open-Meteo API."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,rain,precipitation,weather_code",
        "daily": "precipitation_sum,rain_sum",
        "timezone": "auto",
        "forecast_days": 1,
    }
    try:
        resp = requests.get(OPEN_METEO_FORECAST_URL, params=params, timeout=8)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        return {
            "available": False,
            "error": f"Weather API unavailable: {exc}",
            "source": "Open-Meteo",
        }, 502

    current = data.get("current") or {}
    daily = data.get("daily") or {}
    daily_rain = (daily.get("rain_sum") or [None])[0]

    return {
        "available": True,
        "source": "Open-Meteo",
        "data_type": "current_observation_and_daily_forecast",
        "latitude": data.get("latitude", latitude),
        "longitude": data.get("longitude", longitude),
        "timestamp": current.get("time"),
        "temperature_c": current.get("temperature_2m"),
        "relative_humidity_pct": current.get("relative_humidity_2m"),
        "current_rain_mm": current.get("rain"),
        "daily_rain_sum_mm": daily_rain,
        "weather_code": current.get("weather_code"),
        "note": "Daily rainfall sum is not instantaneous rainfall; verify units before model inference.",
    }, 200


def search_locations(query: str, count: int = 8) -> tuple[dict[str, Any], int]:
    """Search geographical locations using Open-Meteo Geocoding API."""
    if not query or len(query.strip()) < 2:
        return {"results": [], "error": "Query must be at least 2 characters."}, 400
    try:
        resp = requests.get(
            OPEN_METEO_GEOCODING_URL,
            params={"name": query.strip(), "count": count, "language": "en", "format": "json"},
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        return {"results": [], "error": f"Location search unavailable: {exc}"}, 502

    results = [
        {
            "name": item.get("name"),
            "admin1": item.get("admin1"),
            "country": item.get("country"),
            "latitude": item.get("latitude"),
            "longitude": item.get("longitude"),
            "elevation": item.get("elevation"),
        }
        for item in (data.get("results") or [])
    ]
    return {"count": len(results), "results": results}, 200


def explain_prediction(cleaned: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Compute SHAP or model-based feature contributions for a single prediction."""
    model_path = find_trained_model_path()
    if model_path is None:
        return {
            "available": False,
            "error": "Trained Phase 3 model is not available yet for XAI explanation.",
        }, 503

    model, pipeline = _get_cached_model_and_pipeline(model_path)
    meta = get_model_metadata()
    feature_columns = meta.get("input_features") or meta.get("feature_columns")
    if not isinstance(feature_columns, list) or not feature_columns:
        feature_columns = ["rainfall", "elevation", "slope", "river_distance"]
    row = {col: cleaned.get(col) for col in feature_columns}
    df = pd.DataFrame([row])
    X_input = pipeline.transform(df) if pipeline is not None else df

    contributions: list[dict[str, Any]] = []
    method = "model_feature_importance"
    try:
        import shap  # type: ignore

        explainer = shap.Explainer(model, X_input)
        shap_vals = explainer(X_input)
        vals = shap_vals.values[0]
        if hasattr(vals[0], "__len__"):
            vals = vals[:, 1]
        method = "SHAP"
        for feat, val in zip(feature_columns, vals):
            contributions.append({
                "feature": feat,
                "contribution": round(float(val), 4),
                "direction": "increases_flood_risk" if float(val) >= 0 else "decreases_flood_risk",
            })
    except Exception:
        importances = meta.get("feature_importance") or {}
        for feat in feature_columns:
            contributions.append({
                "feature": feat,
                "contribution": round(float(importances.get(feat, 0.0)), 4),
                "direction": "model_importance",
            })

    return {
        "available": True,
        "method": method,
        "note": "Contributions reflect model behavior, not causal proof.",
        "contributions": contributions,
    }, 200


def get_historical_floods(limit: int = 200) -> dict[str, Any]:
    """Load verified historical flood records from India_Flood_Inventory_v3.csv if present."""
    candidates = [
        RAW_DATA_DIR / "flood_inventory" / "India_Flood_Inventory_v3.csv",
        RAW_DATA_DIR.parent.parent / "India_Flood_Inventory_v3.csv",
    ]
    csv_path = next((p for p in candidates if p.exists()), None)
    if csv_path is None:
        return {
            "available": False,
            "source": None,
            "records": [],
            "yearly_counts": [],
            "message": "Historical flood inventory CSV not found.",
        }

    df = pd.read_csv(csv_path, nrows=5000)
    yearly_counts: list[dict[str, Any]] = []
    year_col = next((c for c in df.columns if "year" in c.lower()), None)
    if year_col:
        counts = df[year_col].dropna().astype(int).value_counts().sort_index()
        yearly_counts = [{"year": int(k), "events": int(v)} for k, v in counts.items()]

    records = df.head(limit).fillna("").to_dict(orient="records")
    return {
        "available": True,
        "source": csv_path.name,
        "total_rows_loaded": len(df),
        "yearly_counts": yearly_counts,
        "records": records,
    }


def export_predictions_csv() -> str:
    """Export SQLite prediction history as CSV text."""
    rows = get_prediction_history(limit=500)
    output = io.StringIO()
    if not rows:
        return "id,created_at,latitude,longitude,rainfall,elevation,slope,river_distance,land_cover,predicted_class,predicted_label,flood_probability,risk_category\n"
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()
