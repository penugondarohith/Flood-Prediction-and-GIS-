"""Centralized Open-Meteo forecast and geocoding integration.

Uses SQLite for a shared cache across backend workers and an in-process lock to
avoid duplicate concurrent requests for the same coordinates.
"""

from __future__ import annotations

import math
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

import requests

from config import BACKEND_DIR

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
CACHE_TTL_SECONDS = 15 * 60
LOCATION_CACHE_TTL_SECONDS = 30 * 60
MAX_RETRIES = 3

WEATHER_DB = BACKEND_DIR / "database" / "weather_cache.db"
_REQUEST_LOCKS: dict[str, threading.Lock] = {}
_REQUEST_LOCKS_GUARD = threading.Lock()
_SESSION = requests.Session()
_SESSION.headers.update({
    "User-Agent": "FloodPredictionAndGIS/1.0",
    "Accept": "application/json",
})


def _key(latitude: float, longitude: float) -> str:
    return f"{round(float(latitude), 4)},{round(float(longitude), 4)}"


def _get_location_lock(key: str) -> threading.Lock:
    with _REQUEST_LOCKS_GUARD:
        return _REQUEST_LOCKS.setdefault(key, threading.Lock())


def _validate_coordinates(latitude: float, longitude: float) -> tuple[bool, str | None]:
    if not math.isfinite(float(latitude)) or not math.isfinite(float(longitude)):
        return False, "Latitude and longitude must be valid numbers."
    if not -90 <= float(latitude) <= 90:
        return False, "Latitude must be between -90 and 90."
    if not -180 <= float(longitude) <= 180:
        return False, "Longitude must be between -180 and 180."
    return True, None


def _connection() -> sqlite3.Connection:
    WEATHER_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(WEATHER_DB), timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


