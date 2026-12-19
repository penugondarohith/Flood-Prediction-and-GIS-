"""Central project configuration for the Phase 1 backend."""

from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
EXTERNAL_DATA_DIR = DATA_DIR / "external"
MODELS_DIR = BACKEND_DIR / "models"
NOTEBOOKS_DIR = BACKEND_DIR / "notebooks"

API_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
API_PORT = int(os.getenv("FLASK_PORT", "5000"))
API_DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")


def ensure_project_directories() -> None:
    """Create empty runtime directories without touching source datasets."""
    for directory in (RAW_DATA_DIR, PROCESSED_DATA_DIR, EXTERNAL_DATA_DIR, MODELS_DIR, NOTEBOOKS_DIR):
        directory.mkdir(parents=True, exist_ok=True)
