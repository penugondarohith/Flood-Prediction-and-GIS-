"""Command-line entry point for the complete Phase 2 preprocessing run."""

from pathlib import Path
import json

from .preprocessing import run_preprocessing
from .eda import generate_eda


BACKEND_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BACKEND_DIR / "data" / "raw"
PROCESSED_DIR = BACKEND_DIR / "data" / "processed"
REPORT_PATH = BACKEND_DIR / "reports" / "eda_report.md"


if __name__ == "__main__":
    summary = run_preprocessing(RAW_DIR, PROCESSED_DIR, REPORT_PATH)
    availability = {
        "discovered_dataset_files": summary.get("inspections", []),
        "expected_sources": [
            "India Flood Inventory",
            "NASA POWER precipitation",
            "Copernicus DEM",
            "HydroRIVERS",
            "ESA WorldCover",
        ],
        "raw_record_count": summary.get("raw_record_count", 0),
        "missing_or_unavailable_sources": [
            "India Flood Inventory",
            "NASA POWER precipitation",
            "Copernicus DEM",
            "HydroRIVERS",
            "ESA WorldCover",
        ] if not summary.get("inspections") else [],
    }
    (BACKEND_DIR / "reports" / "dataset_availability.json").write_text(
        json.dumps(availability, indent=2, default=str), encoding="utf-8"
    )
    summary["eda"] = generate_eda(PROCESSED_DIR, BACKEND_DIR / "reports")
    REPORT_PATH.write_text(
        REPORT_PATH.read_text(encoding="utf-8")
        + "\n## EDA outputs\n\n"
        + f"- EDA status: {summary['eda']['status']}\n"
        + f"- Charts generated: {', '.join(summary['eda']['charts']) or 'None; no valid observations were available.'}\n"
        + f"- Insights: {' '.join(summary['eda']['insights'])}\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, default=str))
