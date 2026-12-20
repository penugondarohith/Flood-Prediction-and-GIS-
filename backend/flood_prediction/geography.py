"""Geographic validation for the isolated Asia Flood Prediction module."""

from __future__ import annotations

import math
from pathlib import Path
import threading
from typing import Iterable

import geopandas as gpd
from shapely.geometry import Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from config import BACKEND_DIR

ASIA_BOUNDARY_PATH = (
    BACKEND_DIR / "flood_prediction" / "data" / "boundaries" / "asia_boundary.geojson"
)

_ASIA_GEOMETRY: BaseGeometry | None = None
_ASIA_GEOMETRY_LOCK = threading.Lock()


def _asia_geometry() -> BaseGeometry:
    global _ASIA_GEOMETRY
    with _ASIA_GEOMETRY_LOCK:
        if _ASIA_GEOMETRY is not None:
            return _ASIA_GEOMETRY
        if not ASIA_BOUNDARY_PATH.is_file():
            raise FileNotFoundError("The Asia study-area boundary is unavailable.")
        boundary = gpd.read_file(ASIA_BOUNDARY_PATH)
        if boundary.empty or boundary.crs is None:
            raise ValueError("The Asia study-area boundary is empty or has no CRS.")
        geometry = unary_union(boundary.to_crs("EPSG:4326").geometry)
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError("The Asia study-area boundary geometry is invalid.")
        _ASIA_GEOMETRY = geometry
        return geometry


def validate_asia_coordinates(
    coordinates: Iterable[tuple[float, float]],
) -> None:
    geometry = _asia_geometry()
    coordinate_pairs = list(coordinates)
    if not coordinate_pairs:
        raise ValueError("At least one coordinate is required for Asia validation.")
    for latitude, longitude in coordinate_pairs:
        if (
            not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
        ):
            raise ValueError("Asia validation received coordinates outside WGS84 bounds.")
        if not geometry.covers(Point(longitude, latitude)):
            raise ValueError("Every training sample must fall within the Asia study-area boundary.")


def validate_asia_geodataframe(locations: gpd.GeoDataFrame) -> None:
    if locations.crs is None:
        raise ValueError("Prediction inputs must declare a coordinate reference system.")
    geometry = _asia_geometry()
    wgs84 = locations.to_crs("EPSG:4326")
    if not wgs84.geometry.map(geometry.covers).all():
        raise ValueError("Every prediction location must fall within the Asia study-area boundary.")
