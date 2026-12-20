"""Centralized Open-Meteo forecast and geocoding integration.

Uses SQLite for a shared cache across backend workers and an in-process lock to
avoid duplicate concurrent requests for the same coordinates.
"""

from __future__ import annotations

import math
import logging
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Iterator

import requests

from config import API_DEBUG, BACKEND_DIR

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
CACHE_TTL_SECONDS = 15 * 60
LOCATION_CACHE_TTL_SECONDS = 30 * 60
MAX_RETRIES = 3
UPSTREAM_MIN_INTERVAL_SECONDS = 1.0
SCHEDULER_INTERVAL_SECONDS = 15 * 60

WEATHER_DB = BACKEND_DIR / "database" / "weather_cache.db"
_REQUEST_LOCKS: dict[str, threading.Lock] = {}
_REQUEST_LOCKS_GUARD = threading.Lock()
_SCHEDULER_START_LOCK = threading.Lock()
_SCHEDULER_THREAD: threading.Thread | None = None
_SESSION = requests.Session()
_LOGGER = logging.getLogger(__name__)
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


@contextmanager
def _connection() -> Iterator[sqlite3.Connection]:
    WEATHER_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(WEATHER_DB), timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS weather_request_state (
                state_id INTEGER PRIMARY KEY CHECK (state_id = 1),
                last_request_epoch REAL NOT NULL,
                next_allowed_epoch REAL NOT NULL DEFAULT 0
            )
            """
        )
        request_state_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(weather_request_state)")
        }
        if "next_allowed_epoch" not in request_state_columns:
            conn.execute(
                "ALTER TABLE weather_request_state ADD COLUMN next_allowed_epoch REAL NOT NULL DEFAULT 0"
            )
        conn.execute(
            """INSERT OR IGNORE INTO weather_request_state
            (state_id, last_request_epoch, next_allowed_epoch) VALUES (1, 0, 0)"""
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS weather_scheduler_state (
                state_id INTEGER PRIMARY KEY CHECK (state_id = 1),
                last_slot INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO weather_scheduler_state (state_id, last_slot)
            VALUES (1, -1)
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


def _retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    try:
        seconds = float(value)
        return max(0.0, seconds) if math.isfinite(seconds) else None
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())


def _request_forecast(params: dict[str, Any]) -> requests.Response:
    """Serialize forecast requests across threads and workers, with a global spacing."""
    with _connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """SELECT last_request_epoch, next_allowed_epoch
            FROM weather_request_state WHERE state_id = 1"""
        ).fetchone()
        last_request = float(row["last_request_epoch"]) if row else 0.0
        next_allowed = float(row["next_allowed_epoch"]) if row else 0.0
        delay = max(
            last_request + UPSTREAM_MIN_INTERVAL_SECONDS,
            next_allowed,
        ) - time.time()
        if delay > 0:
            time.sleep(delay)
        conn.execute(
            "UPDATE weather_request_state SET last_request_epoch = ? WHERE state_id = 1",
            (time.time(),),
        )
        try:
            response = _SESSION.get(FORECAST_URL, params=params, timeout=(4, 8))
        finally:
            conn.commit()
        return response


def _defer_forecast_requests(seconds: float) -> None:
    if seconds <= 0:
        return
    with _connection() as conn:
        conn.execute(
            """UPDATE weather_request_state
            SET next_allowed_epoch = MAX(next_allowed_epoch, ?)
            WHERE state_id = 1""",
            (time.time() + seconds,),
        )
        conn.commit()


def fetch_weather(latitude: float, longitude: float, force_refresh: bool = False) -> tuple[dict[str, Any], int]:
    """Fetch Open-Meteo weather with shared cache, stale fallback, and bounded retries."""
    valid, validation_error = _validate_coordinates(latitude, longitude)
    if not valid:
        return {"available": False, "error": validation_error, "source": "Open-Meteo"}, 400

    latitude = round(float(latitude), 4)
    longitude = round(float(longitude), 4)
    key = _key(latitude, longitude)
    request_started_at = time.time()

    cached = _read_weather_cache(key)
    if cached and not force_refresh:
        age = request_started_at - float(cached["retrieved_at_epoch"])
        if age < CACHE_TTL_SECONDS:
            response = dict(cached["response"])
            response.update({"cached": True, "stale": False, "live": False, "weather_status": "cached"})
            return response, 200

    lock = _get_location_lock(key)
    with lock:
        cached = _read_weather_cache(key)
        if cached:
            age = time.time() - float(cached["retrieved_at_epoch"])
            refreshed_during_wait = float(cached["retrieved_at_epoch"]) >= request_started_at
            if age < CACHE_TTL_SECONDS and (not force_refresh or refreshed_during_wait):
                response = dict(cached["response"])
                response.update({"cached": True, "stale": False, "live": False, "weather_status": "cached"})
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
                response = _request_forecast(params)
                if response.status_code == 429:
                    retry_after = _retry_after_seconds(response.headers.get("Retry-After"))
                    last_error = "Open-Meteo rate limit reached (HTTP 429)."
                    delay = retry_after if retry_after is not None else min(8.0, 1.0 * (2 ** attempt))
                    _defer_forecast_requests(delay)
                    if attempt < MAX_RETRIES:
                        time.sleep(delay)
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
                    "weather_status": "cached",
                    "warning": "Live weather refresh is unavailable; showing the last successful cached observation.",
                    "rate_limited": last_error.startswith("Open-Meteo rate limit"),
                    "retry_after_seconds": retry_after,
                })
                return stale_response, 200
            return {
                "available": False,
                "error": last_error,
                "source": "Open-Meteo",
                "weather_status": "unavailable",
                "rate_limited": last_error.startswith("Open-Meteo rate limit"),
                "retry_after_seconds": retry_after,
            }, 429 if last_error.startswith("Open-Meteo rate limit") else 502

        current = data.get("current")
        daily = data.get("daily")
        current = current if isinstance(current, dict) else {}
        daily = daily if isinstance(daily, dict) else {}
        values = {
            "temperature_c": current.get("temperature_2m"),
            "relative_humidity_pct": current.get("relative_humidity_2m"),
            "current_rain_mm": current.get("rain"),
            "current_precipitation_mm": current.get("precipitation"),
            "daily_rain_sum_mm": _first(daily.get("rain_sum")),
            "daily_precipitation_sum_mm": _first(daily.get("precipitation_sum")),
            "weather_code": current.get("weather_code"),
        }
        for name, value in list(values.items()):
            if value is not None and not _valid_number(value):
                values[name] = None

        if not any(value is not None for value in values.values()):
            if cached:
                stale_response = dict(cached["response"])
                stale_response.update({"available": True, "cached": True, "stale": True, "live": False, "weather_status": "cached", "warning": "Open-Meteo returned no usable values; showing cached weather."})
                return stale_response, 200
            return {
                "available": False,
                "error": "Open-Meteo returned no usable weather observations.",
                "source": "Open-Meteo",
                "weather_status": "unavailable",
            }, 502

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
            "weather_status": "live",
            **values,
            "note": "Daily rainfall sum is a forecast value; it is not an instantaneous or ground-observed reading.",
        }
        _write_weather_cache(key, latitude, longitude, result)
        return result, 200


def _claim_scheduler_slot(slot: int) -> bool:
    """Allow at most one worker to run a scheduled refresh in each interval."""
    with _connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT last_slot FROM weather_scheduler_state WHERE state_id = 1"
        ).fetchone()
        if row and int(row["last_slot"]) >= slot:
            return False
        conn.execute(
            "UPDATE weather_scheduler_state SET last_slot = ? WHERE state_id = 1",
            (slot,),
        )
        conn.commit()
        return True


def _refresh_cached_weather() -> None:
    with _connection() as conn:
        rows = conn.execute(
            "SELECT latitude, longitude FROM weather_cache ORDER BY retrieved_at_epoch DESC LIMIT 20"
        ).fetchall()
    for row in rows:
        fetch_weather(float(row["latitude"]), float(row["longitude"]), force_refresh=True)


def _weather_scheduler_loop() -> None:
    while True:
        time.sleep(30)
        slot = int(time.time() // SCHEDULER_INTERVAL_SECONDS)
        try:
            if _claim_scheduler_slot(slot):
                _refresh_cached_weather()
        except sqlite3.Error:
            _LOGGER.exception("Could not run scheduled weather refresh.")


def start_weather_scheduler() -> None:
    """Start one refresh loop per process; SQLite deduplicates worker refreshes."""
    global _SCHEDULER_THREAD
    if os.getenv("WEATHER_SCHEDULER_ENABLED", "true").strip().lower() in {"0", "false", "no"}:
        return
    if API_DEBUG and os.getenv("WERKZEUG_RUN_MAIN") != "true":
        return
    with _SCHEDULER_START_LOCK:
        if (
            (_SCHEDULER_THREAD and _SCHEDULER_THREAD.is_alive())
            or any(
                thread.name == "weather-refresh-scheduler" and thread.is_alive()
                for thread in threading.enumerate()
            )
        ):
            return
        _SCHEDULER_THREAD = threading.Thread(
            target=_weather_scheduler_loop,
            name="weather-refresh-scheduler",
            daemon=True,
        )
        _SCHEDULER_THREAD.start()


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
