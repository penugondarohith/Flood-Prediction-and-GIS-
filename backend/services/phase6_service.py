"""Phase 6 services: Weather (Open-Meteo), Location Search, XAI, Historical Floods, and Reports."""

import csv
import io
import math
import threading
import time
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
from services.weather_service import fetch_weather as weather_fetch_weather
from services.weather_service import search_locations as weather_search_locations

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

# In-memory cache for weather data
weather_cache: dict[str, tuple[dict[str, Any], int]] = {}
# Lock for synchronizing access to the cache
cache_lock: threading.Lock = threading.Lock()

WEATHER_CACHE_TTL_SECONDS = 12 * 60
WEATHER_CACHE: dict[str, dict[str, Any]] = {}
WEATHER_CACHE_LOCK = threading.Lock()

LOCATION_CACHE_TTL_SECONDS = 30 * 60
LOCATION_CACHE: dict[str, dict[str, Any]] = {}
LOCATION_CACHE_LOCK = threading.Lock()


def _weather_cache_key(latitude: float, longitude: float) -> str:
    return f"{round(float(latitude), 4)},{round(float(longitude), 4)}"


def _valid_weather_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _first_weather_value(value: Any) -> Any:
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _legacy_fetch_weather(latitude: float, longitude: float) -> tuple[dict[str, Any], int]:
    """Fetch, cache, validate, and rate-limit Open-Meteo weather requests."""
    latitude = round(float(latitude), 4)
    longitude = round(float(longitude), 4)
    key = _weather_cache_key(latitude, longitude)
    now = time.time()

    cached = None
    stale = None

    with cache_lock:
        cached = weather_cache.get(key)
        if cached:
            age = now - float(cached["retrieved_at_epoch"])
            if age < WEATHER_CACHE_TTL_SECONDS:
                cached_response = dict(cached["response"])
                cached_response["cached"] = True
                cached_response["stale"] = False
                return cached_response, 200

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,rain,precipitation,weather_code",
        "daily": "precipitation_sum,rain_sum",
        "timezone": "auto",
        "forecast_days": 1,
    }

    last_error = ""
    retry_after_seconds: float | None = None
    for attempt in range(2):
        try:
            resp = requests.get(OPEN_METEO_FORECAST_URL, params=params, timeout=8)
            if resp.status_code == 429:
                retry_header = resp.headers.get("Retry-After")
                try:
                    retry_after_seconds = float(retry_header) if retry_header else None
                except (TypeError, ValueError):
                    retry_after_seconds = None
                last_error = "Open-Meteo rate limit reached (HTTP 429)."
                if attempt == 0:
                    time.sleep(retry_after_seconds if retry_after_seconds is not None else 2.0)
                    continue
                break
            resp.raise_for_status()
            data = resp.json()
            break
        except requests.Timeout:
            last_error = "Weather API timed out."
            if attempt == 0:
                time.sleep(1.0)
                continue
            break
        except requests.RequestException as exc:
            last_error = f"Weather API unavailable: {exc}"
            if attempt == 0:
                time.sleep(1.0)
                continue
            break
    else:
        data = None

    stale = cached
    if "data" not in locals() or data is None:
        if stale:
            fallback = dict(stale["response"])
            fallback.update({
                "available": True,
                "cached": True,
                "stale": True,
                "warning": "Live weather refresh is unavailable; showing the last successful cached observation.",
            })
            return fallback, 200
        return {
            "available": False,
            "error": last_error or "Weather API unavailable.",
            "source": "Open-Meteo",
            "rate_limited": retry_after_seconds is not None or last_error.startswith("Open-Meteo rate limit"),
            "retry_after_seconds": retry_after_seconds,
        }, 429 if last_error.startswith("Open-Meteo rate limit") else 502

    current = data.get("current") or {}
    daily = data.get("daily") or {}
    values = {
        "temperature_c": current.get("temperature_2m"),
        "relative_humidity_pct": current.get("relative_humidity_2m"),
        "current_rain_mm": current.get("rain"),
        "current_precipitation_mm": current.get("precipitation"),
        "daily_rain_sum_mm": _first_weather_value(daily.get("rain_sum")),
        "daily_precipitation_sum_mm": _first_weather_value(daily.get("precipitation_sum")),
        "weather_code": current.get("weather_code"),
    }
    if not any(value is not None for value in values.values()) or not isinstance(data, dict):
        if stale:
            fallback = dict(stale["response"])
            fallback.update({"available": True, "cached": True, "stale": True, "warning": "Open-Meteo returned an invalid response; showing cached weather."})
            return fallback, 200
        return {"available": False, "error": "Open-Meteo returned no usable weather observations.", "source": "Open-Meteo"}, 502

    for key_name in ("temperature_c", "relative_humidity_pct", "current_rain_mm", "current_precipitation_mm", "daily_rain_sum_mm", "daily_precipitation_sum_mm", "weather_code"):
        if values[key_name] is not None and not _valid_weather_number(values[key_name]):
            values[key_name] = None

    retrieved_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    response = {
        "available": True,
        "source": "Open-Meteo",
        "data_type": "current_observation_and_daily_forecast",
        "latitude": data.get("latitude", latitude),
        "longitude": data.get("longitude", longitude),
        "timestamp": current.get("time"),
        "last_updated": retrieved_at,
        "cached": False,
        "stale": False,
        **values,
        "note": "Daily rainfall sum is not instantaneous rainfall; verify units before model inference.",
    }
    with cache_lock:
        weather_cache[key] = {"retrieved_at_epoch": now, "response": response}
    return response, 200


def _legacy_search_locations(query: str, count: int = 8) -> tuple[dict[str, Any], int]:
    """Search geographical locations using Open-Meteo Geocoding API."""
    if not query or len(query.strip()) < 2:
        return {"results": [], "error": "Query must be at least 2 characters."}, 400
    query = query.strip()
    cache_key = query.lower()
    now = time.time()
    with LOCATION_CACHE_LOCK:
        cached_location = LOCATION_CACHE.get(cache_key)
        if cached_location and now - float(cached_location["retrieved_at_epoch"]) < LOCATION_CACHE_TTL_SECONDS:
            response = dict(cached_location["response"])
            response["cached"] = True
            return response, 200

    try:
        resp = requests.get(
            OPEN_METEO_GEOCODING_URL,
            params={"name": query, "count": count, "language": "en", "format": "json"},
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        if "cached_location" in locals() and cached_location:
            response = dict(cached_location["response"])
            response.update({"cached": True, "stale": True, "warning": "Location search is unavailable; showing the last cached search."})
            return response, 200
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
    response = {"count": len(results), "results": results}

    with LOCATION_CACHE_LOCK:
        LOCATION_CACHE[cache_key] = {"retrieved_at_epoch": now, "response": response}
    return response, 200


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
