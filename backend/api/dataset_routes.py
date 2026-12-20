"""Dataset inventory, online source acquisition, coverage, quality, and pipeline routes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify

from config import PROCESSED_DATA_DIR, RAW_DATA_DIR, REPORTS_DIR
from models.model_registry import read_json_safe
from services.acquisition_service import AcquisitionService
from services.phase7_service import get_pipeline_status, run_manual_pipeline

bp = Blueprint("dataset_routes", __name__)


def _dataset_info(file_path: Path) -> dict[str, Any]:
    return {
        "filename": file_path.name,
        "relative_path": str(file_path.relative_to(RAW_DATA_DIR.parent.parent)),
        "size_bytes": file_path.stat().st_size,
        "inspection_status": "indexed",
    }


@bp.get("/api/datasets")
def datasets():
    files = sorted(
        path for path in RAW_DATA_DIR.rglob("*")
        if path.is_file()
        and path.name != ".gitkeep"
        and not any(part.startswith(".") for part in path.relative_to(RAW_DATA_DIR).parts)
    )
    return jsonify({
        "raw_data_directory": str(RAW_DATA_DIR),
        "count": len(files),
        "datasets": [_dataset_info(path) for path in files],
    })


@bp.get("/api/datasets/status")
def datasets_status():
    return jsonify(AcquisitionService().get_cached_status())


@bp.get("/api/datasets/coverage")
def datasets_coverage():
    ds_meta = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
    source_status = AcquisitionService().get_cached_status()
    return jsonify({
        "training_dataset_coverage": ds_meta.get("geographic_coverage", {}),
        "date_coverage": ds_meta.get("date_coverage"),
        "source_wise_counts": ds_meta.get("source_wise_counts", {}),
        "sources": source_status.get("sources", {}),
    })


@bp.get("/api/datasets/quality")
def datasets_quality():
    report = read_json_safe(REPORTS_DIR / "data_quality_report.json")
    if not report:
        return jsonify({
            "available": False,
            "message": "No data quality report generated yet. Run build_training_dataset.py.",
        }), 404
    return jsonify(report)


@bp.post("/api/datasets/acquire")
def datasets_acquire():
    summary = AcquisitionService().check_all_sources(persist=True)
    return jsonify(summary), 200


@bp.get("/api/data/summary")
def data_summary():
    metadata = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
    return jsonify({
        "raw_record_count": metadata.get("raw_record_count", 0),
        "processed_record_count": metadata.get("number_of_records", 0),
        "available_features": metadata.get("feature_names", []),
        "missing_value_summary": metadata.get("missing_value_summary", {}),
        "target_available": bool(metadata.get("target_column")),
        "verified_binary_target": bool(metadata.get("verified_binary_target", False)),
        "preparation_status": metadata.get("data_preparation_status", "not_run"),
        "model_dataset_ready": (
            metadata.get("data_preparation_status") == "ready_for_modeling"
            and (PROCESSED_DATA_DIR / "flood_model_dataset.csv").is_file()
        ),
    })


@bp.get("/api/data/eda")
def data_eda():
    return jsonify(read_json_safe(PROCESSED_DATA_DIR / "eda_summary.json") or {
        "status": "not_run",
        "flood_distribution": {},
        "feature_statistics": {},
        "correlation": {},
        "insights": ["Run scripts/build_training_dataset.py to generate EDA data."],
        "charts": [],
    })


@bp.get("/api/data/status")
def data_status():
    metadata = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
    existing_processed = [
        fn for fn in (
            "flood_cleaned.csv", "flood_features.csv", "flood_target.csv",
            "flood_model_dataset.csv", "processed_features.csv",
            "district_flood_area.geojson", "flood_locations.geojson",
            "flood_extent.geojson", "flood_predictions.geojson",
        )
        if (PROCESSED_DATA_DIR / fn).exists()
    ]
    model_ready = (
        metadata.get("data_preparation_status") == "ready_for_modeling"
        and (PROCESSED_DATA_DIR / "flood_model_dataset.csv").is_file()
    )
    return jsonify({
        "preprocessing_complete": bool(metadata),
        "processed_dataset_availability": existing_processed,
        "stale_outputs_not_used_for_training": [],
        "model_dataset_ready": model_ready,
        "data_quality_warnings": metadata.get("warnings", []),
        "status": metadata.get("data_preparation_status", "not_run"),
    })


@bp.get("/api/training-data/status")
def training_data_status():
    metadata = read_json_safe(PROCESSED_DATA_DIR / "dataset_metadata.json")
    ready = (
        metadata.get("data_preparation_status") == "ready_for_modeling"
        and (PROCESSED_DATA_DIR / "flood_model_dataset.csv").is_file()
    )
    return jsonify({
        "ready": ready,
        "status": metadata.get("data_preparation_status", "not_run"),
        "total_observations": metadata.get("number_of_records", 0),
        "flood_observations": metadata.get("flood_observations", 0),
        "non_flood_observations": metadata.get("non_flood_observations", 0),
        "feature_names": metadata.get("feature_names", []),
        "date_coverage": metadata.get("date_coverage"),
        "geographic_coverage": metadata.get("geographic_coverage", {}),
        "verified_binary_target": bool(metadata.get("verified_binary_target", False)),
    })


@bp.get("/api/pipeline/status")
def pipeline_status():
    return jsonify(get_pipeline_status())


@bp.post("/api/pipeline/run")
def pipeline_run():
    return jsonify(run_manual_pipeline())
