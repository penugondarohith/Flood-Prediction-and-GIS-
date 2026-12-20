"""Copernicus DEM GLO-30 COG connector (local tiles + public AWS S3 /vsicurl/) with exact slope calculation."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.windows import Window

from config import COPERNICUS_DEM_S3_BASE, RAW_DATA_DIR

LOGGER = logging.getLogger(__name__)


def copernicus_tile_name(lat: float, lon: float) -> str:
    """Return Copernicus DEM GLO-30 (1 arc-sec ~30m) tile identifier covering (lat, lon)."""
    lat_floor = math.floor(lat)
    lon_floor = math.floor(lon)
    ns = "N" if lat_floor >= 0 else "S"
    ew = "E" if lon_floor >= 0 else "W"
    return f"Copernicus_DSM_COG_10_{ns}{abs(lat_floor):02d}_00_{ew}{abs(lon_floor):03d}_00_DEM"


class CopernicusDemConnector:
    source_name = "copernicus_dem_glo30"
    source_url = COPERNICUS_DEM_S3_BASE

    def __init__(self, local_dir: Path | None = None) -> None:
        self.local_dir = local_dir or RAW_DATA_DIR

    def _tile_uri(self, lat: float, lon: float) -> tuple[str, str]:
        tile = copernicus_tile_name(lat, lon)
        # Prefer local cached GeoTIFF if present (avoid duplicate re-downloads)
        candidates = [
            self.local_dir / f"{tile}.tif",
            self.local_dir / "elevation" / f"{tile}.tif",
        ]
        for p in candidates:
            if p.is_file() and p.stat().st_size > 10000:
                return str(p), "local"
        return f"/vsicurl/{COPERNICUS_DEM_S3_BASE}/{tile}/{tile}.tif", "aws_s3_cog"

    def sample_elevation_and_slope(
        self,
        latitude: float,
        longitude: float,
    ) -> dict[str, Any]:
        """Extract elevation (m) and slope (degrees) from Copernicus DEM GLO-30 using a 3x3 Horn window."""
        uri, origin = self._tile_uri(latitude, longitude)
        env_opts = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
        if origin != "local":
            env_opts["CPL_VSIL_CURL_ALLOWED_EXTENSIONS"] = ".tif"
        try:
            with rasterio.Env(**env_opts):
                with rasterio.open(uri) as src:
                    row, col = src.index(longitude, latitude)
                    if row < 0 or col < 0 or row >= src.height or col >= src.width:
                        return {"elevation_m": None, "slope_deg": None, "origin": origin, "error": "Out of tile bounds"}
                    r0 = max(0, row - 1)
                    c0 = max(0, col - 1)
                    r1 = min(src.height, row + 2)
                    c1 = min(src.width, col + 2)
                    win = Window(c0, r0, c1 - c0, r1 - r0)
                    block = src.read(1, window=win).astype(np.float64)
                    nodata = src.nodata
                    if nodata is not None:
                        block = np.where(block == nodata, np.nan, block)
                    center_r = row - r0
                    center_c = col - c0
                    elev = float(block[center_r, center_c])
                    if not math.isfinite(elev):
                        return {"elevation_m": None, "slope_deg": None, "origin": origin, "error": "NoData pixel"}

                    slope = _compute_slope_deg(block, src.res[0], src.res[1], latitude)
                    return {
                        "source": self.source_name,
                        "origin": origin,
                        "tile": copernicus_tile_name(latitude, longitude),
                        "elevation_m": round(elev, 2),
                        "slope_deg": round(slope, 3) if slope is not None else None,
                        "spatial_resolution": "~30 m (1 arc-second, EPSG:4326)",
                    }
        except Exception as exc:
            LOGGER.warning("Copernicus DEM sample failed at (%s, %s): %s", latitude, longitude, exc)
            return {
                "source": self.source_name,
                "origin": origin,
                "elevation_m": None,
                "slope_deg": None,
                "error": str(exc),
            }

    def sample_points_grouped(
        self,
        points: list[tuple[float, float]],
    ) -> list[dict[str, Any]]:
        """Batch-sample elevation & slope grouped by 1x1 degree tile so each remote COG opens ONCE."""
        results: list[dict[str, Any]] = [
            {"source": self.source_name, "elevation_m": None, "slope_deg": None}
            for _ in points
        ]
        by_tile: dict[str, list[tuple[int, float, float]]] = {}
        for idx, (lat, lon) in enumerate(points):
            by_tile.setdefault(copernicus_tile_name(lat, lon), []).append((idx, lat, lon))

        for tile, items in by_tile.items():
            _, sample_lat, sample_lon = items[0]
            uri, origin = self._tile_uri(sample_lat, sample_lon)
            env_opts = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
            if origin != "local":
                env_opts["CPL_VSIL_CURL_ALLOWED_EXTENSIONS"] = ".tif"
            try:
                with rasterio.Env(**env_opts):
                    with rasterio.open(uri) as src:
                        nodata = src.nodata
                        res_x, res_y = src.res[0], src.res[1]
                        for idx, lat, lon in items:
                            row, col = src.index(lon, lat)
                            if row < 0 or col < 0 or row >= src.height or col >= src.width:
                                continue
                            r0, c0 = max(0, row - 1), max(0, col - 1)
                            r1, c1 = min(src.height, row + 2), min(src.width, col + 2)
                            block = src.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype(np.float64)
                            if nodata is not None:
                                block = np.where(block == nodata, np.nan, block)
                            elev = float(block[row - r0, col - c0])
                            if not math.isfinite(elev):
                                continue
                            slope = _compute_slope_deg(block, res_x, res_y, lat)
                            results[idx] = {
                                "source": self.source_name,
                                "origin": origin,
                                "tile": tile,
                                "elevation_m": round(elev, 2),
                                "slope_deg": round(slope, 3) if slope is not None else None,
                            }
            except Exception as exc:
                LOGGER.warning("Copernicus DEM tile %s failed: %s", tile, exc)
                for idx, _, _ in items:
                    results[idx]["error"] = str(exc)
        return results

    def check_status(self) -> dict[str, Any]:
        sample = self.sample_elevation_and_slope(26.1445, 91.7362)
        return {
            "source": self.source_name,
            "url": self.source_url,
            "available": sample.get("elevation_m") is not None,
            "auth_required": False,
            "coverage": "Global including all of India (~30m GLO-30 COG)",
            "variables": ["elevation_m", "slope_deg (derived)"],
            "license": "Free public access (Copernicus / ESA / Airbus)",
            "sample": sample,
        }


def _compute_slope_deg(block: np.ndarray, res_lon_deg: float, res_lat_deg: float, lat_deg: float) -> float | None:
    """Compute terrain slope in degrees from a 2D elevation patch using metric cell spacing."""
    if block.shape[0] < 2 or block.shape[1] < 2:
        return None
    if not np.all(np.isfinite(block)):
        # Fill single missing edge pixel with local median ONLY for gradient estimation if center is finite
        finite_vals = block[np.isfinite(block)]
        if finite_vals.size < 4:
            return None
        block = np.where(np.isfinite(block), block, float(np.median(finite_vals)))
    # Convert angular spacing (degrees) at given latitude into metres
    dx_m = max(1e-3, abs(res_lon_deg) * 111320.0 * max(0.1, math.cos(math.radians(lat_deg))))
    dy_m = max(1e-3, abs(res_lat_deg) * 110540.0)
    dz_dy, dz_dx = np.gradient(block, dy_m, dx_m)
    cy, cx = block.shape[0] // 2, block.shape[1] // 2
    grad = math.hypot(float(dz_dx[cy, cx]), float(dz_dy[cy, cx]))
    return math.degrees(math.atan(grad))
