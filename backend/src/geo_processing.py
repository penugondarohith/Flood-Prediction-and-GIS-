"""Geographical validation and CRS-safe point preparation."""

from __future__ import annotations

from typing import Any

import pandas as pd
import geopandas as gpd


LATITUDE_NAMES = ("latitude", "lat", "y")
LONGITUDE_NAMES = ("longitude", "lon", "lng", "long", "x")


def find_coordinate_columns(frame: pd.DataFrame) -> tuple[str | None, str | None]:
    normalized = {str(column).strip().lower(): str(column) for column in frame.columns}
    latitude = next((normalized[name] for name in LATITUDE_NAMES if name in normalized), None)
    longitude = next((normalized[name] for name in LONGITUDE_NAMES if name in normalized), None)
    return latitude, longitude


def validate_coordinates(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return a copy containing only valid WGS84 latitude/longitude rows."""
    result = frame.copy()
    latitude_column, longitude_column = find_coordinate_columns(result)
    details: dict[str, Any] = {
        "latitude_column": latitude_column,
        "longitude_column": longitude_column,
        "input_rows": int(len(result)),
        "valid_rows": 0,
        "invalid_rows": int(len(result)),
        "status": "unavailable",
    }
    if latitude_column is None or longitude_column is None:
        return result.iloc[0:0].copy(), details
    result["latitude"] = pd.to_numeric(result[latitude_column], errors="coerce")
    result["longitude"] = pd.to_numeric(result[longitude_column], errors="coerce")
    valid = result["latitude"].between(-90, 90) & result["longitude"].between(-180, 180)
    valid &= result["latitude"].notna() & result["longitude"].notna()
    result = result.loc[valid].copy()
    details.update({
        "valid_rows": int(len(result)),
        "invalid_rows": int(details["input_rows"] - len(result)),
        "status": "available" if len(result) else "unavailable",
    })
    return result, details


def points_from_frame(frame: pd.DataFrame, source_crs: str = "EPSG:4326") -> gpd.GeoDataFrame:
    """Create WGS84 points from validated coordinates."""
    validated, _ = validate_coordinates(frame)
    return gpd.GeoDataFrame(
        validated,
        geometry=gpd.points_from_xy(validated["longitude"], validated["latitude"]),
        crs=source_crs,
    )


def geometry_summary(frame: pd.DataFrame) -> dict[str, Any]:
    return {
        "has_geometry_column": "geometry" in frame.columns,
        "crs": str(getattr(frame, "crs", None)),
        "coordinate_columns": find_coordinate_columns(frame),
    }
