"""HydroRIVERS v10 Asia river-network connector computing exact metric distance to nearest river."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

import numpy as np
import pyogrio
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import Point

from config import HYDRORIVERS_AS_GDB, RAW_DATA_DIR

LOGGER = logging.getLogger(__name__)
LAYER_NAME = "HydroRIVERS_v10_as"
# India WGS84 bounding box with small buffer for transboundary rivers (Brahmaputra, Ganga, Indus)
INDIA_BBOX = (67.5, 6.0, 98.0, 38.0)


class HydroRiversConnector:
    source_name = "hydrorivers_v10_asia"
    source_url = "https://www.hydrosheds.org/products/hydrorivers"

    def __init__(self, gdb_path: Path | None = None) -> None:
        self.gdb_path = gdb_path or HYDRORIVERS_AS_GDB

    def is_available(self) -> bool:
        return self.gdb_path.is_dir() and any(self.gdb_path.glob("*.gdbtable"))

    def distances_to_nearest_river_m(
        self,
        points_latlon: list[tuple[float, float]],
        bbox_pad_deg: float = 0.5,
    ) -> list[dict[str, Any]]:
        """Compute exact metric distance (m) to nearest HydroRIVERS Asia reach for a batch of WGS84 points.

        Uses bbox-filtered pyogrio read + projected EPSG:7755 (India NSF LCC) STRtree for speed & accuracy.
        """
        if not points_latlon:
            return []
        if not self.is_available():
            return [{"source": self.source_name, "river_distance_m": None, "error": "HydroRIVERS_v10_as.gdb missing"} for _ in points_latlon]

        lats = [p[0] for p in points_latlon]
        lons = [p[1] for p in points_latlon]
        bbox = (
            max(INDIA_BBOX[0] - 1, min(lons) - bbox_pad_deg),
            max(INDIA_BBOX[1] - 1, min(lats) - bbox_pad_deg),
            min(INDIA_BBOX[2] + 1, max(lons) + bbox_pad_deg),
            min(INDIA_BBOX[3] + 1, max(lats) + bbox_pad_deg),
        )
        # Filter to ORD_FLOW <= 7 (major to medium streams) if bbox is huge, otherwise keep all reaches
        span = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
        where_clause = "ORD_FLOW <= 7" if span > 10.0 else None

        rivers = pyogrio.read_dataframe(
            str(self.gdb_path),
            layer=LAYER_NAME,
            bbox=bbox,
            columns=["HYRIV_ID", "ORD_FLOW", "DIS_AV_CMS"],
            where=where_clause,
        )
        if rivers.empty:
            return [{"source": self.source_name, "river_distance_m": None, "error": "No rivers in bbox"} for _ in points_latlon]

        rivers_m = rivers.to_crs("EPSG:7755")
        geoms = rivers_m.geometry.values
        tree = STRtree(geoms)
        transformer = Transformer.from_crs("EPSG:4326", "EPSG:7755", always_xy=True)

        results: list[dict[str, Any]] = []
        for lat, lon in points_latlon:
            if not (math.isfinite(lat) and math.isfinite(lon)):
                results.append({"source": self.source_name, "river_distance_m": None, "error": "Invalid coordinate"})
                continue
            x, y = transformer.transform(lon, lat)
            pt = Point(x, y)
            idx = int(tree.nearest(pt))
            dist_m = float(pt.distance(geoms[idx]))
            row = rivers.iloc[idx]
            results.append({
                "source": self.source_name,
                "river_distance_m": round(dist_m, 2),
                "nearest_hyriv_id": int(row["HYRIV_ID"]) if row.get("HYRIV_ID") is not None else None,
                "nearest_ord_flow": int(row["ORD_FLOW"]) if row.get("ORD_FLOW") is not None else None,
                "nearest_discharge_cms": float(row["DIS_AV_CMS"]) if row.get("DIS_AV_CMS") is not None else None,
                "crs_distance": "EPSG:7755 (India NSF LCC metres)",
            })
        return results

    def check_status(self) -> dict[str, Any]:
        if not self.is_available():
            return {
                "source": self.source_name,
                "url": self.source_url,
                "available": False,
                "auth_required": False,
                "error": f"HydroRIVERS Asia GDB not found at {self.gdb_path}",
            }
        try:
            info = pyogrio.read_info(str(self.gdb_path), layer=LAYER_NAME)
            return {
                "source": self.source_name,
                "url": self.source_url,
                "available": True,
                "auth_required": False,
                "feature_count": int(info["features"]),
                "crs": str(info["crs"]),
                "bounds": list(info["total_bounds"]),
                "coverage": "Asia including 100% of India (HydroRIVERS v1.0)",
                "license": "Free for non-commercial & academic use (HydroSHEDS)",
            }
        except Exception as exc:
            return {"source": self.source_name, "available": False, "error": str(exc)}
