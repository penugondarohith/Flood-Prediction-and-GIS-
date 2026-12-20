"""Historical flood event connectors: India Flood Inventory v3 (local verified IMD), DFO, and Global Flood Database."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from config import DFO_ARCHIVE_URL, DISTRICT_SHP_PATH, GFD_INFO_URL, PROJECT_ROOT, RAW_DATA_DIR
from data_sources.http_client import DEFAULT_HTTP_CLIENT, ResilientHTTPClient

LOGGER = logging.getLogger(__name__)


def find_ifi_csv() -> Path | None:
    candidates = [
        RAW_DATA_DIR / "flood_inventory" / "India_Flood_Inventory_v3.csv",
        RAW_DATA_DIR / "India_Flood_Inventory_v3.csv",
        PROJECT_ROOT / "India_Flood_Inventory_v3.csv",
    ]
    return next((p for p in candidates if p.is_file() and p.stat().st_size > 1000), None)


def find_district_flooded_area_csv() -> Path | None:
    candidates = [
        RAW_DATA_DIR / "flood_inventory" / "District_FloodedArea.csv",
        RAW_DATA_DIR / "District_FloodedArea.csv",
        PROJECT_ROOT / "District_FloodedArea.csv",
    ]
    return next((p for p in candidates if p.is_file() and p.stat().st_size > 100), None)


class HistoricalFloodConnector:
    source_name = "historical_flood_inventories"

    def __init__(self, client: ResilientHTTPClient = DEFAULT_HTTP_CLIENT) -> None:
        self.client = client

    def load_india_flood_inventory(self, include_district_centroids: bool = False) -> pd.DataFrame:
        """Load India Flood Inventory v3 (IMD, 1967-2023) with standardized schema.

        Note: The source CSV leaves point Latitude/Longitude empty. When
        include_district_centroids=True, records are joined to Survey of India
        district polygons to attach district centroid coordinates with explicit
        spatial_resolution='district_centroid'.
        """
        csv_path = find_ifi_csv()
        if csv_path is None:
            return pd.DataFrame()
        df = pd.read_csv(csv_path, low_memory=False)
        df["event_id"] = df.get("UEI", pd.Series(dtype=str)).astype(str)
        df["start_date"] = pd.to_datetime(df.get("Start Date"), dayfirst=True, errors="coerce")
        df["end_date"] = pd.to_datetime(df.get("End Date"), dayfirst=True, errors="coerce")
        df["state"] = df.get("State", pd.Series(dtype=str)).fillna("").astype(str).str.strip()
        df["districts"] = df.get("Districts", pd.Series(dtype=str)).fillna("").astype(str).str.strip()
        df["latitude"] = pd.to_numeric(df.get("Latitude"), errors="coerce")
        df["longitude"] = pd.to_numeric(df.get("Longitude"), errors="coerce")
        df["flood_status"] = 1  # Explicitly documented historical IMD flood events ONLY
        df["data_source"] = "India_Flood_Inventory_v3 (IMD)"
        df["source_url"] = "https://github.com/penugondarohith/Flood-Prediction-and-GIS-"
        df["observation_confidence"] = "verified_historical_event"
        df["spatial_resolution"] = "point_missing_in_source"

        if include_district_centroids and DISTRICT_SHP_PATH.is_file():
            districts = gpd.read_file(DISTRICT_SHP_PATH).to_crs("EPSG:4326")
            centroids = districts.geometry.to_crs("EPSG:7755").centroid.to_crs("EPSG:4326")
            districts["centroid_lat"] = centroids.y
            districts["centroid_lon"] = centroids.x
            districts["_key"] = districts["district"].astype(str).str.lower().str.strip()
            lookup = (
                districts.drop_duplicates("_key")
                .set_index("_key")[["centroid_lat", "centroid_lon", "state_name"]]
                .to_dict(orient="index")
            )
            matched_lat, matched_lon, matched_res = [], [], []
            for _, row in df.iterrows():
                lat, lon = row["latitude"], row["longitude"]
                if pd.notna(lat) and pd.notna(lon):
                    matched_lat.append(float(lat))
                    matched_lon.append(float(lon))
                    matched_res.append("point")
                    continue
                first_dist = row["districts"].split(",")[0].strip().lower()
                hit = lookup.get(first_dist)
                if hit:
                    matched_lat.append(float(hit["centroid_lat"]))
                    matched_lon.append(float(hit["centroid_lon"]))
                    matched_res.append("district_centroid")
                else:
                    matched_lat.append(None)
                    matched_lon.append(None)
                    matched_res.append("unresolved")
            df["latitude"] = matched_lat
            df["longitude"] = matched_lon
            df["spatial_resolution"] = matched_res

        return df

    def check_dfo_status(self) -> dict[str, Any]:
        ok, status_code, err = self.client.head_status(DFO_ARCHIVE_URL)
        return {
            "source": "dartmouth_flood_observatory",
            "url": DFO_ARCHIVE_URL,
            "available": ok,
            "http_status": status_code,
            "auth_required": False,
            "coverage": "Global major flood events (1985-present)",
            "error": err,
        }

    def check_gfd_status(self) -> dict[str, Any]:
        ok, status_code, err = self.client.head_status(GFD_INFO_URL)
        return {
            "source": "global_flood_database",
            "url": GFD_INFO_URL,
            "available": ok,
            "http_status": status_code,
            "auth_required": False,
            "coverage": "Global satellite-observed flood events (2000-2018, MODIS 250m)",
            "note": "Public portal reachable; raster exports hosted via Earth Engine (GLOBAL_FLOOD_DB/MODIS_EVENTS/V1).",
            "error": err,
        }

    def check_status(self) -> dict[str, Any]:
        ifi_path = find_ifi_csv()
        ifi_count = 0
        date_min, date_max = None, None
        if ifi_path:
            df = self.load_india_flood_inventory(include_district_centroids=False)
            ifi_count = len(df)
            valid_dates = df["start_date"].dropna()
            if not valid_dates.empty:
                date_min = valid_dates.min().date().isoformat()
                date_max = valid_dates.max().date().isoformat()
        return {
            "source": self.source_name,
            "india_flood_inventory_v3": {
                "available": ifi_path is not None,
                "path": str(ifi_path) if ifi_path else None,
                "record_count": ifi_count,
                "date_coverage": [date_min, date_max],
                "note": "All 6,876 rows are IMD flood events (class 1 only; no non-flood labels in source CSV).",
            },
            "dartmouth_flood_observatory": self.check_dfo_status(),
            "global_flood_database": self.check_gfd_status(),
        }