def init_weather_cache() -> None:
    with _connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS weather_cache (
                cache_key TEXT PRIMARY KEY,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                response_json TEXT NOT NULL,
                retrieved_at_epoch REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS location_cache (
                cache_key TEXT PRIMARY KEY,
                response_json TEXT NOT NULL,
                retrieved_at_epoch REAL NOT NULL
            )
            """
        )
        conn.commit()


def _read_weather_cache(key: str) -> dict[str, Any] | None:
    with _connection() as conn:
        row = conn.execute(
            "SELECT response_json, retrieved_at_epoch FROM weather_cache WHERE cache_key = ?",
            (key,),
        ).fetchone()
    if row is None:
        return None
    import json
    return {
        "retrieved_at_epoch": float(row["retrieved_at_epoch"]),
        "response": json.loads(row["response_json"]),
    }


def _write_weather_cache(key: str, latitude: float, longitude: float, response: dict[str, Any]) -> None:
    import json
    with _connection() as conn:
        conn.execute(
            """
            INSERT INTO weather_cache (cache_key, latitude, longitude, response_json, retrieved_at_epoch)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                latitude=excluded.latitude,
                longitude=excluded.longitude,
                response_json=excluded.response_json,
                retrieved_at_epoch=excluded.retrieved_at_epoch
            """,
            (key, latitude, longitude, json.dumps(response), time.time()),
        )
        conn.commit()


def _valid_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _first(value: Any) -> Any:
    if isinstance(value, list):
        return value[0] if value else None
    return value


def fetch_weather(latitude: float, longitude: float, force_refresh: bool = False) -> tuple[dict[str, Any], int]:
    """Fetch Open-Meteo weather with shared cache, stale fallback, and bounded retries."""
    valid, validation_error = _validate_coordinates(latitude, longitude)
    if not valid:
        return {"available": False, "error": validation_error, "source": "Open-Meteo"}, 400

    latitude = round(float(latitude), 4)
    longitude = round(float(longitude), 4)
    key = _key(latitude, longitude)
    now = time.time()

    cached = _read_weather_cache(key)
    if cached and not force_refresh:
        age = now - float(cached["retrieved_at_epoch"])
        if age < CACHE_TTL_SECONDS:
            response = dict(cached["response"])
            response.update({"cached": True, "stale": False, "live": False})
            return response, 200

    lock = _get_location_lock(key)
    with lock:
        cached = _read_weather_cache(key)
        if cached and not force_refresh:
            age = now - float(cached["retrieved_at_epoch"])
            if age < CACHE_TTL_SECONDS:
                response = dict(cached["response"])
                response.update({"cached": True, "stale": False, "live": False})
                return response, 200

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,rain,precipitation,weather_code",
            "daily": "precipitation_sum,rain_sum",
            "timezone": "auto",
            "forecast_days": 1,
        }
        last_error = "Weather API unavailable."
        retry_after: float | None = None
        data: dict[str, Any] | None = None

        for attempt in range(MAX_RETRIES + 1):
            try:
                response = _SESSION.get(FORECAST_URL, params=params, timeout=(4, 8))
                if response.status_code == 429:
                    retry_header = response.headers.get("Retry-After")
                    try:
                        retry_after = max(0.0, float(retry_header)) if retry_header else None
                    except (TypeError, ValueError):
                        retry_after = None
                    last_error = "Open-Meteo rate limit reached (HTTP 429)."
                    if attempt < MAX_RETRIES:
                        delay = retry_after if retry_after is not None else min(8.0, 1.0 * (2 ** attempt))
                        time.sleep(min(delay, 30.0))
                        continue
                    break

                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Open-Meteo returned invalid JSON data.")
                break
            except requests.Timeout:
                last_error = "Weather API request timed out."
            except requests.ConnectionError:
                last_error = "Could not connect to the weather API."
            except requests.JSONDecodeError:
                last_error = "Weather API returned invalid JSON."
            except ValueError as exc:
                last_error = str(exc)
            except requests.RequestException as exc:
                last_error = f"Weather API unavailable: {exc}"

            if attempt < MAX_RETRIES:
                delay = min(8.0, 1.0 * (2 ** attempt))
                time.sleep(delay)

        if data is None:
            if cached:
                stale_response = dict(cached["response"])
                stale_response.update({
                    "available": True,
                    "cached": True,
                    "stale": True,
                    "live": False,
                    "warning": "Live weather refresh is unavailable; showing the last successful cached observation.",
                    "rate_limited": last_error.startswith("Open-Meteo rate limit"),
                    "retry_after_seconds": retry_after,
                })
                return stale_response, 200
            return {
                "available": False,
                "error": last_error,
                "source": "Open-Meteo",
                "rate_limited": last_error.startswith("Open-Meteo rate limit"),
                "retry_after_seconds": retry_after,
            }, 429 if last_error.startswith("Open-Meteo rate limit") else 502

        current = data.get("current") or {}
        daily = data.get("daily") or {}
        values = {
            "temperature_c": current.get("temperature_2m"),
            "relative_humidity_pct": current.get("relative_humidity_2m"),
            "current_rain_mm": current.get("rain"),
            "current_precipitation_mm": current.get("precipitation"),
            "daily_rain_sum_mm": _first(daily.get("rain_sum")),
            "daily_precipitation_sum_mm": _first(daily.get("precipitation_sum")),
            "weather_code": current.get("weather_code"),
        }
        if not any(value is not None for value in values.values()):
            if cached:
                stale_response = dict(cached["response"])
                stale_response.update({"available": True, "cached": True, "stale": True, "live": False, "warning": "Open-Meteo returned no usable values; showing cached weather."})
                return stale_response, 200
            return {"available": False, "error": "Open-Meteo returned no usable weather observations.", "source": "Open-Meteo"}, 502

        for name, value in list(values.items()):
            if value is not None and not _valid_number(value):
                values[name] = None

        retrieved_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        result = {
            "available": True,
            "source": "Open-Meteo",
            "data_type": "live_observation_and_daily_forecast",
            "latitude": data.get("latitude", latitude),
            "longitude": data.get("longitude", longitude),
            "timestamp": current.get("time"),
            "last_updated": retrieved_at,
            "cached": False,
            "stale": False,
            "live": True,
            **values,
            "note": "Daily rainfall sum is a forecast value; it is not an instantaneous or ground-observed reading.",
        }
        _write_weather_cache(key, latitude, longitude, result)
        return result, 200


def _read_location_cache(key: str) -> dict[str, Any] | None:
    import json
    with _connection() as conn:
        row = conn.execute(
            "SELECT response_json, retrieved_at_epoch FROM location_cache WHERE cache_key = ?",
            (key,),
        ).fetchone()
    if row is None:
        return None
    return {"retrieved_at_epoch": float(row["retrieved_at_epoch"]), "response": json.loads(row["response_json"])}


def search_locations(query: str, count: int = 8) -> tuple[dict[str, Any], int]:
    if not query or len(query.strip()) < 2:
        return {"results": [], "error": "Query must be at least 2 characters."}, 400
    query = query.strip()
    key = query.lower()
    now = time.time()
    cached = _read_location_cache(key)
    if cached and now - float(cached["retrieved_at_epoch"]) < LOCATION_CACHE_TTL_SECONDS:
        response = dict(cached["response"])
        response["cached"] = True
        return response, 200

    lock = _get_location_lock(f"location:{key}")
    with lock:
        cached = _read_location_cache(key)
        if cached and now - float(cached["retrieved_at_epoch"]) < LOCATION_CACHE_TTL_SECONDS:
            response = dict(cached["response"])
            response["cached"] = True
            return response, 200
        try:
            response = _SESSION.get(
                GEOCODING_URL,
                params={"name": query, "count": count, "language": "en", "format": "json"},
                timeout=(4, 8),
            )
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            if cached:
                stale = dict(cached["response"])
                stale.update({"cached": True, "stale": True, "warning": "Location search is unavailable; showing cached results."})
                return stale, 200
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
        result = {"count": len(results), "results": results, "cached": False}
        import json
        with _connection() as conn:
            conn.execute(
                """
                INSERT INTO location_cache (cache_key, response_json, retrieved_at_epoch)
                VALUES (?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    response_json=excluded.response_json,
                    retrieved_at_epoch=excluded.retrieved_at_epoch
                """,
                (key, json.dumps(result), time.time()),
            )
            conn.commit()
        return result, 200


init_weather_cache()
