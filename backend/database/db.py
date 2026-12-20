"""Database helper supporting SQLite for development/testing and PostgreSQL/PostGIS for production."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any

from config import DATABASE_DIR, DATABASE_URL, DEFAULT_SQLITE_PATH, IS_POSTGRES

DB_DIR = DATABASE_DIR
DB_PATH = DEFAULT_SQLITE_PATH


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection (used for local dev/testing)."""
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _get_postgres_engine():
    """Lazily construct SQLAlchemy engine when DATABASE_URL points to PostgreSQL."""
    try:
        from sqlalchemy import create_engine
    except ImportError as exc:
        raise RuntimeError(
            "PostgreSQL DATABASE_URL configured, but SQLAlchemy/psycopg2 are not installed."
        ) from exc
    return create_engine(DATABASE_URL, pool_pre_ping=True, future=True)


def get_db_info() -> dict[str, Any]:
    return {
        "backend": "postgresql" if IS_POSTGRES else "sqlite",
        "postgis_enabled": IS_POSTGRES,
        "location": "DATABASE_URL (redacted)" if IS_POSTGRES else str(DB_PATH),
    }


def init_db() -> None:
    if IS_POSTGRES:
        # Production schema initialization via SQLAlchemy/PostgreSQL (PostGIS optional)
        engine = _get_postgres_engine()
        from sqlalchemy import text

        with engine.begin() as conn:
            try:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
            except Exception:
                pass
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS prediction_history (
                        id SERIAL PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        latitude DOUBLE PRECISION,
                        longitude DOUBLE PRECISION,
                        rainfall DOUBLE PRECISION NOT NULL,
                        elevation DOUBLE PRECISION NOT NULL,
                        slope DOUBLE PRECISION NOT NULL,
                        river_distance DOUBLE PRECISION NOT NULL,
                        land_cover TEXT,
                        predicted_class INTEGER NOT NULL,
                        predicted_label TEXT NOT NULL,
                        flood_probability DOUBLE PRECISION,
                        risk_category TEXT,
                        model_version TEXT,
                        prediction_horizon TEXT
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS alerts (
                        id SERIAL PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        location_name TEXT,
                        latitude DOUBLE PRECISION,
                        longitude DOUBLE PRECISION,
                        risk_level TEXT NOT NULL,
                        flood_probability DOUBLE PRECISION,
                        explanation TEXT NOT NULL,
                        acknowledged INTEGER NOT NULL DEFAULT 0,
                        acknowledged_at TEXT
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS notifications (
                        id SERIAL PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        alert_id INTEGER,
                        channel TEXT NOT NULL,
                        message TEXT NOT NULL,
                        status TEXT NOT NULL
                    )
                    """
                )
            )
            conn.execute(
                text(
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
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS emergency_shelters (
                        id SERIAL PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        name TEXT NOT NULL,
                        facility_type TEXT NOT NULL DEFAULT 'Shelter',
                        address TEXT,
                        latitude DOUBLE PRECISION NOT NULL,
                        longitude DOUBLE PRECISION NOT NULL,
                        capacity INTEGER NOT NULL DEFAULT 0,
                        available_capacity INTEGER NOT NULL DEFAULT 0
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS emergency_resources (
                        id SERIAL PRIMARY KEY,
                        updated_at TEXT NOT NULL,
                        shelter_id INTEGER,
                        resource_name TEXT NOT NULL,
                        quantity INTEGER NOT NULL DEFAULT 0,
                        unit TEXT NOT NULL DEFAULT 'units'
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS training_runs (
                        id SERIAL PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        status TEXT NOT NULL,
                        selected_model TEXT,
                        model_version TEXT,
                        dataset_version TEXT,
                        sample_count INTEGER,
                        metrics_json TEXT,
                        notes TEXT
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS dataset_acquisitions (
                        id SERIAL PRIMARY KEY,
                        created_at TEXT NOT NULL,
                        source_name TEXT NOT NULL,
                        status TEXT NOT NULL,
                        records_fetched INTEGER DEFAULT 0,
                        coverage_json TEXT,
                        message TEXT
                    )
                    """
                )
            )
        return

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
                risk_category TEXT,
                model_version TEXT,
                prediction_horizon TEXT
            )
            """
        )
        # Migrate existing SQLite prediction_history table seamlessly
        existing_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(prediction_history)").fetchall()
        }
        if "model_version" not in existing_cols:
            conn.execute("ALTER TABLE prediction_history ADD COLUMN model_version TEXT")
        if "prediction_horizon" not in existing_cols:
            conn.execute("ALTER TABLE prediction_history ADD COLUMN prediction_horizon TEXT")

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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS training_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL,
                selected_model TEXT,
                model_version TEXT,
                dataset_version TEXT,
                sample_count INTEGER,
                metrics_json TEXT,
                notes TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_acquisitions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                source_name TEXT NOT NULL,
                status TEXT NOT NULL,
                records_fetched INTEGER DEFAULT 0,
                coverage_json TEXT,
                message TEXT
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
                flood_probability, risk_category, model_version, prediction_horizon
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                record.get("model_version"),
                record.get("prediction_horizon"),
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
                   predicted_label, flood_probability, risk_category,
                   model_version, prediction_horizon
            FROM prediction_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def record_training_run(
    status: str,
    selected_model: str | None = None,
    model_version: str | None = None,
    dataset_version: str | None = None,
    sample_count: int | None = None,
    metrics: dict[str, Any] | None = None,
    notes: str | None = None,
) -> int:
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO training_runs (
                created_at, status, selected_model, model_version,
                dataset_version, sample_count, metrics_json, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                status,
                selected_model,
                model_version,
                dataset_version,
                sample_count,
                json.dumps(metrics or {}),
                notes,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_training_history(limit: int = 50) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM training_runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        try:
            item["metrics"] = json.loads(item.pop("metrics_json") or "{}")
        except json.JSONDecodeError:
            item["metrics"] = {}
        out.append(item)
    return out


def record_dataset_acquisition(
    source_name: str,
    status: str,
    records_fetched: int = 0,
    coverage: dict[str, Any] | None = None,
    message: str | None = None,
) -> int:
    init_db()
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO dataset_acquisitions (
                created_at, source_name, status, records_fetched, coverage_json, message
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                source_name,
                status,
                int(records_fetched),
                json.dumps(coverage or {}),
                message,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_dataset_acquisitions(limit: int = 50) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM dataset_acquisitions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        try:
            item["coverage"] = json.loads(item.pop("coverage_json") or "{}")
        except json.JSONDecodeError:
            item["coverage"] = {}
        out.append(item)
    return out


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
