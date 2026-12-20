"""Domain schemas, feature definitions, land-cover encodings, and input validation."""

from __future__ import annotations

import math
from typing import Any

# Core prediction feature schema (compatible with existing frontend form)
CORE_FEATURES = ["rainfall", "elevation", "slope", "river_distance", "land_cover"]

# Extended feature schema when historical rolling rainfall windows are provided
EXTENDED_FEATURES = [
    "latitude",
    "longitude",
    "rainfall",
    "rainfall_3d",
    "rainfall_7d",
    "rainfall_15d",
    "rainfall_30d",
    "historical_rainfall",
    "elevation",
    "slope",
    "river_distance",
    "land_cover",
]

# Official ESA WorldCover 2021 v200 class definitions
ESA_WORLDCOVER_CLASSES: dict[int, str] = {
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}
LAND_COVER_CODES = set(ESA_WORLDCOVER_CLASSES.keys())

# Physical validation bounds for numeric features
NUMERIC_BOUNDS: dict[str, tuple[float, float]] = {
    "rainfall": (0.0, 2000.0),
    "rainfall_3d": (0.0, 5000.0),
    "rainfall_7d": (0.0, 8000.0),
    "rainfall_15d": (0.0, 12000.0),
    "rainfall_30d": (0.0, 20000.0),
    "historical_rainfall": (0.0, 20000.0),
    "elevation": (-100.0, 9000.0),
    "slope": (0.0, 90.0),
    "river_distance": (0.0, 500000.0),
}

# Standard four-tier risk labels (thresholds derived from validation set, never arbitrary rainfall rules)
RISK_CATEGORIES = ("Low", "Moderate", "High", "Very High")


def classify_probability_risk(
    probability: float | None,
    thresholds: dict[str, float] | None = None,
) -> str | None:
    """Classify flood probability using validated model thresholds only."""
    if probability is None or not math.isfinite(probability):
        return None
    if not isinstance(thresholds, dict):
        return None
    very_high = thresholds.get("very_high")
    high = thresholds.get("high")
    moderate = thresholds.get("moderate")
    if very_high is not None and probability >= float(very_high):
        return "Very High"
    if high is not None and probability >= float(high):
        return "High"
    if moderate is not None and probability >= float(moderate):
        return "Moderate"
    if high is not None or moderate is not None:
        return "Low"
    return None


def validate_coordinates(
    latitude: Any,
    longitude: Any,
) -> tuple[tuple[float, float] | None, str | None]:
    """Validate WGS84 coordinate pair."""
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        return None, "Latitude and longitude must be valid numbers."
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError):
        return None, "Latitude and longitude must be valid numbers."
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None, "Latitude and longitude must be finite numbers."
    if not -90.0 <= lat <= 90.0:
        return None, "Latitude must be between -90 and 90 degrees."
    if not -180.0 <= lon <= 180.0:
        return None, "Longitude must be between -180 and 180 degrees."
    return (lat, lon), None


def validate_prediction_payload(
    payload: dict[str, Any],
    required_features: list[str] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate JSON request payload for flood prediction endpoints."""
    required = required_features or CORE_FEATURES
    cleaned: dict[str, Any] = {}

    for field in required:
        if field == "land_cover":
            raw_lc = payload.get("land_cover")
            if raw_lc is None or raw_lc == "":
                return None, "Missing required field: 'land_cover'. Use an ESA WorldCover 2021 class code."
            if isinstance(raw_lc, bool):
                return None, "Field 'land_cover' must be an ESA WorldCover 2021 class code."
            try:
                lc_val = float(raw_lc)
            except (TypeError, ValueError):
                return None, "Field 'land_cover' must be an ESA WorldCover 2021 class code."
            if not math.isfinite(lc_val) or not lc_val.is_integer() or int(lc_val) not in LAND_COVER_CODES:
                return None, "Field 'land_cover' must be one of the ESA WorldCover 2021 class codes."
            cleaned["land_cover"] = int(lc_val)
            continue

        if field in ("latitude", "longitude"):
            continue

        if field not in payload or payload[field] is None or payload[field] == "":
            return None, f"Missing required field: '{field}'."
        if isinstance(payload[field], bool):
            return None, f"Field '{field}' must be a valid number."
        try:
            value = float(payload[field])
        except (TypeError, ValueError):
            return None, f"Field '{field}' must be a valid number."
        min_val, max_val = NUMERIC_BOUNDS.get(field, (-1e9, 1e9))
        if not math.isfinite(value) or value < min_val or value > max_val:
            return None, f"Field '{field}' must be a finite number between {min_val} and {max_val}."
        cleaned[field] = value

    # Optional rolling rainfall fields if supplied
    for opt_field in ("rainfall_3d", "rainfall_7d", "rainfall_15d", "rainfall_30d", "historical_rainfall"):
        if opt_field in cleaned:
            continue
        raw = payload.get(opt_field)
        if raw is not None and raw != "":
            try:
                value = float(raw)
            except (TypeError, ValueError):
                return None, f"Field '{opt_field}' must be a valid number."
            min_val, max_val = NUMERIC_BOUNDS[opt_field]
            if not math.isfinite(value) or value < min_val or value > max_val:
                return None, f"Field '{opt_field}' must be a finite number between {min_val} and {max_val}."
            cleaned[opt_field] = value

    # Validate coordinates when supplied or required
    raw_lat = payload.get("latitude")
    raw_lon = payload.get("longitude")
    lat_required = "latitude" in required or "longitude" in required
    if lat_required or (raw_lat is not None and raw_lat != "") or (raw_lon is not None and raw_lon != ""):
        coords, coord_err = validate_coordinates(raw_lat, raw_lon)
        if coord_err or coords is None:
            return None, coord_err or "Valid 'latitude' and 'longitude' are required."
        cleaned["latitude"], cleaned["longitude"] = coords
    else:
        cleaned["latitude"] = None
        cleaned["longitude"] = None

    return cleaned, None
