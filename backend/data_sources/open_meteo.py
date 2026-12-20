"""Open-Meteo ERA5 Historical Archive & Forecast rainfall connector (public, no auth)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from config import OPEN_METEO_ARCHIVE_URL, OPEN_METEO_FORECAST_URL
from data_sources.http_client import DEFAULT_HTTP_CLIENT, ResilientHTTPClient


class OpenMeteoRainfallConnector:
    source_name = "open_meteo_era5"
    archive_url = OPEN_METEO_ARCHIVE_URL
    forecast_url = OPEN_METEO_FORECAST_URL

    def __init__(self, client: ResilientHTTPClient = DEFAULT_HTTP_CLIENT) -> None:
        self.client = client

    def fetch_historical_windows(
        self,
        latitude: float,
        longitude: float,
        event_date: str | date,
    ) -> dict[str, Any]:
        ev = _parse_date(event_date)
        start = ev - timedelta(days=29)
        params = {
            "latitude": round(float(latitude), 4),
            "longitude": round(float(longitude), 4),
            "start_date": start.isoformat(),
            "end_date": ev.isoformat(),
            "daily": "precipitation_sum,rain_sum",
            "timezone": "UTC",
        }
        payload = self.client.get_json(self.archive_url, params=params)
        daily_block = payload.get("daily") or {}
        times = daily_block.get("time") or []
        precip = daily_block.get("precipitation_sum") or []
        by_date = {t: (float(p) if p is not None else None) for t, p in zip(times, precip)}

        def _sum_days(days: int) -> float | None:
            vals = []
            for i in range(days):
                v = by_date.get((ev - timedelta(days=i)).isoformat())
                if v is None:
                    return None
                vals.append(v)
            return round(sum(vals), 3)

        return {
            "source": self.source_name,
            "variable": "precipitation_sum (ERA5-Land reanalysis)",
            "unit": "mm",
            "spatial_resolution": "~0.1 deg (~9-11 km ERA5-Land)",
            "event_date": ev.isoformat(),
            "rainfall": round(by_date[ev.isoformat()], 3) if by_date.get(ev.isoformat()) is not None else None,
            "rainfall_3d": _sum_days(3),
            "rainfall_7d": _sum_days(7),
            "rainfall_15d": _sum_days(15),
            "rainfall_30d": _sum_days(30),
            "historical_rainfall": _sum_days(30),
        }

    def fetch_forecast_rainfall(
        self,
        latitude: float,
        longitude: float,
        forecast_days: int = 7,
    ) -> dict[str, Any]:
        params = {
            "latitude": round(float(latitude), 4),
            "longitude": round(float(longitude), 4),
            "daily": "precipitation_sum,rain_sum,precipitation_probability_max",
            "past_days": 30,
            "forecast_days": min(max(forecast_days, 1), 16),
            "timezone": "Asia/Kolkata",
        }
        payload = self.client.get_json(self.forecast_url, params=params, use_cache=False)
        daily = payload.get("daily") or {}
        times = daily.get("time") or []
        precip = daily.get("precipitation_sum") or []
        return {
            "source": "open_meteo_forecast",
            "unit": "mm",
            "horizon_days": min(max(forecast_days, 1), 16),
            "dates": times,
            "daily_precipitation_mm": precip,
            "daily_probability_max": daily.get("precipitation_probability_max") or [],
        }

    def check_status(self) -> dict[str, Any]:
        try:
            sample = self.fetch_historical_windows(26.14, 91.74, "2023-07-01")
            return {
                "source": self.source_name,
                "url": self.archive_url,
                "available": sample["rainfall"] is not None,
                "auth_required": False,
                "coverage": "Global (1940-present, ERA5-Land ~9-11 km daily)",
                "variable": "precipitation_sum (mm)",
                "license": "CC-BY 4.0 (Open-Meteo / Copernicus ERA5)",
            }
        except Exception as exc:
            return {
                "source": self.source_name,
                "url": self.archive_url,
                "available": False,
                "auth_required": False,
                "error": str(exc),
            }


def _parse_date(val: str | date) -> date:
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        return val.date()
    return datetime.fromisoformat(str(val).strip()[:10]).date()
