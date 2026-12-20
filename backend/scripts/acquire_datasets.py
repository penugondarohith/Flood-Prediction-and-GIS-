"""Probe and record availability of all configured online & local environmental data sources."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import ensure_project_directories
from database.db import init_db
from services.acquisition_service import AcquisitionService


def main() -> None:
    ensure_project_directories()
    init_db()
    summary = AcquisitionService().check_all_sources(persist=True)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
