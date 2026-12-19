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
    raw_files = [
        path for path in RAW_DIR.rglob("*")
        if path.is_file()
        and not any(part.startswith(".") for part in path.relative_to(RAW_DIR).parts)
    ] if RAW_DIR.exists() else []
    inspection_files = " ".join(str(item.get("file", "")).lower() for item in inspections)
    raw_relative_paths = [path.relative_to(RAW_DIR).as_posix() for path in raw_files]
    source_files = inspection_files + " " + " ".join(path.lower() for path in raw_relative_paths)
    target_classes = set(summary.get("target", {}).get("distribution", {}).keys())
    verified_binary_target = summary.get("target", {}).get("available", False) and target_classes == {"0", "1"}
    model_dataset_path = PROCESSED_DIR / "flood_model_dataset.csv"
    training_status = "not_run" if summary.get("status") == "ready_for_modeling" else (
        "dataset_unavailable" if summary.get("status") == "dataset_unavailable" else "blocked"
    )
    availability = {
        "preprocessing_status": summary.get("status", "not_run"),
        "processing_notes": summary.get("processing_notes", []),
        "discovered_dataset_files": inspections,
        "incomplete_download_files": [
            relative_path for path, relative_path in zip(raw_files, raw_relative_paths)
            if path.name.lower().endswith(".crdownload")
        ],
        "expected_sources": [
            "India Flood Inventory",
            "NASA POWER precipitation",
            "Copernicus DEM",
            "HydroRIVERS",
            "ESA WorldCover",
        ],
        "raw_record_count": summary.get("raw_record_count", 0),
        "sources": {
            "flood_inventory": {
                "files": [
                    item.get("file") for item in inspections
                    if any(token in str(item.get("file", "")).lower() for token in ("inventory", "flood"))
                ],
                "valid_coordinates": summary.get("coordinate_validation", {}).get("status") == "available",
                "binary_flood_target": verified_binary_target,
            },
            "nasa_power_rainfall": {
                "files": [item.get("file") for item in inspections if "power" in str(item.get("file", "")).lower()],
                "prectotcorr_available": any(
                    "prectotcorr" in [str(column).lower() for column in item.get("column_names", [])]
                    for item in inspections
                ),
                "matched_to_observations": "rainfall" in summary.get("available_features", []),
            },
            "copernicus_dem": {
                "files": [
                    relative_path for path, relative_path in zip(raw_files, raw_relative_paths)
                    if "dem" in relative_path.lower() or "copernicus" in relative_path.lower()
                ],
                "elevation_sampled": "elevation" in summary.get("available_features", []),
                "slope_derived": "slope" in summary.get("available_features", []),
            },
            "hydrorivers": {
                "files": [
                    relative_path for path, relative_path in zip(raw_files, raw_relative_paths)
                    if "hydrorivers" in relative_path.lower() or "river" in relative_path.lower()
                ],
                "river_distance_computed": "river_distance" in summary.get("available_features", []),
            },
            "esa_worldcover": {
                "files": [
                    relative_path for path, relative_path in zip(raw_files, raw_relative_paths)
                    if "worldcover" in relative_path.lower() or "lulc" in relative_path.lower()
                ],
                "land_cover_sampled": "land_cover" in summary.get("available_features", []),
            },
        },
        "missing_or_unavailable_sources": [
            source for source, available in (
                ("India Flood Inventory", "india_flood_inventory" in source_files or "flood_inventory" in source_files),
                ("NASA POWER precipitation", "power" in source_files),
                ("Copernicus DEM", any(token in source_files for token in ("dem", "elevation"))),
                ("HydroRIVERS", any(token in source_files for token in ("river", "hydro"))),
                ("ESA WorldCover", any(token in source_files for token in ("worldcover", "lulc"))),
            ) if not available
        ],
        "missing_integration_requirements": {
            "valid_coordinates": summary.get("coordinate_validation", {}).get("status") != "available",
            "explicit_binary_target_with_both_classes": not verified_binary_target,
            "model_ready_dataset": summary.get("status") != "ready_for_modeling" or not model_dataset_path.exists(),
            "trained_model_artifact": training_status != "trained",
        },
    }
    (BACKEND_DIR / "reports" / "dataset_availability.json").write_text(
        json.dumps(availability, indent=2, default=str), encoding="utf-8"
    )
    (BACKEND_DIR / "models" / "model_training_status.json").write_text(
        json.dumps({
            "training_status": training_status,
            "reason": (
                "Preprocessing completed; model training has not been run on this dataset."
                if training_status == "not_run"
                else "Preprocessing did not produce validated model-ready data: "
                + "; ".join(summary.get("warnings", []))
            ),
            "missing_requirements": [] if training_status == "not_run" else summary.get("warnings", []),
            "dataset_source": summary.get("source_file"),
        }, indent=2),
        encoding="utf-8",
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
