"""Phase 6 services: Weather (Open-Meteo), Location Search, XAI (SHAP/importance), Historical Floods, and Reports."""

from __future__ import annotations

import csv
import io
from typing import Any

import pandas as pd

from config import PROJECT_ROOT, RAW_DATA_DIR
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
            "error": "Trained model is not available yet for XAI explanation.",
        }, 503

    model, pipeline = _get_cached_model_and_pipeline()
    meta = get_model_metadata()
    feature_columns = meta.get("input_features") or meta.get("feature_columns") or [
        "rainfall", "elevation", "slope", "river_distance", "land_cover"
    ]
    row = {col: cleaned.get(col) for col in feature_columns}
    df = pd.DataFrame([row], columns=feature_columns)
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
        names = list(pipeline.get_feature_names_out()) if pipeline is not None else feature_columns
        agg: dict[str, float] = {f: 0.0 for f in feature_columns}
        for col_name, v in zip(names, vals):
            clean = col_name.split("__", 1)[-1]
            hit = next((f for f in feature_columns if clean == f or clean.startswith(f"{f}_")), None)
            if hit:
                agg[hit] += float(v)
        method = "SHAP"
        for feat in feature_columns:
            val = agg[feat]
            contributions.append({
                "feature": feat,
                "contribution": round(val, 4),
                "direction": "increases_flood_risk" if val >= 0 else "decreases_flood_risk",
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
        "model_used": meta.get("selected_model"),
        "note": "Contributions reflect model behavior, not causal proof.",
        "contributions": contributions,
    }, 200


def get_historical_floods(limit: int = 200) -> dict[str, Any]:
    """Load verified historical flood records from India_Flood_Inventory_v3.csv with yearly trend summary."""
    candidates = [
        RAW_DATA_DIR / "flood_inventory" / "India_Flood_Inventory_v3.csv",
        RAW_DATA_DIR / "India_Flood_Inventory_v3.csv",
        PROJECT_ROOT / "India_Flood_Inventory_v3.csv",
    ]
    csv_path = next((p for p in candidates if p.is_file()), None)
    if csv_path is None:
        return {
            "available": False,
            "source": None,
            "records": [],
            "yearly_counts": [],
            "message": "Historical flood inventory CSV not found.",
        }

    df = pd.read_csv(csv_path, low_memory=False)
    yearly_counts: list[dict[str, Any]] = []
    if "Start Date" in df.columns:
        years = pd.to_datetime(df["Start Date"], dayfirst=True, errors="coerce").dt.year
        counts = years.dropna().astype(int).value_counts().sort_index()
        yearly_counts = [{"year": int(k), "events": int(v)} for k, v in counts.items()]
    else:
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
    """Export prediction history as CSV text."""
    rows = get_prediction_history(limit=500)
    output = io.StringIO()
    if not rows:
        return "id,created_at,latitude,longitude,rainfall,elevation,slope,river_distance,land_cover,predicted_class,predicted_label,flood_probability,risk_category,model_version,prediction_horizon\n"
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()
