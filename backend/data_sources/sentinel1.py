"""Sentinel-1 SAR RTC connector via Microsoft Planetary Computer STAC (public, no auth required)."""

from __future__ import annotations

import logging
import math
import time
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.windows import Window

from config import COPERNICUS_CLIENT_ID, COPERNICUS_CLIENT_SECRET, COPERNICUS_STAC_URL, PLANETARY_COMPUTER_SAS_URL, PLANETARY_COMPUTER_STAC_URL
from data_sources.http_client import DEFAULT_HTTP_CLIENT, ResilientHTTPClient

LOGGER = logging.getLogger(__name__)
COLLECTION = "sentinel-1-rtc"


class Sentinel1SarConnector:
    source_name = "sentinel1_sar_rtc"
    source_url = f"{PLANETARY_COMPUTER_STAC_URL}/collections/{COLLECTION}"

    def __init__(self, client: ResilientHTTPClient = DEFAULT_HTTP_CLIENT) -> None:
        self.client = client
        self._sas_token: str | None = None
        self._sas_expiry: float = 0.0

    def get_sas_token(self) -> str:
        """Fetch and cache a short-lived public Microsoft Planetary Computer SAS token."""
        if self._sas_token and time.time() < self._sas_expiry - 120:
            return self._sas_token
        payload = self.client.get_json(f"{PLANETARY_COMPUTER_SAS_URL}/{COLLECTION}", use_cache=False)
        token = payload.get("token")
        if not token:
            raise RuntimeError("Planetary Computer did not return a SAS token for sentinel-1-rtc.")
        self._sas_token = str(token)
        # Default TTL cache of 30 minutes
        self._sas_expiry = time.time() + 1800
        return self._sas_token

    def sign_href(self, href: str) -> str:
        token = self.get_sas_token()
        sep = "&" if "?" in href else "?"
        return f"{href}{sep}{token}"

    def search_scenes(
        self,
        bbox: tuple[float, float, float, float],
        start_date: str,
        end_date: str,
        limit: int = 10,
        orbit_state: str | None = None,
        relative_orbit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search Sentinel-1 RTC scenes over a WGS84 bbox and date window."""
        body: dict[str, Any] = {
            "collections": [COLLECTION],
            "bbox": [float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])],
            "datetime": f"{start_date}T00:00:00Z/{end_date}T23:59:59Z",
            "limit": int(limit),
        }
        payload = self.client.post_json(f"{PLANETARY_COMPUTER_STAC_URL}/search", body=body, use_cache=True)
        features = payload.get("features") or []
        results = []
        for f in features:
            props = f.get("properties") or {}
            if orbit_state and props.get("sat:orbit_state") != orbit_state:
                continue
            if relative_orbit is not None and props.get("sat:relative_orbit") != relative_orbit:
                continue
            results.append(f)
        return results

    def read_window_db(
        self,
        signed_href: str,
        bbox_wgs84: tuple[float, float, float, float],
        target_size: int = 256,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """Read a downsampled WGS84 bbox window of a Sentinel-1 RTC COG and convert linear backscatter to dB."""
        west, south, east, north = bbox_wgs84
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.tiff"):
            with rasterio.open(signed_href) as src:
                transformer = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
                xs = [west, east, west, east]
                ys = [south, south, north, north]
                px, py = transformer.transform(xs, ys)
                min_x, max_x = min(px), max(px)
                min_y, max_y = min(py), max(py)
                win = rasterio.windows.from_bounds(min_x, min_y, max_x, max_y, transform=src.transform)
                # Clip window to dataset bounds
                full_win = Window(0, 0, src.width, src.height)
                win = win.intersection(full_win)
                if win.width < 1 or win.height < 1:
                    raise ValueError("Requested bbox does not intersect Sentinel-1 scene footprint.")
                out_h = min(target_size, max(16, int(win.height)))
                out_w = min(target_size, max(16, int(win.width)))
                arr = src.read(1, window=win, out_shape=(out_h, out_w), boundless=False).astype(np.float32)
                nodata = src.nodata
                if nodata is not None:
                    arr = np.where(arr == nodata, np.nan, arr)
                arr = np.where(arr <= 0, np.nan, arr)
                db = 10.0 * np.log10(arr)
                out_transform = rasterio.windows.transform(win, src.transform) * rasterio.Affine.scale(
                    win.width / out_w, win.height / out_h
                )
                return db, {
                    "crs": str(src.crs),
                    "transform": out_transform,
                    "shape": (out_h, out_w),
                    "bounds_native": (min_x, min_y, max_x, max_y),
                    "bounds_wgs84": bbox_wgs84,
                }

    def find_pre_post_pair(
        self,
        bbox: tuple[float, float, float, float],
        pre_start: str,
        pre_end: str,
        post_start: str,
        post_end: str,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Find matching-orbit pre-event and post-event Sentinel-1 RTC scenes over an AOI."""
        pre_scenes = self.search_scenes(bbox, pre_start, pre_end, limit=12)
        post_scenes = self.search_scenes(bbox, post_start, post_end, limit=12)
        if not pre_scenes or not post_scenes:
            return None, None

        # Prefer identical relative orbit + orbit state so incidence angle matches strictly
        for post in post_scenes:
            pp = post.get("properties") or {}
            rel = pp.get("sat:relative_orbit")
            orb = pp.get("sat:orbit_state")
            for pre in pre_scenes:
                prp = pre.get("properties") or {}
                if prp.get("sat:relative_orbit") == rel and prp.get("sat:orbit_state") == orb:
                    if "vv" in (pre.get("assets") or {}) and "vv" in (post.get("assets") or {}):
                        return pre, post

        # Fallback: same orbit direction if exact relative orbit not paired
        for post in post_scenes:
            orb = (post.get("properties") or {}).get("sat:orbit_state")
            for pre in pre_scenes:
                if (pre.get("properties") or {}).get("sat:orbit_state") == orb:
                    if "vv" in (pre.get("assets") or {}) and "vv" in (post.get("assets") or {}):
                        return pre, post
        return None, None

    def check_availability(self, lat: float, lon: float, limit: int = 5) -> dict[str, Any]:
        bbox = (lon - 0.25, lat - 0.25, lon + 0.25, lat + 0.25)
        try:
            items = self.search_scenes(bbox, "2023-06-01", "2026-12-31", limit=limit)
            images = [
                {
                    "id": f.get("id"),
                    "datetime": (f.get("properties") or {}).get("datetime"),
                    "platform": (f.get("properties") or {}).get("platform", "Sentinel-1"),
                    "orbit_state": (f.get("properties") or {}).get("sat:orbit_state"),
                    "relative_orbit": (f.get("properties") or {}).get("sat:relative_orbit"),
                    "instrument": "SAR (C-band, RTC VV/VH)",
                    "source": "Microsoft Planetary Computer STAC",
                }
                for f in items
            ]
            return {
                "available": len(images) > 0,
                "source": "Microsoft Planetary Computer STAC (sentinel-1-rtc)",
                "copernicus_cdse_auth_configured": bool(COPERNICUS_CLIENT_ID and COPERNICUS_CLIENT_SECRET),
                "note": "Periodic C-band SAR observations; cloud-penetrating. Not continuous real-time.",
                "count": len(images),
                "images": images,
            }
        except Exception as exc:
            return {
                "available": False,
                "source": "Microsoft Planetary Computer STAC (sentinel-1-rtc)",
                "copernicus_cdse_url": COPERNICUS_STAC_URL,
                "error": str(exc),
                "images": [],
            }

    def check_status(self) -> dict[str, Any]:
        res = self.check_availability(26.1445, 91.7362, limit=2)
        return {
            "source": self.source_name,
            "url": self.source_url,
            "available": res["available"],
            "auth_required": False,
            "coverage": "Global land surfaces (10m-30m RTC, 2014-present, 6-12 day revisit)",
            "license": "CC-BY 4.0 / Copernicus Sentinel Data",
            "sample_count": res.get("count", 0),
            "error": res.get("error"),
        }
