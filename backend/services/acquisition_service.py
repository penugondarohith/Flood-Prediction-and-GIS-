"""Dataset acquisition orchestrator checking status, coverage, and caching metadata across all connectors."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from config import METADATA_DATA_DIR
from data_sources.copernicus_dem import CopernicusDemConnector
from data_sources.esa_worldcover import EsaWorldCoverConnector
from data_sources.historical_floods import HistoricalFloodConnector
from data_sources.hydrorivers import HydroRiversConnector
from data_sources.nasa_gpm import NasaGpmImergConnector
from data_sources.nasa_power import NasaPowerConnector
from data_sources.open_meteo import OpenMeteoRainfallConnector
from data_sources.sentinel1 import Sentinel1SarConnector
from data_sources.srtm import SrtmDemConnector
from database.repositories import DatasetAcquisitionRepository

STATUS_CACHE_FILE = METADATA_DATA_DIR / "source_status.json"


class AcquisitionService:
    def __init__(self) -> None:
        self.nasa_power = NasaPowerConnector()
        self.nasa_gpm = NasaGpmImergConnector()
        self.open_meteo = OpenMeteoRainfallConnector()
        self.sentinel1 = Sentinel1SarConnector()
        self.copernicus_dem = CopernicusDemConnector()
        self.srtm = SrtmDemConnector()
        self.worldcover = EsaWorldCoverConnector()
        self.hydrorivers = HydroRiversConnector()
        self.historical = HistoricalFloodConnector()

    def check_all_sources(self, persist: bool = True) -> dict[str, Any]:
        """Probe all configured online/local data sources and record real availability."""
        sources = {
            "nasa_power": self.nasa_power.check_status(),
            "open_meteo_era5": self.open_meteo.check_status(),
            "nasa_gpm_imerg": self.nasa_gpm.check_status(),
            "sentinel1_sar_rtc": self.sentinel1.check_status(),
            "copernicus_dem_glo30": self.copernicus_dem.check_status(),
            "srtm_terrarium_dem": self.srtm.check_status(),
            "esa_worldcover_2021": self.worldcover.check_status(),
            "hydrorivers_v10_asia": self.hydrorivers.check_status(),
            "historical_flood_inventories": self.historical.check_status(),
        }
        available_count = sum(
            1 for v in sources.values()
            if v.get("available") is True
            or (isinstance(v.get("india_flood_inventory_v3"), dict) and v["india_flood_inventory_v3"].get("available"))
        )
        summary = {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "total_sources": len(sources),
            "available_sources": available_count,
            "sources": sources,
        }
        if persist:
            METADATA_DATA_DIR.mkdir(parents=True, exist_ok=True)
            STATUS_CACHE_FILE.write_text(json.dumps(summary, indent=2), encoding="utf-8")
            for name, info in sources.items():
                ok = info.get("available")
                if ok is None and isinstance(info.get("india_flood_inventory_v3"), dict):
                    ok = info["india_flood_inventory_v3"].get("available")
                DatasetAcquisitionRepository.record(
                    source_name=name,
                    status="available" if ok else "unavailable",
                    records_fetched=int(info.get("feature_count") or info.get("sample_count") or 0),
                    coverage={"coverage": info.get("coverage")},
                    message=info.get("error") or info.get("note"),
                )
        return summary

    def get_cached_status(self) -> dict[str, Any]:
        if STATUS_CACHE_FILE.is_file():
            try:
                return json.loads(STATUS_CACHE_FILE.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass
        return {
            "checked_at": None,
            "total_sources": 9,
            "available_sources": None,
            "message": "Run POST /api/datasets/acquire to probe live online sources.",
            "sources": {},
        }
