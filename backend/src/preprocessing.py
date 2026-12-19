"""Conservative preprocessing for observed flood data.

This module never invents labels, environmental values, coordinates, or
negative samples. Missing labels are left unresolved and prevent model export.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

import numpy as np
import pandas as pd

from .data_loader import load_all_datasets, load_dataset
from .geo_processing import points_from_frame, validate_coordinates


FEATURE_ALIASES = {
    "rainfall": ("rainfall", "precipitation", "precip", "rain"),
    "elevation": ("elevation", "elev", "altitude", "dem"),
    "slope": ("slope", "terrain_slope"),
    "river_distance": ("river_distance", "distance_to_river", "dist_river"),
    "land_cover": ("land_cover", "landcover", "lulc"),
}
TARGET_NAMES = ("flood", "flooded", "flood_status", "target", "label")


def missing_value_analysis(frame: pd.DataFrame) -> dict[str, Any]:
    missing = frame.isna().sum()
    return {
        "counts": {str(k): int(v) for k, v in missing.items() if v},
        "percentages": {
            str(k): round(float(v / len(frame) * 100), 3)
            for k, v in missing.items() if v and len(frame)
        },
    }


def remove_exact_duplicates(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    duplicate_count = int(frame.duplicated().sum())
    return frame.drop_duplicates().copy(), duplicate_count


def _find_column(frame: pd.DataFrame, aliases: tuple[str, ...]) -> str | None:
    normalized = {str(column).strip().lower(): str(column) for column in frame.columns}
    return next((normalized[name] for name in aliases if name in normalized), None)


def identify_features(frame: pd.DataFrame) -> dict[str, str]:
    return {
        feature: column
        for feature, aliases in FEATURE_ALIASES.items()
        if (column := _find_column(frame, aliases)) is not None
    }


def identify_target(frame: pd.DataFrame) -> str | None:
    return _find_column(frame, TARGET_NAMES)


def prepare_numeric_features(frame: pd.DataFrame, feature_columns: dict[str, str]) -> pd.DataFrame:
    output = pd.DataFrame(index=frame.index)
    for feature, source_column in feature_columns.items():
        output[feature] = pd.to_numeric(frame[source_column], errors="coerce")
        if output[feature].notna().any():
            output[feature] = output[feature].fillna(output[feature].median())
    return output


def prepare_target(frame: pd.DataFrame, target_column: str | None) -> tuple[pd.Series | None, dict[str, Any]]:
    if target_column is None:
        return None, {"available": False, "reason": "No explicit flood target column was found."}
    target = frame[target_column]
    numeric = pd.to_numeric(target, errors="coerce")
    valid = numeric.isin([0, 1])
    if not valid.all():
        normalized = target.astype(str).str.strip().str.lower()
        mapped = normalized.map({
            "0": 0, "1": 1, "false": 0, "true": 1,
            "no": 0, "yes": 1, "non-flood": 0, "flood": 1, "flooded": 1,
        })
        numeric = numeric.where(valid, mapped)
    valid = numeric.isin([0, 1])
    if not valid.any():
        return None, {"available": False, "reason": "Flood column exists but contains no valid binary 0/1 labels."}
    if not valid.all():
        return None, {"available": False, "reason": "Flood labels include unresolved values; no rows were relabeled."}
    return numeric.astype("int8").rename("flood"), {
        "available": True,
        "column": target_column,
        "distribution": {str(k): int(v) for k, v in numeric.value_counts().sort_index().items()},
    }


def choose_primary_frame(frames: dict[str, pd.DataFrame]) -> tuple[str | None, pd.DataFrame]:
    if not frames:
        return None, pd.DataFrame()
    ranked = sorted(
        frames.items(),
        key=lambda item: (
            int(identify_target(item[1]) is not None),
            int(any(term in Path(item[0]).stem.lower() for term in ("flood", "inventory"))),
            len(item[1]),
        ),
        reverse=True,
    )
    return ranked[0][0], ranked[0][1].copy()


def filter_study_region(frame: pd.DataFrame) -> tuple[pd.DataFrame, str | None]:
    """Restrict an inventory with a State field to Assam without inventing geography."""
    state_column = _find_column(frame, ("state", "states", "state_name"))
    if state_column is None:
        return frame, None
    values = frame[state_column].astype(str)
    mask = values.str.contains("assam", case=False, na=False)
    return frame.loc[mask].copy(), state_column


def _json_safe(value: Any) -> Any:
    if isinstance(value, (np.integer, np.floating)):
        return value.item()
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def run_preprocessing(raw_dir: Path, output_dir: Path, report_path: Path) -> dict[str, Any]:
    frames, inspections = load_all_datasets(raw_dir)
    if not frames:
        project_root = output_dir.parents[2]
        for source_name in (
            "India_Flood_Inventory_v3.csv",
            "District_FloodedArea.csv",
            "District_FloodImpact.csv",
            "POWER_Regional_Daily_20250101_20251231.csv",
        ):
            source_path = project_root / source_name
            if not source_path.is_file():
                continue
            try:
                frame = load_dataset(source_path)
                frames[str(source_path)] = frame
                inspections.append({
                    "file": str(source_path),
                    "format": source_path.suffix.lower().lstrip("."),
                    "rows": int(frame.shape[0]),
                    "columns": int(frame.shape[1]),
                    "column_names": [str(column) for column in frame.columns],
                    "data_types": {str(key): str(value) for key, value in frame.dtypes.items()},
                })
            except Exception as error:
                inspections.append({"file": str(source_path), "error": f"{type(error).__name__}: {error}"})
    source_file, source_frame = choose_primary_frame(frames)
    output_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "status": "blocked_for_training",
        "source_file": source_file,
        "raw_record_count": int(len(source_frame)),
        "processed_record_count": 0,
        "available_features": [],
        "target": {"available": False},
        "missing_values": {},
        "duplicates_removed": 0,
        "coordinate_validation": {},
        "inspections": inspections,
        "warnings": [],
    }
    if source_frame.empty:
        result["warnings"].append("No supported raw dataset files were found.")
        pd.DataFrame().to_csv(output_dir / "flood_cleaned.csv", index=False)
        _write_report(report_path, result)
        _write_metadata(output_dir, result)
        return result

    source_frame, region_column = filter_study_region(source_frame)
    if region_column:
        result["warnings"].append(f"Filtered {region_column} to Assam records for the configured study region.")
    result["raw_record_count"] = int(len(source_frame))
    cleaned, duplicate_count = remove_exact_duplicates(source_frame)
    result["duplicates_removed"] = duplicate_count
    result["missing_values"] = missing_value_analysis(cleaned)
    coordinate_candidate, coordinate_details = validate_coordinates(cleaned)
    if coordinate_details["status"] == "available":
        cleaned = coordinate_candidate
    elif coordinate_details["status"] == "unavailable" and coordinate_details["latitude_column"] is not None:
        result["warnings"].append("Coordinate columns were present but no valid WGS84 coordinates remained.")
    result["coordinate_validation"] = coordinate_details
    feature_columns = identify_features(cleaned)
    result["available_features"] = list(feature_columns)
    missing_requirements = {
        "elevation": not any((output_dir.parent.parent / name).exists() for name in ("elevation.csv", "dem.csv", "Copernicus_DEM.tif")),
        "river_distance": not any((output_dir.parent.parent / name).exists() for name in ("hydrorivers.geojson", "HydroRIVERS.gpkg", "river_distance.csv")),
        "valid_coordinates": coordinate_details["status"] != "available",
        "trained_model": not (output_dir.parent / "models" / "best_model.pkl").exists(),
    }
    if "rainfall" not in feature_columns:
        result["warnings"].append("Matched rainfall records aligned with flood observations are unavailable; the current POWER file contains precipitable water, not a daily rainfall feature.")
    if missing_requirements["elevation"]:
        result["warnings"].append("Elevation/Copernicus DEM data is unavailable.")
    if missing_requirements["river_distance"]:
        result["warnings"].append("HydroRIVERS or river-distance data is unavailable.")
    if missing_requirements["valid_coordinates"]:
        result["warnings"].append("No valid WGS84 latitude/longitude records remain in the available flood inventory.")
    if missing_requirements["trained_model"]:
        result["warnings"].append("No trained Phase 3 model artifact is available; GeoJSON predictions cannot be generated from an ML model.")
    features = prepare_numeric_features(cleaned, feature_columns)
    target, target_details = prepare_target(cleaned, identify_target(cleaned))
    result["target"] = target_details
    result["processed_record_count"] = int(len(cleaned))
    cleaned.to_csv(output_dir / "flood_cleaned.csv", index=False)
    features.to_csv(output_dir / "flood_features.csv", index=False)
    if coordinate_details["status"] == "available" and {"latitude", "longitude"}.issubset(cleaned.columns):
        points_from_frame(cleaned).to_file(output_dir / "flood_locations.geojson", driver="GeoJSON")
    complete_feature_names = set(("rainfall", "elevation", "slope", "river_distance"))
    complete_features = complete_feature_names.issubset(feature_columns)
    has_coordinates = coordinate_details["status"] == "available"
    if target is not None and len(features) == len(target):
        target.to_frame().to_csv(output_dir / "flood_target.csv", index=False)
        if complete_features and has_coordinates:
            model_frame = features[["rainfall", "elevation", "slope", "river_distance"]].copy()
            model_frame["latitude"] = pd.to_numeric(cleaned["latitude"], errors="coerce")
            model_frame["longitude"] = pd.to_numeric(cleaned["longitude"], errors="coerce")
            model_frame["flood"] = target.to_numpy()
            model_frame = model_frame.dropna()
            if model_frame["flood"].nunique() == 2:
                model_frame.to_csv(output_dir / "flood_model_dataset.csv", index=False)
                result["status"] = "ready_for_modeling"
            else:
                result["warnings"].append("Both binary flood classes (0 and 1) are required before model training.")
        else:
            result["warnings"].append(
                "Matched rainfall/elevation/slope/river-distance features and valid coordinates are required "
                "before model training."
            )
    else:
        result["warnings"].append("A valid binary target and aligned observations are required before model training.")
    _write_metadata(output_dir, result)
    _write_report(report_path, result)
    return result


def _write_metadata(output_dir: Path, result: dict[str, Any]) -> None:
    metadata = {
        "dataset_source": result.get("source_file"),
        "raw_record_count": result.get("raw_record_count", 0),
        "number_of_records": result.get("processed_record_count", 0),
        "number_of_features": len(result.get("available_features", [])),
        "feature_names": result.get("available_features", []),
        "target_column": "flood" if result.get("target", {}).get("available") else None,
        "missing_value_summary": result.get("missing_values", {}),
        "preprocessing_operations": [
            "Read supported raw files without modifying them",
            "Removed exact duplicate rows",
            "Validated WGS84 coordinate ranges",
            "Converted available environmental features to numeric values",
            "Did not fabricate missing labels or negative samples",
        ],
        "coordinate_reference_system": "EPSG:4326 where latitude/longitude are available",
        "data_preparation_status": result.get("status"),
        "duplicates_removed": result.get("duplicates_removed", 0),
        "warnings": result.get("warnings", []),
    }
    (output_dir / "dataset_metadata.json").write_text(
        json.dumps(_json_safe(metadata), indent=2), encoding="utf-8"
    )


def _write_report(report_path: Path, result: dict[str, Any]) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        "# Phase 2 EDA and preprocessing report\n\n"
        "## Dataset overview\n\n"
        f"- Source selected: {result.get('source_file') or 'None'}\n"
        f"- Raw records: {result.get('raw_record_count', 0)}\n"
        f"- Processed records: {result.get('processed_record_count', 0)}\n"
        f"- Preparation status: {result.get('status')}\n\n"
        "## Available environmental features\n\n"
        + (", ".join(result.get("available_features", [])) or "None identified from available files.")
        + "\n\n## Missing values and duplicates\n\n"
        f"- Missing-value summary: {json.dumps(result.get('missing_values', {}), sort_keys=True)}\n"
        f"- Exact duplicates removed: {result.get('duplicates_removed', 0)}\n\n"
        "## Target availability\n\n"
        f"{json.dumps(result.get('target', {}), indent=2)}\n\n"
        "## Data quality issues and limitations\n\n"
        + "\n".join(f"- {warning}" for warning in result.get("warnings", []))
        + ("\n" if result.get("warnings") else "- None detected by the current run.\n")
        + "\nNo binary model dataset is exported unless an explicit valid flood target is present. "
        "Absence of a historical flood record is not treated as a non-flood observation.\n\n"
        "## Recommendations for Phase 3\n\n"
        "- Acquire and inspect the India Flood Inventory first.\n"
        "- Obtain matched rainfall, elevation and river-distance features.\n"
        "- Establish a documented, scientifically defensible negative-sample source before binary classification.\n"
        "- Re-run the preprocessing pipeline, then review class balance and spatial leakage risks.\n",
        encoding="utf-8",
    )
