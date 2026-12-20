"""Data validation, preprocessing, deduplication, and quality reporting service."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from config import PROCESSED_DATA_DIR, REPORTS_DIR
from models.schemas import CORE_FEATURES, LAND_COVER_CODES
from services.label_validation import validate_binary_labels


def preprocess_training_dataframe(
    df: pd.DataFrame,
    required_features: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean, validate, deduplicate, and audit a training dataset WITHOUT imputing missing critical features."""
    req = required_features or CORE_FEATURES
    input_rows = len(df)
    if df.empty:
        return df.copy(), {
            "total_observations": 0,
            "flood_observations": 0,
            "non_flood_observations": 0,
            "data_preparation_status": "blocked",
            "warnings": ["Input dataset is empty."],
        }

    work = df.copy()
    # Validate coordinates
    work["latitude"] = pd.to_numeric(work.get("latitude"), errors="coerce")
    work["longitude"] = pd.to_numeric(work.get("longitude"), errors="coerce")
    valid_coord_mask = (
        work["latitude"].between(-90.0, 90.0)
        & work["longitude"].between(-180.0, 180.0)
        & work["latitude"].notna()
        & work["longitude"].notna()
    )
    invalid_coords = int((~valid_coord_mask).sum())
    work = work[valid_coord_mask].copy()

    # Convert numeric features strictly (NO silent imputation!)
    for col in ("rainfall", "rainfall_3d", "rainfall_7d", "rainfall_15d", "rainfall_30d", "historical_rainfall", "elevation", "slope", "river_distance"):
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")

    if "land_cover" in work.columns:
        lc_num = pd.to_numeric(work["land_cover"], errors="coerce")
        work["land_cover"] = lc_num.where(lc_num.isin(LAND_COVER_CODES))

    # Track missing values BEFORE dropping incomplete feature rows
    missing_counts = {
        col: int(work[col].isna().sum())
        for col in req
        if col in work.columns
    }
    missing_pcts = {
        col: round((cnt / max(1, len(work))) * 100.0, 2)
        for col, cnt in missing_counts.items()
    }

    # Drop exact spatial-temporal duplicates
    dedup_cols = [c for c in ("event_id", "event_date", "latitude", "longitude", "flood_label") if c in work.columns]
    before_dedup = len(work)
    if dedup_cols:
        work = work.drop_duplicates(subset=dedup_cols).copy()
    duplicates_removed = before_dedup - len(work)

    # Drop rows missing ANY required model feature (never fabricate or impute critical environmental values!)
    present_req = [c for c in req if c in work.columns]
    before_dropna = len(work)
    if present_req:
        work = work.dropna(subset=present_req).copy()
    dropped_incomplete = before_dropna - len(work)

    # Physical range checks
    if "rainfall" in work.columns:
        work = work[(work["rainfall"] >= 0.0) & (work["rainfall"] <= 2000.0)]
    if "elevation" in work.columns:
        work = work[(work["elevation"] >= -100.0) & (work["elevation"] <= 9000.0)]
    if "slope" in work.columns:
        work = work[(work["slope"] >= 0.0) & (work["slope"] <= 90.0)]
    if "river_distance" in work.columns:
        work = work[(work["river_distance"] >= 0.0) & (work["river_distance"] <= 500000.0)]
    if "land_cover" in work.columns:
        work["land_cover"] = work["land_cover"].astype(int)

    # Strict label validation
    label_check = validate_binary_labels(work, "flood_label")

    warnings: list[str] = []
    if invalid_coords > 0:
        warnings.append(f"Removed {invalid_coords} rows with invalid WGS84 coordinates.")
    if duplicates_removed > 0:
        warnings.append(f"Removed {duplicates_removed} duplicate observations.")
    if dropped_incomplete > 0:
        warnings.append(f"Dropped {dropped_incomplete} rows with missing required environmental features (no silent imputation).")
    if not label_check["valid"]:
        warnings.append(label_check["reason"])

    dates = pd.to_datetime(work.get("event_date"), errors="coerce").dropna() if "event_date" in work.columns else pd.Series(dtype="datetime64[ns]")
    source_counts = (
        work["data_source"].astype(str).value_counts().to_dict()
        if "data_source" in work.columns
        else {}
    )
    state_counts = (
        work["state"].astype(str).value_counts().to_dict()
        if "state" in work.columns
        else {}
    )
    event_counts = (
        work["event_id"].astype(str).value_counts().to_dict()
        if "event_id" in work.columns
        else {}
    )

    # Feature completeness summary on cleaned set
    feature_completeness = {
        col: round((1.0 - (work[col].isna().sum() / max(1, len(work)))) * 100.0, 2)
        for col in req
        if col in work.columns
    }

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "raw_record_count": input_rows,
        "number_of_records": len(work),
        "total_observations": len(work),
        "flood_observations": label_check.get("positive_count", 0),
        "non_flood_observations": label_check.get("negative_count", 0),
        "invalid_coordinates_removed": invalid_coords,
        "duplicate_records_removed": duplicates_removed,
        "incomplete_feature_rows_dropped": dropped_incomplete,
        "feature_names": present_req,
        "missing_value_summary": {"counts": missing_counts, "percentages": missing_pcts},
        "feature_completeness_pct": feature_completeness,
        "source_wise_counts": source_counts,
        "event_wise_counts": event_counts,
        "geographic_coverage": {
            "states_count": len(state_counts),
            "states": state_counts,
            "lat_range": [round(float(work["latitude"].min()), 4), round(float(work["latitude"].max()), 4)] if not work.empty else None,
            "lon_range": [round(float(work["longitude"].min()), 4), round(float(work["longitude"].max()), 4)] if not work.empty else None,
        },
        "date_coverage": (
            [dates.min().date().isoformat(), dates.max().date().isoformat()]
            if not dates.empty
            else None
        ),
        "target_column": "flood_label" if label_check["valid"] else None,
        "verified_binary_target": bool(label_check["valid"]),
        "target_validation": label_check,
        "data_preparation_status": "ready_for_modeling" if (label_check["valid"] and len(work) >= 50) else "blocked",
        "warnings": warnings,
        "dataset_source": "Multi-source verified Sentinel-1 SAR + Copernicus DEM + ESA WorldCover + HydroRIVERS Asia + NASA POWER/ERA5",
    }
    return work.reset_index(drop=True), report


def save_quality_report(report: dict[str, Any], filename: str = "data_quality_report.json") -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / filename
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path


def save_dataset_metadata(report: dict[str, Any]) -> Path:
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = PROCESSED_DATA_DIR / "dataset_metadata.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path
