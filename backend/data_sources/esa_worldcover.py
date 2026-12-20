"""ESA WorldCover 2021 v200 (10m) COG connector (local tiles + public AWS S3 /vsicurl/)."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

import rasterio
from rasterio.windows import Window

from config import ESA_WORLDCOVER_S3_BASE, RAW_DATA_DIR
from models.schemas import ESA_WORLDCOVER_CLASSES

LOGGER = logging.getLogger(__name__)


def worldcover_tile_name(lat: float, lon: float) -> str:
    """Return ESA WorldCover 3x3 degree tile identifier covering (lat, lon)."""
    lat_base = math.floor(lat / 3.0) * 3
    lon_base = math.floor(lon / 3.0) * 3
    ns = "N" if lat_base >= 0 else "S"
    ew = "E" if lon_base >= 0 else "W"
    return f"ESA_WorldCover_10m_2021_v200_{ns}{abs(lat_base):02d}{ew}{abs(lon_base):03d}_Map"


class EsaWorldCoverConnector:
    source_name = "esa_worldcover_2021"
    source_url = ESA_WORLDCOVER_S3_BASE

    def __init__(self, local_dir: Path | None = None) -> None:
        self.local_dir = local_dir or RAW_DATA_DIR

    def _tile_uri(self, lat: float, lon: float) -> tuple[str, str]:
        tile = worldcover_tile_name(lat, lon)
        candidates = [
            self.local_dir / f"{tile}.tif",
            self.local_dir / "worldcover" / f"{tile}.tif",
        ]
        for p in candidates:
            # Skip incomplete .crdownload or tiny files
            if p.is_file() and p.suffix.lower() == ".tif" and p.stat().st_size > 1_000_000:
                return str(p), "local"
        return f"/vsicurl/{ESA_WORLDCOVER_S3_BASE}/{tile}.tif", "aws_s3_cog"

    def sample_land_cover(self, latitude: float, longitude: float) -> dict[str, Any]:
        uri, origin = self._tile_uri(latitude, longitude)
        env_opts = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
        if origin != "local":
            env_opts["CPL_VSIL_CURL_ALLOWED_EXTENSIONS"] = ".tif"
        try:
            with rasterio.Env(**env_opts):
                with rasterio.open(uri) as src:
                    row, col = src.index(longitude, latitude)
                    if row < 0 or col < 0 or row >= src.height or col >= src.width:
                        return {"land_cover": None, "origin": origin, "error": "Out of tile bounds"}
                    code = int(src.read(1, window=Window(col, row, 1, 1))[0, 0])
                    if code not in ESA_WORLDCOVER_CLASSES:
                        return {"land_cover": None, "raw_code": code, "origin": origin, "error": "NoData or unmapped code"}
                    return {
                        "source": self.source_name,
                        "origin": origin,
                        "tile": worldcover_tile_name(latitude, longitude),
                        "land_cover": code,
                        "land_cover_label": ESA_WORLDCOVER_CLASSES[code],
                        "spatial_resolution": "10 m (EPSG:4326)",
                    }
        except Exception as exc:
            LOGGER.warning("WorldCover sample failed at (%s, %s): %s", latitude, longitude, exc)
            return {"source": self.source_name, "origin": origin, "land_cover": None, "error": str(exc)}

    def sample_points_grouped(self, points: list[tuple[float, float]]) -> list[dict[str, Any]]:
        """Batch-sample land cover grouped by 3x3 degree tile so each COG opens ONCE."""
        results: list[dict[str, Any]] = [
            {"source": self.source_name, "land_cover": None, "land_cover_label": None}
            for _ in points
        ]
        by_tile: dict[str, list[tuple[int, float, float]]] = {}
        for idx, (lat, lon) in enumerate(points):
            by_tile.setdefault(worldcover_tile_name(lat, lon), []).append((idx, lat, lon))

        for tile, items in by_tile.items():
            _, slat, slon = items[0]
            uri, origin = self._tile_uri(slat, slon)
            env_opts = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
            if origin != "local":
                env_opts["CPL_VSIL_CURL_ALLOWED_EXTENSIONS"] = ".tif"
            try:
                with rasterio.Env(**env_opts):
                    with rasterio.open(uri) as src:
                        for idx, lat, lon in items:
                            row, col = src.index(lon, lat)
                            if row < 0 or col < 0 or row >= src.height or col >= src.width:
                                continue
                            code = int(src.read(1, window=Window(col, row, 1, 1))[0, 0])
                            if code in ESA_WORLDCOVER_CLASSES:
                                results[idx] = {
                                    "source": self.source_name,
                                    "origin": origin,
                                    "tile": tile,
                                    "land_cover": code,
                                    "land_cover_label": ESA_WORLDCOVER_CLASSES[code],
                                }
            except Exception as exc:
                LOGGER.warning("WorldCover tile %s failed: %s", tile, exc)
                for idx, _, _ in items:
                    results[idx]["error"] = str(exc)
        return results

    def check_status(self) -> dict[str, Any]:
        sample = self.sample_land_cover(26.1445, 91.7362)
        return {
            "source": self.source_name,
            "url": self.source_url,
            "available": sample.get("land_cover") is not None,
            "auth_required": False,
            "coverage": "Global including all of India (10m, 2021 v200 COG)",
            "license": "CC-BY 4.0 (ESA WorldCover consortium)",
            "sample": sample,
        }
