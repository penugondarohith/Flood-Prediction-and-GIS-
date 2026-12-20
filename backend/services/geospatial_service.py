"""Geospatial services: India boundary validation, district/state lookup, CRS helpers."""

from __future__ import annotations

import logging
import math
import threading
from typing import Any

import geopandas as gpd
from shapely.geometry import Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from config import DISTRICT_SHP_PATH, INDIA_BOUNDARY_PATH

LOGGER = logging.getLogger(__name__)
_LOCK = threading.Lock()
_INDIA_GEOM: BaseGeometry | None = None
_DISTRICTS_GDF: gpd.GeoDataFrame | None = None


def get_india_geometry() -> BaseGeometry:
    global _INDIA_GEOM
    with _LOCK:
        if _INDIA_GEOM is not None:
            return _INDIA_GEOM
        if not INDIA_BOUNDARY_PATH.is_file():
            raise FileNotFoundError(f"India boundary file not found: {INDIA_BOUNDARY_PATH}")
        gdf = gpd.read_file(INDIA_BOUNDARY_PATH)
        if gdf.empty or gdf.crs is None:
            raise ValueError("India boundary dataset is empty or missing CRS.")
        geom = unary_union(gdf.to_crs("EPSG:4326").geometry)
        if geom.is_empty or not geom.is_valid:
            geom = geom.buffer(0)
        _INDIA_GEOM = geom
        return geom


def is_within_india(latitude: float, longitude: float) -> bool:
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        return False
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        return False
    geom = get_india_geometry()
    return bool(geom.covers(Point(longitude, latitude)))


def get_districts_gdf() -> gpd.GeoDataFrame | None:
    global _DISTRICTS_GDF
    with _LOCK:
        if _DISTRICTS_GDF is not None:
            return _DISTRICTS_GDF
        if not DISTRICT_SHP_PATH.is_file():
            return None
        gdf = gpd.read_file(DISTRICT_SHP_PATH).to_crs("EPSG:4326")
        _DISTRICTS_GDF = gdf
        return gdf


def locate_state_district(latitude: float, longitude: float) -> dict[str, Any]:
    """Return Survey of India state and district containing (latitude, longitude)."""
    gdf = get_districts_gdf()
    if gdf is None or gdf.empty:
        return {"state": None, "district": None, "source": None}
    pt = Point(longitude, latitude)
    candidates = gdf.iloc[list(gdf.sindex.query(pt, predicate="intersects"))]
    if candidates.empty:
        return {"state": None, "district": None, "source": "Survey of India (SOI)"}
    row = candidates.iloc[0]
    return {
        "state": str(row.get("state_name") or row.get("state") or "").strip() or None,
        "district": str(row.get("district") or "").strip() or None,
        "state_code": str(row.get("stcode") or "").strip() or None,
        "district_code": str(row.get("dtcode") or "").strip() or None,
        "source": "Survey of India (SOI)",
    }


def list_states_and_districts() -> dict[str, list[str]]:
    gdf = get_districts_gdf()
    if gdf is None or gdf.empty:
        return {}
    mapping: dict[str, list[str]] = {}
    for state, grp in gdf.groupby("state_name"):
        mapping[str(state)] = sorted({str(d) for d in grp["district"].dropna().tolist()})
    return dict(sorted(mapping.items()))
