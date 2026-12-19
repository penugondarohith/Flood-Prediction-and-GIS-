"""Phase 7 services: Satellite Monitoring, Flood Extent, Data Fusion, Impact Assessment, Decision Support, and Pipeline Status."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import requests

from config import PROCESSED_DATA_DIR, RAW_DATA_DIR
from database.db import get_alerts, get_prediction_history
from services.geo_service import get_analytics_data, get_dashboard_stats
from services.model_service import get_model_metadata
from services.phase6_service import fetch_weather, get_historical_floods

COPERNICUS_STAC_URL = "https://catalogue.dataspace.copernicus.eu/stac/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"

_PIPELINE_STATE: dict[str, Any] = {
    "status": "idle",
    "last_run": None,
    "last_message": "Manual pipeline ready. Satellite imagery is periodic, not continuous real-time.",
}


def check_satellite_availability(lat: float = 26.1445, lon: float = 91.7362) -> tuple[dict[str, Any], int]:
    """Query Copernicus Data Space STAC API for Sentinel-1 SAR imagery availability."""
    bbox = [lon - 0.25, lat - 0.25, lon + 0.25, lat + 0.25]
    payload = {
        "collections": ["SENTINEL-1"],
        "bbox": bbox,
        "limit": 5,
    }
    try:
        resp = requests.post(COPERNICUS_STAC_URL, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        features = data.get("features") or []
        images = [
            {
                "id": f.get("id"),
                "datetime": (f.get("properties") or {}).get("datetime"),
                "platform": (f.get("properties") or {}).get("platform", "Sentinel-1"),
                "instrument": "SAR (C-band)",
            }
            for f in features
        ]
        return {
            "available": len(images) > 0,
            "source": "Copernicus Data Space STAC (Sentinel-1 SAR)",
            "note": "Periodic satellite observations; not continuous real-time monitoring.",
            "count": len(images),
            "images": images,
        }, 200
    except requests.RequestException as exc:
        return {
            "available": False,
            "source": "Copernicus Data Space STAC (Sentinel-1 SAR)",
            "error": f"Satellite catalogue unavailable: {exc}",
            "images": [],
        }, 502


def get_flood_extent() -> dict[str, Any]:
    """Load verified satellite-derived flood extent GeoJSON if available."""
    extent_path = PROCESSED_DATA_DIR / "flood_extent.geojson"
    if not extent_path.exists():
        return {
            "available": False,
            "type": "FeatureCollection",
            "features": [],
            "estimated_area_sq_km": None,
            "message": "No verified satellite-derived flood_extent.geojson found. Model predictions are not presented as confirmed flood observations.",
        }
    try:
        data = json.loads(extent_path.read_text(encoding="utf-8"))
        return {
            "available": True,
            "source_file": extent_path.name,
            "type": data.get("type", "FeatureCollection"),
            "features": data.get("features", []),
            "estimated_area_sq_km": data.get("estimated_area_sq_km"),
        }
    except (json.JSONDecodeError, OSError) as exc:
        return {
            "available": False,
            "type": "FeatureCollection",
            "features": [],
            "message": f"Failed to read flood_extent.geojson: {exc}",
        }


def get_environmental_fusion_status(lat: float = 26.1445, lon: float = 91.7362) -> dict[str, Any]:
    """Summarize multi-source environmental data availability and alignment status."""
    weather, _ = fetch_weather(lat, lon)
    raw_sources = {
        "nasa_power": (RAW_DATA_DIR / "rainfall").exists() and any((RAW_DATA_DIR / "rainfall").glob("*.csv")),
        "hydrorivers": (RAW_DATA_DIR / "rivers").exists() and any((RAW_DATA_DIR / "rivers").iterdir()),
        "worldcover": (RAW_DATA_DIR / "worldcover").exists(),
        "flood_inventory": (RAW_DATA_DIR / "flood_inventory").exists() and any((RAW_DATA_DIR / "flood_inventory").glob("*.csv")),
        "district_boundaries": ((RAW_DATA_DIR / "boundaries").exists() and any((RAW_DATA_DIR / "boundaries").glob("*.GeoJSON"))) or any((RAW_DATA_DIR / "boundaries").glob("*.shp")),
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
    """Assemble a structured decision-support report from verified system data only."""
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
    raw_files = [
        path for path in RAW_DATA_DIR.rglob("*")
        if path.is_file()
        and path.name != ".gitkeep"
        and not any(part.startswith(".") for part in path.relative_to(RAW_DATA_DIR).parts)
    ]
    project_root = RAW_DATA_DIR.parents[2]
    known_project_sources = (
        "India_Flood_Inventory_v3.csv",
        "District_FloodedArea.csv",
        "District_FloodImpact.csv",
        "POWER_Regional_Daily_20250101_20251231.csv",
    )
    raw_files.extend(
        project_root / name for name in known_project_sources
        if (project_root / name).is_file()
    )
    processed_files = sorted(
        path.name for path in PROCESSED_DATA_DIR.iterdir()
        if path.is_file()
    ) if PROCESSED_DATA_DIR.exists() else []

    from services.model_service import find_trained_model_path
    model_path = find_trained_model_path()
    checks = {
        "raw_source_files": len(raw_files),
        "processed_files": processed_files,
        "trained_model_available": model_path is not None,
        "model_file": model_path.name if model_path else None,
    }
    if not raw_files:
        status = "blocked"
        message = "No approved source datasets are present in backend/data/raw/."
    elif model_path is None:
        status = "blocked"
        message = "Source data exists, but no trained Phase 3 model is available."
    else:
        status = "ready"
        message = "Required model and source availability checks passed."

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
