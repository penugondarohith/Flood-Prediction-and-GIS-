"""Phase 8 services: Disaster Response Dashboard, Situation Summary, and Evacuation Route Planning."""

from datetime import datetime, timezone
import math
from typing import Any

import requests

from database.db import get_alerts, list_resources, list_shelters
from services.geo_service import get_dashboard_stats
from services.phase6_service import fetch_weather
from services.phase7_service import get_flood_extent, get_impact_assessment

OSRM_ROUTE_URL = "https://router.project-osrm.org/route/v1/driving"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def get_response_dashboard(lat: float = 26.1445, lon: float = 91.7362) -> dict[str, Any]:
    stats = get_dashboard_stats()
    alerts = get_alerts(limit=10)
    shelters = list_shelters()
    resources = list_resources()
    weather, _ = fetch_weather(lat, lon)
    extent = get_flood_extent()

    return {
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "flood_risk_summary": stats,
        "active_unacknowledged_alerts": sum(1 for a in alerts if not a.get("acknowledged")),
        "total_shelters": len(shelters),
        "total_resources": len(resources),
        "weather": weather,
        "satellite_flood_extent_available": extent.get("available", False),
    }


def get_situation_summary(lat: float = 26.1445, lon: float = 91.7362) -> dict[str, Any]:
    weather, _ = fetch_weather(lat, lon)
    impact, _ = get_impact_assessment(lat, lon)
    alerts = get_alerts(limit=5)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "coordinates": {"latitude": lat, "longitude": lon},
        "weather_observation": weather,
        "infrastructure_exposure": impact,
        "active_alerts": alerts,
        "checklist": [
            "Review active decision-support alerts and local official advisories.",
            "Verify shelter capacity and resource availability before dispatching.",
            "Confirm road passability using local authorities before evacuation.",
        ],
        "disclaimer": "AI-assisted summary over verified application data; not an official government emergency instruction.",
    }


def plan_evacuation_route(
    start_lat: float, start_lon: float, end_lat: float, end_lon: float
) -> tuple[dict[str, Any], int]:
    """Compute driving route using OSRM public API with spatial safety disclaimer."""
    url = f"{OSRM_ROUTE_URL}/{start_lon},{start_lat};{end_lon},{end_lat}"
    try:
        resp = requests.get(
            url,
            params={"overview": "full", "geometries": "geojson", "alternatives": "true"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        straight_km = haversine_km(start_lat, start_lon, end_lat, end_lon)
        return {
            "available": False,
            "straight_line_distance_km": straight_km,
            "error": f"OSRM routing service unavailable: {exc}",
        }, 502

    routes = data.get("routes") or []
    if not routes:
        return {"available": False, "error": "No route found between coordinates."}, 404

    formatted = [
        {
            "distance_km": round(r["distance"] / 1000.0, 2),
            "duration_min": round(r["duration"] / 60.0, 1),
            "geometry": r.get("geometry"),
        }
        for r in routes
    ]
    return {
        "available": True,
        "source": "OSRM (OpenStreetMap)",
        "primary_route": formatted[0],
        "alternatives": formatted[1:],
        "safety_warning": "Route safety cannot be guaranteed solely from point predictions; verify road passability with local authorities.",
    }, 200
