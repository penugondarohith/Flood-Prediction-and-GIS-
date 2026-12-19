"""SQLite database helper for storing and retrieving flood prediction history."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any

from config import BACKEND_DIR

DB_DIR = BACKEND_DIR / "database"
DB_PATH = DB_DIR / "predictions.db"


def get_connection() -> sqlite3.Connection:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prediction_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                rainfall REAL NOT NULL,
                elevation REAL NOT NULL,
                slope REAL NOT NULL,
                river_distance REAL NOT NULL,
                land_cover TEXT,
                predicted_class INTEGER NOT NULL,
                predicted_label TEXT NOT NULL,
                flood_probability REAL,
                risk_category TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                location_name TEXT,
                latitude REAL,
                longitude REAL,
                risk_level TEXT NOT NULL,
                flood_probability REAL,
                explanation TEXT NOT NULL,
                acknowledged INTEGER NOT NULL DEFAULT 0,
                acknowledged_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                alert_id INTEGER,
                channel TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alert_preferences (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                in_app_enabled INTEGER NOT NULL DEFAULT 1,
                email_enabled INTEGER NOT NULL DEFAULT 0,
                email_address TEXT,
                min_risk_level TEXT NOT NULL DEFAULT 'High'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS emergency_shelters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                name TEXT NOT NULL,
                facility_type TEXT NOT NULL DEFAULT 'Shelter',
                address TEXT,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                capacity INTEGER NOT NULL DEFAULT 0,
                available_capacity INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS emergency_resources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                updated_at TEXT NOT NULL,
                shelter_id INTEGER,
                resource_name TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 0,
                unit TEXT NOT NULL DEFAULT 'units'
            )
            """
        )
        conn.commit()


def save_prediction(record: dict[str, Any]) -> int:
    init_db()
    created_at = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO prediction_history (
                created_at, latitude, longitude, rainfall, elevation, slope,
                river_distance, land_cover, predicted_class, predicted_label,
                flood_probability, risk_category
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at,
                record.get("latitude"),
                record.get("longitude"),
                record["rainfall"],
                record["elevation"],
                record["slope"],
                record["river_distance"],
                record.get("land_cover"),
                record["predicted_class"],
                record["predicted_label"],
                record.get("flood_probability"),
                record.get("risk_category"),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_prediction_history(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, latitude, longitude, rainfall, elevation,
                   slope, river_distance, land_cover, predicted_class,
                   predicted_label, flood_probability, risk_category
            FROM prediction_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_alert_if_new(alert: dict[str, Any]) -> int | None:
    """Create an alert unless an unacknowledged alert for the same location and risk already exists."""
    init_db()
    loc = alert.get("location_name") or "Custom Coordinates"
    risk = alert["risk_level"]
    prefs = get_alert_preferences()
    ranks = {"Low": 1, "Moderate": 2, "High": 3, "Very High": 4, "Critical": 4}
    if not prefs.get("in_app_enabled", 1):
        return None
    if ranks.get(risk, 0) < ranks.get(prefs.get("min_risk_level") or "High", 3):
        return None
    with get_connection() as conn:
        existing = conn.execute(
            """
            SELECT id FROM alerts
            WHERE location_name = ? AND risk_level = ? AND acknowledged = 0
            LIMIT 1
            """,
            (loc, risk),
        ).fetchone()
        if existing:
            return None
        now = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            """
            INSERT INTO alerts (
                created_at, location_name, latitude, longitude,
                risk_level, flood_probability, explanation, acknowledged
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                now,
                loc,
                alert.get("latitude"),
                alert.get("longitude"),
                risk,
                alert.get("flood_probability"),
                alert["explanation"],
            ),
        )
        alert_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO notifications (created_at, alert_id, channel, message, status)
            VALUES (?, ?, 'in-app', ?, 'delivered')
            """,
            (now, alert_id, f"[{risk}] {loc}: {alert['explanation']}"),
        )
        conn.commit()
        return alert_id


def get_alerts(limit: int = 50) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def acknowledge_alert(alert_id: int) -> bool:
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE alerts SET acknowledged = 1, acknowledged_at = ? WHERE id = ?",
            (now, alert_id),
        )
        conn.commit()
        return cur.rowcount > 0


def get_notifications(limit: int = 50) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def get_alert_preferences() -> dict[str, Any]:
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM alert_preferences WHERE id = 1").fetchone()
        if row:
            return dict(row)
        return {
            "id": 1,
            "in_app_enabled": 1,
            "email_enabled": 0,
            "email_address": "",
            "min_risk_level": "High",
        }


def save_alert_preferences(prefs: dict[str, Any]) -> dict[str, Any]:
    init_db()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO alert_preferences (id, in_app_enabled, email_enabled, email_address, min_risk_level)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                in_app_enabled = excluded.in_app_enabled,
                email_enabled = excluded.email_enabled,
                email_address = excluded.email_address,
                min_risk_level = excluded.min_risk_level
            """,
            (
                1 if prefs.get("in_app_enabled", True) else 0,
                1 if prefs.get("email_enabled", False) else 0,
                prefs.get("email_address") or "",
                prefs.get("min_risk_level") or "High",
            ),
        )
        conn.commit()
    return get_alert_preferences()


def list_shelters() -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM emergency_shelters ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def add_shelter(data: dict[str, Any]) -> int:
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO emergency_shelters (
                created_at, name, facility_type, address, latitude, longitude, capacity, available_capacity
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                data["name"],
                data.get("facility_type") or "Shelter",
                data.get("address") or "",
                float(data["latitude"]),
                float(data["longitude"]),
                int(data.get("capacity", 0)),
                int(data.get("available_capacity", data.get("capacity", 0))),
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_resources() -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM emergency_resources ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def add_resource(data: dict[str, Any]) -> int:
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO emergency_resources (updated_at, shelter_id, resource_name, quantity, unit)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                now,
                data.get("shelter_id"),
                data["resource_name"],
                int(data.get("quantity", 0)),
                data.get("unit") or "units",
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
