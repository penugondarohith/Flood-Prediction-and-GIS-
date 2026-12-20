"""SRTM / AWS Terrarium public elevation tile connector (secondary DEM reference)."""

from __future__ import annotations

import math
from typing import Any

from config import AWS_TERRARIUM_BASE
from data_sources.http_client import DEFAULT_HTTP_CLIENT, ResilientHTTPClient


def _deg2num(lat_deg: float, lon_deg: float, zoom: int) -> tuple[int, int]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


class SrtmDemConnector:
    source_name = "srtm_terrarium_dem"
    source_url = AWS_TERRARIUM_BASE

    def __init__(self, client: ResilientHTTPClient = DEFAULT_HTTP_CLIENT) -> None:
        self.client = client

    def tile_url(self, lat: float, lon: float, zoom: int = 10) -> str:
        x, y = _deg2num(lat, lon, zoom)
        return f"{AWS_TERRARIUM_BASE}/{zoom}/{x}/{y}.tif"

    def check_status(self) -> dict[str, Any]:
        url = self.tile_url(26.1445, 91.7362, zoom=10)
        ok, status_code, err = self.client.head_status(url)
        return {
            "source": self.source_name,
            "url": self.source_url,
            "available": ok,
            "http_status": status_code,
            "auth_required": False,
            "coverage": "Global including India (SRTM/GMTED blended GeoTIFF tiles)",
            "license": "Open Data (AWS Terrain Tiles)",
            "error": err,
        }
