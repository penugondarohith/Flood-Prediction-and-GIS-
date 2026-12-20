"""Centralized environment-driven configuration for the rebuilt Flood Prediction & GIS backend."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
METADATA_DATA_DIR = DATA_DIR / "metadata"
GEO_DATA_DIR = DATA_DIR / "geo"
EXTERNAL_DATA_DIR = DATA_DIR / "external"

ARTIFACTS_DIR = BACKEND_DIR / "artifacts"
MODELS_DIR = ARTIFACTS_DIR / "models"
REPORTS_DIR = ARTIFACTS_DIR / "reports"
LEGACY_MODELS_DIR = BACKEND_DIR / "models"
LEGACY_REPORTS_DIR = BACKEND_DIR / "reports"
NOTEBOOKS_DIR = BACKEND_DIR / "notebooks"

DATABASE_DIR = BACKEND_DIR / "database"
DEFAULT_SQLITE_PATH = DATABASE_DIR / "predictions.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}")

# Normalize Render postgres:// URLs for SQLAlchemy compatibility.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

IS_POSTGRES = DATABASE_URL.startswith("postgresql://")

# Optional persistent storage root (e.g., Render Disk mount /var/data)
PERSISTENT_DATA_ROOT = os.getenv("PERSISTENT_DATA_ROOT")
if PERSISTENT_DATA_ROOT:
    _root = Path(PERSISTENT_DATA_ROOT)
    DATA_DIR = _root / "data"
    RAW_DATA_DIR = DATA_DIR / "raw"
    PROCESSED_DATA_DIR = DATA_DIR / "processed"
    METADATA_DATA_DIR = DATA_DIR / "metadata"
    GEO_DATA_DIR = DATA_DIR / "geo"
    ARTIFACTS_DIR = _root / "artifacts"
    MODELS_DIR = ARTIFACTS_DIR / "models"
    REPORTS_DIR = ARTIFACTS_DIR / "reports"

# API & CORS settings
API_HOST = os.getenv("FLASK_HOST", "0.0.0.0" if os.getenv("PORT") else "127.0.0.1")
API_PORT = int(os.getenv("PORT") or os.getenv("FLASK_PORT", "5000"))
API_DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
FRONTEND_ORIGIN = os.getenv(
    "FRONTEND_ORIGIN",
    "https://flood-prediction-and-gis.vercel.app",
)

# Public geospatial endpoints
NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
PLANETARY_COMPUTER_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
PLANETARY_COMPUTER_SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token"
COPERNICUS_STAC_URL = "https://catalogue.dataspace.copernicus.eu/stac"
COPERNICUS_DEM_S3_BASE = "https://copernicus-dem-30m.s3.amazonaws.com"
ESA_WORLDCOVER_S3_BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"
AWS_TERRARIUM_BASE = "https://s3.amazonaws.com/elevation-tiles-prod/geotiff"
DFO_ARCHIVE_URL = "https://floodobservatory.colorado.edu/Version3/FloodArchive.xlsx"
GFD_INFO_URL = "https://global-flood-database.cloudtostreet.ai/"

# Optional authenticated source configuration (never hardcoded)
EARTHDATA_TOKEN = os.getenv("EARTHDATA_TOKEN", "")
EARTHDATA_USERNAME = os.getenv("EARTHDATA_USERNAME", "")
EARTHDATA_PASSWORD = os.getenv("EARTHDATA_PASSWORD", "")
COPERNICUS_CLIENT_ID = os.getenv("COPERNICUS_CLIENT_ID", "")
COPERNICUS_CLIENT_SECRET = os.getenv("COPERNICUS_CLIENT_SECRET", "")
GEE_PROJECT_ID = os.getenv("GEE_PROJECT_ID", "")

# HTTP client defaults
HTTP_TIMEOUT_SECONDS = int(os.getenv("HTTP_TIMEOUT_SECONDS", "25"))
HTTP_MAX_RETRIES = int(os.getenv("HTTP_MAX_RETRIES", "3"))
DATA_CACHE_TTL_HOURS = int(os.getenv("DATA_CACHE_TTL_HOURS", "24"))
WEATHER_SCHEDULER_ENABLED = os.getenv("WEATHER_SCHEDULER_ENABLED", "true").lower() == "true"

# Reference boundaries (preserved from existing project)
INDIA_BOUNDARY_PATH = (
    BACKEND_DIR / "flood_prediction" / "data" / "boundaries" / "india_boundary.geojson"
)
DISTRICT_SHP_PATH = RAW_DATA_DIR / "boundaries" / "district_nwic.shp"
DISTRICT_GEOJSON_PATH = RAW_DATA_DIR / "boundaries" / "district_nwic.GeoJSON"
HYDRORIVERS_AS_GDB = RAW_DATA_DIR / "HydroRIVERS_v10_as.gdb"


def ensure_project_directories() -> None:
    """Create required runtime directories without modifying source datasets."""
    for directory in (
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        METADATA_DATA_DIR,
        GEO_DATA_DIR,
        EXTERNAL_DATA_DIR,
        MODELS_DIR,
        REPORTS_DIR,
        LEGACY_MODELS_DIR,
        LEGACY_REPORTS_DIR,
        DATABASE_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
