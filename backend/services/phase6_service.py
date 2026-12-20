"""Phase 6 services: Weather (Open-Meteo), Location Search, XAI, Historical Floods, and Reports."""

import csv
import io
from pathlib import Path
from typing import Any

import pandas as pd

from config import RAW_DATA_DIR
from database.db import get_prediction_history
from services.model_service import (
    _get_cached_model_and_pipeline,
    find_trained_model_path,
    get_model_metadata,
)
from services.weather_service import fetch_weather as weather_fetch_weather
from services.weather_service import search_locations as weather_search_locations

def fetch_weather(latitude: float, longitude: float, force_refresh: bool = False) -> tuple[dict[str, Any], int]:
    return weather_fetch_weather(latitude, longitude, force_refresh=force_refresh)


def search_locations(query: str, count: int = 8) -> tuple[dict[str, Any], int]:
    return weather_search_locations(query, count=count)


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
        RAW_DATA_DIR / "India_Flood_Inventory_v3.csv",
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
