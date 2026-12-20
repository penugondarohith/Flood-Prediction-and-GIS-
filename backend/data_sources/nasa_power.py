"""NASA POWER Daily API connector (PRECTOTCORR precipitation in mm/day)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from config import NASA_POWER_URL
from data_sources.http_client import DEFAULT_HTTP_CLIENT, ResilientHTTPClient

MISSING_SENTINEL = -999.0


class NasaPowerConnector:
    source_name = "nasa_power"
    source_url = NASA_POWER_URL

    def __init__(self, client: ResilientHTTPClient = DEFAULT_HTTP_CLIENT) -> None:
        self.client = client

    def fetch_daily_precipitation(
        self,
        latitude: float,
        longitude: float,
        start_date: str | date,
        end_date: str | date,
    ) -> dict[str, Any]:
        """Fetch daily PRECTOTCORR (mm/day) from NASA POWER for a WGS84 point.

        Dates may be YYYY-MM-DD, YYYYMMDD, or datetime.date objects.
        Missing values (-999) are preserved as None, never silently imputed.
        """
        s_dt = _parse_date(start_date)
        e_dt = _parse_date(end_date)
        params = {
            "parameters": "PRECTOTCORR",
            "community": "AG",
            "longitude": round(float(longitude), 4),
            "latitude": round(float(latitude), 4),
            "start": s_dt.strftime("%Y%m%d"),
            "end": e_dt.strftime("%Y%m%d"),
            "format": "JSON",
        }
        payload = self.client.get_json(self.source_url, params=params)
        series_raw = (
            payload.get("properties", {})
            .get("parameter", {})
            .get("PRECTOTCORR", {})
        )
        daily: dict[str, float | None] = {}
        for yyyymmdd, val in sorted(series_raw.items()):
            iso = f"{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}"
            try:
                num = float(val)
            except (TypeError, ValueError):
                daily[iso] = None
                continue
            daily[iso] = None if num <= MISSING_SENTINEL + 1 or num < 0 else round(num, 3)

        return {
            "source": self.source_name,
            "variable": "PRECTOTCORR",
            "unit": "mm/day",
            "spatial_resolution": "0.5 x 0.625 deg (~55 km MERRA-2 grid)",
            "latitude": round(float(latitude), 4),
            "longitude": round(float(longitude), 4),
            "start_date": s_dt.isoformat(),
            "end_date": e_dt.isoformat(),
            "daily_precipitation_mm": daily,
        }

    def fetch_rainfall_windows(
        self,
        latitude: float,
        longitude: float,
        event_date: str | date,
    ) -> dict[str, Any]:
        """Return daily, 3d, 7d, 15d, and 30d antecedent rainfall (mm) ending on event_date."""
        ev = _parse_date(event_date)
        start = ev - timedelta(days=29)
        data = self.fetch_daily_precipitation(latitude, longitude, start, ev)
        daily = data["daily_precipitation_mm"]

        def _window_sum(days: int) -> float | None:
            vals = []
            for offset in range(days):
                d = (ev - timedelta(days=offset)).isoformat()
                v = daily.get(d)
                if v is None:
                    return None
                vals.append(v)
            return round(sum(vals), 3)

        return {
            "source": self.source_name,
            "variable": "PRECTOTCORR",
            "unit": "mm",
            "event_date": ev.isoformat(),
            "rainfall": daily.get(ev.isoformat()),
            "rainfall_3d": _window_sum(3),
            "rainfall_7d": _window_sum(7),
            "rainfall_15d": _window_sum(15),
            "rainfall_30d": _window_sum(30),
            "historical_rainfall": _window_sum(30),
            "spatial_resolution": data["spatial_resolution"],
        }

    def check_status(self) -> dict[str, Any]:
        try:
            sample = self.fetch_daily_precipitation(26.14, 91.74, "2023-07-01", "2023-07-02")
            ok = len(sample["daily_precipitation_mm"]) > 0
            return {
                "source": self.source_name,
                "url": self.source_url,
                "available": ok,
                "auth_required": False,
                "coverage": "Global (1981-present, ~0.5x0.625 deg daily)",
                "variable": "PRECTOTCORR (mm/day)",
                "license": "Public Domain (NASA POWER)",
            }
        except Exception as exc:
            return {
                "source": self.source_name,
                "url": self.source_url,
                "available": False,
                "auth_required": False,
                "error": str(exc),
            }


def _parse_date(val: str | date) -> date:
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        return val.date()
    s = str(val).strip()
    if len(s) == 8 and s.isdigit():
        return datetime.strptime(s, "%Y%m%d").date()
    return datetime.fromisoformat(s[:10]).date()
