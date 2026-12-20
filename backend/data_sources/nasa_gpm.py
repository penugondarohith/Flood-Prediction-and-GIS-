"""NASA GPM IMERG connector (requires NASA Earthdata Login bearer token for granule download)."""

from __future__ import annotations

from typing import Any

from config import EARTHDATA_PASSWORD, EARTHDATA_TOKEN, EARTHDATA_USERNAME
from data_sources.http_client import DEFAULT_HTTP_CLIENT, ResilientHTTPClient

CMR_GRANULES_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
GPM_SHORT_NAME = "GPM_3IMERGDF"  # Daily Final Run v07 (0.1 deg ~10 km)


class NasaGpmImergConnector:
    source_name = "nasa_gpm_imerg"
    source_url = "https://gpm.nasa.gov/data/imerg"

    def __init__(self, client: ResilientHTTPClient = DEFAULT_HTTP_CLIENT) -> None:
        self.client = client

    def is_authenticated(self) -> bool:
        return bool(EARTHDATA_TOKEN or (EARTHDATA_USERNAME and EARTHDATA_PASSWORD))

    def search_granules(
        self,
        bbox: tuple[float, float, float, float],
        start_date: str,
        end_date: str,
        page_size: int = 5,
    ) -> dict[str, Any]:
        """Search NASA CMR (unauthenticated metadata search) for GPM IMERG daily granules."""
        params = {
            "short_name": GPM_SHORT_NAME,
            "temporal": f"{start_date}T00:00:00Z,{end_date}T23:59:59Z",
            "bounding_box": f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}",
            "page_size": page_size,
        }
        data = self.client.get_json(CMR_GRANULES_URL, params=params)
        entries = data.get("feed", {}).get("entry", [])
        return {
            "source": self.source_name,
            "short_name": GPM_SHORT_NAME,
            "count": len(entries),
            "auth_configured_for_download": self.is_authenticated(),
            "granules": [
                {
                    "id": e.get("id"),
                    "title": e.get("title"),
                    "time_start": e.get("time_start"),
                    "time_end": e.get("time_end"),
                }
                for e in entries
            ],
        }

    def check_status(self) -> dict[str, Any]:
        authed = self.is_authenticated()
        try:
            search = self.search_granules((68.0, 6.0, 97.5, 37.5), "2023-07-01", "2023-07-03", page_size=2)
            return {
                "source": self.source_name,
                "url": self.source_url,
                "available": authed,
                "metadata_search_available": search["count"] > 0,
                "auth_required": True,
                "auth_configured": authed,
                "required_env_vars": ["EARTHDATA_TOKEN (or EARTHDATA_USERNAME + EARTHDATA_PASSWORD)"],
                "coverage": "Global 60S-60N (0.1 deg ~10 km daily, 2000-present)",
                "variable": "precipitation (mm/day)",
                "note": (
                    "Authenticated for download."
                    if authed
                    else "CMR metadata reachable; granule download requires NASA Earthdata credentials."
                ),
            }
        except Exception as exc:
            return {
                "source": self.source_name,
                "url": self.source_url,
                "available": False,
                "auth_required": True,
                "auth_configured": authed,
                "error": str(exc),
            }
