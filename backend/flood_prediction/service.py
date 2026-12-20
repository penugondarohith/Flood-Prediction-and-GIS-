"""India-only prediction readiness and location validation."""

from __future__ import annotations

import math
import threading
from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely.geometry import Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from config import BACKEND_DIR
from flood_prediction.geography import ASIA_BOUNDARY_PATH

MODULE_DIR = BACKEND_DIR / "flood_prediction"
MODEL_DATA_DIR = MODULE_DIR / "data" / "processed"
MODEL_DIR = MODULE_DIR / "models"
PREDICTION_INPUTS_PATH = MODEL_DATA_DIR / "prediction_inputs.geojson"
PREDICTIONS_OUTPUT_PATH = MODEL_DATA_DIR / "flood_predictions.geojson"
INDIA_BOUNDARY_PATH = MODULE_DIR / "data" / "boundaries" / "india_boundary.geojson"

_INDIA_GEOMETRY: BaseGeometry | None = None
_INDIA_GEOMETRY_LOCK = threading.Lock()


def get_prediction_status() -> dict[str, Any]:
    """Report module-local readiness based on validated India boundary and trained model artifacts."""
    from models.model_registry import get_model_metadata

    boundary_available = INDIA_BOUNDARY_PATH.is_file()
    meta = get_model_metadata()
    trained = meta.get("training_status") == "trained" and bool(meta.get("geographic_scope_validated"))
    states = meta.get("geographic_scope_india_states") or []

    if trained and boundary_available:
        return {
            "available": True,
            "status": "ready",
            "training_status": "trained",
            "geographic_scope": "India",
            "boundary_available": True,
            "model_version": meta.get("model_version"),
            "selected_model": meta.get("selected_model"),
            "states_covered": states,
            "training_record_count": meta.get("training_record_count", 0),
            "calibrated_risk_thresholds": meta.get("calibrated_risk_thresholds"),
            "input_features": meta.get("input_features", []),
            "reason": None,
            "missing_requirements": [],
        }

    return {
        "available": False,
        "status": "awaiting_approved_data",
        "training_status": meta.get("training_status", "blocked"),
        "geographic_scope": "India",
        "boundary_available": boundary_available,
        "reason": (
            "India-wide prediction is disabled until an approved, validated dataset and "
            "India-specific model artifacts are installed in the Flood Prediction module."
        ),
        "missing_requirements": [
            "Approved India-wide flood observations with explicit, verified target labels.",
            "Environmental features matched to observations by location and date.",
            "A trained and evaluated India-specific model and preprocessing pipeline.",
        ],
    }


def _india_geometry() -> BaseGeometry:
    global _INDIA_GEOMETRY
    with _INDIA_GEOMETRY_LOCK:
        if _INDIA_GEOMETRY is not None:
            return _INDIA_GEOMETRY
        if not INDIA_BOUNDARY_PATH.is_file():
            raise FileNotFoundError("India district boundary data is unavailable.")

        boundaries = gpd.read_file(INDIA_BOUNDARY_PATH)
        if boundaries.empty or boundaries.crs is None:
            raise ValueError("India district boundary data is empty or has no CRS.")
        geometry = unary_union(boundaries.to_crs("EPSG:4326").geometry)
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError("India district boundary geometry is invalid.")
        _INDIA_GEOMETRY = geometry
        return geometry


def validate_india_location(payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Check coordinates against mapped Indian district boundaries."""
    coordinates: dict[str, float] = {}
    for name, minimum, maximum in (
        ("latitude", -90.0, 90.0),
        ("longitude", -180.0, 180.0),
    ):
        value = payload.get(name)
        if isinstance(value, bool):
            return {"valid": False, "error": f"'{name}' must be a valid number."}, 400
        try:
            coordinate = float(value)
        except (TypeError, ValueError):
            return {"valid": False, "error": f"'{name}' must be a valid number."}, 400
        if not math.isfinite(coordinate) or not minimum <= coordinate <= maximum:
            return {"valid": False, "error": f"'{name}' is outside its valid range."}, 400
        coordinates[name] = coordinate

    try:
        geometry = _india_geometry()
    except (OSError, ValueError) as error:
        return {
            "valid": False,
            "geographic_scope": "India",
            "error": str(error),
        }, 503

    point = Point(coordinates["longitude"], coordinates["latitude"])
    if not geometry.covers(point):
        return {
            "valid": False,
            "geographic_scope": "India",
            "latitude": coordinates["latitude"],
            "longitude": coordinates["longitude"],
            "error": "Coordinates are outside the mapped India district boundaries.",
        }, 200
    return {
        "valid": True,
        "geographic_scope": "India",
        "latitude": coordinates["latitude"],
        "longitude": coordinates["longitude"],
        "boundary_source": "India district boundary dataset",
    }, 200
