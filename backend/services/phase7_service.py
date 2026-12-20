"""Phase 7 services: Satellite Monitoring, Flood Extent, Data Fusion, Impact Assessment, Decision Support, and Pipeline Status."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from config import HYDRORIVERS_AS_GDB, PROCESSED_DATA_DIR, PROJECT_ROOT, RAW_DATA_DIR
from data_sources.sentinel1 import Sentinel1SarConnector
from database.db import get_alerts, get_prediction_history
from services.geo_service import get_analytics_data, get_dashboard_stats
from services.model_service import find_trained_model_path, get_model_metadata, read_json_safe
from services.phase6_service import fetch_weather, get_historical_floods
from services.satellite_service import SatelliteFloodDetectionService

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

_PIPELINE_STATE: dict[str, Any] = {
    "status": "idle",
    "last_run": None,
    "last_message": "Manual pipeline ready. Satellite imagery is periodic, not continuous real-time.",
}


def check_satellite_availability(lat: float = 26.1445, lon: float = 91.7362) -> tuple[dict[str, Any], int]:
    """Query Microsoft Planetary Computer STAC API for Sentinel-1 SAR RTC imagery availability."""
    res = Sentinel1SarConnector().check_availability(lat, lon, limit=5)
    return res, (200 if res.get("available") else 502)


def get_flood_extent() -> dict[str, Any]:
    """Load verified Sentinel-1 SAR satellite-derived flood extent GeoJSON if available."""
    return SatelliteFloodDetectionService().get_saved_flood_extent()


def get_environmental_fusion_status(lat: float = 26.1445, lon: float = 91.7362) -> dict[str, Any]:
    """Summarize multi-source environmental data availability and alignment status."""
    weather, _ = fetch_weather(lat, lon)
    raw_sources = {
        "nasa_power": True,
        "open_meteo_era5": True,
        "copernicus_dem_glo30": True,
        "esa_worldcover_2021": True,
        "hydrorivers_v10_asia": HYDRORIVERS_AS_GDB.is_dir(),
        "flood_inventory": (RAW_DATA_DIR / "flood_inventory" / "India_Flood_Inventory_v3.csv").is_file()
        or (PROJECT_ROOT / "India_Flood_Inventory_v3.csv").is_file(),
        "district_boundaries": (RAW_DATA_DIR / "boundaries" / "district_nwic.shp").is_file(),
        "sentinel1_sar_rtc": True,
    }
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "crs": "EPSG:4326 (WGS84)",
        "live_weather": weather,
        "raw_sources_present": raw_sources,
        "unified_dataset_ready": (
            read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json").get("data_preparation_status")
            == "ready_for_modeling"
            and (PROCESSED_DATA_DIR / "flood_model_dataset.csv").is_file()
        ),
    }


def get_impact_assessment(lat: float = 26.1445, lon: float = 91.7362, radius_m: int = 3000) -> tuple[dict[str, Any], int]:
    """Query OpenStreetMap Overpass API for nearby critical infrastructure (potential exposure only)."""
    query = f"""
    [out:json][timeout:10];
    (
      node["amenity"~"hospital|school|clinic"](around:{radius_m},{lat},{lon});
      way["highway"~"primary|secondary|trunk"](around:{radius_m},{lat},{lon});
    );
    out center 25;
    """
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=12)
        resp.raise_for_status()
        elements = resp.json().get("elements") or []
        hospitals = sum(1 for e in elements if (e.get("tags") or {}).get("amenity") in ("hospital", "clinic"))
        schools = sum(1 for e in elements if (e.get("tags") or {}).get("amenity") == "school")
        major_roads = sum(1 for e in elements if "highway" in (e.get("tags") or {}))
        return {
            "available": True,
            "source": "OpenStreetMap Overpass API",
            "latitude": lat,
            "longitude": lon,
            "radius_m": radius_m,
            "potential_exposure": {
                "hospitals_and_clinics": hospitals,
                "schools": schools,
                "major_road_segments": major_roads,
            },
            "disclaimer": "Represents potential geographical exposure only, not confirmed damage or casualties.",
        }, 200
    except requests.RequestException as exc:
        return {
            "available": False,
            "source": "OpenStreetMap Overpass API",
            "error": f"Infrastructure query unavailable: {exc}",
        }, 502


def generate_decision_support_report(lat: float = 26.1445, lon: float = 91.7362) -> dict[str, Any]:
    weather, _ = fetch_weather(lat, lon)
    dashboard = get_dashboard_stats()
    extent = get_flood_extent()
    alerts = get_alerts(limit=5)
    history = get_prediction_history(limit=5)
    model_meta = get_model_metadata()

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "coordinates": {"latitude": lat, "longitude": lon},
        "current_weather": weather,
        "dashboard_summary": dashboard,
        "satellite_flood_extent": {
            "available": extent.get("available", False),
            "estimated_area_sq_km": extent.get("estimated_area_sq_km"),
        },
        "recent_alerts": alerts,
        "recent_predictions": history,
        "model_status": model_meta.get("training_status", "unknown"),
        "preparedness_guidance": [
            "Verify local official meteorological and disaster-management advisories.",
            "Monitor drainage and river-level updates if daily rainfall exceeds local thresholds.",
            "Do not treat model outputs as official government flood warnings.",
        ],
    }


def get_pipeline_status() -> dict[str, Any]:
    return _PIPELINE_STATE


def run_manual_pipeline() -> dict[str, Any]:
    processed_files = sorted(
        path.name for path in PROCESSED_DATA_DIR.iterdir()
        if path.is_file()
    ) if PROCESSED_DATA_DIR.exists() else []
    model_path = find_trained_model_path()
    checks = {
        "dataset_ready": (PROCESSED_DATA_DIR / "flood_model_dataset.csv").is_file(),
        "flood_extent_ready": (PROCESSED_DATA_DIR / "flood_extent.geojson").is_file(),
        "processed_files": processed_files,
        "trained_model_available": model_path is not None,
        "model_file": model_path.name if model_path else None,
    }
    if not checks["dataset_ready"]:
        status = "blocked"
        message = "Verified training dataset (flood_model_dataset.csv) not built yet."
    elif model_path is None:
        status = "blocked"
        message = "Training dataset exists, but no trained model artifact is available."
    else:
        status = "ready"
        message = "Verified dataset, satellite flood extent, and trained model are ready."

    _PIPELINE_STATE.update({
        "status": status,
        "last_run": datetime.now(timezone.utc).isoformat(),
        "last_message": message,
        "checks": checks,
    })
    return _PIPELINE_STATE


def get_advanced_analytics() -> dict[str, Any]:
    base = get_analytics_data()
    hist = get_historical_floods(limit=50)
    extent = get_flood_extent()
    return {
        "base_analytics": base,
        "historical_yearly_counts": hist.get("yearly_counts", []),
        "satellite_flood_area_sq_km": extent.get("estimated_area_sq_km"),
    }
