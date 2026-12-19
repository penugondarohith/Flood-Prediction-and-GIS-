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
    inspections = summary.get("inspections", [])
    inspection_files = " ".join(str(item.get("file", "")).lower() for item in inspections)
    availability = {
        "discovered_dataset_files": inspections,
        "expected_sources": [
            "India Flood Inventory",
            "NASA POWER precipitation",
            "Copernicus DEM",
            "HydroRIVERS",
            "ESA WorldCover",
        ],
        "raw_record_count": summary.get("raw_record_count", 0),
        "missing_or_unavailable_sources": [
            source for source, available in (
                ("India Flood Inventory", "india_flood_inventory" in inspection_files),
                ("NASA POWER precipitation", "power" in inspection_files),
                ("Copernicus DEM", any(token in inspection_files for token in ("dem", "elevation"))),
                ("HydroRIVERS", any(token in inspection_files for token in ("river", "hydro"))),
                ("ESA WorldCover", any(token in inspection_files for token in ("worldcover", "lulc"))),
            ) if not available
        ],
        "missing_integration_requirements": {
            "valid_coordinates": summary.get("coordinate_validation", {}).get("status") != "available",
            "explicit_binary_target": not summary.get("target", {}).get("available", False),
            "trained_model_artifact": not (BACKEND_DIR / "models" / "best_model.pkl").exists(),
        },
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
