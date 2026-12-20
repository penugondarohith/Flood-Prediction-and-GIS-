"""Build verified India-wide binary training dataset using REAL Sentinel-1 SAR + DEM + WorldCover + HydroRIVERS + Rainfall.

Zero fabricated data. Zero missing-treated-as-non-flood. Zero synthetic labels.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import METADATA_DATA_DIR, PROCESSED_DATA_DIR, ensure_project_directories
from database.db import init_db
from database.repositories import DatasetAcquisitionRepository
from services.feature_engineering import FeatureEngineeringService
from services.preprocessing_service import (
    preprocess_training_dataframe,
    save_dataset_metadata,
    save_quality_report,
)
from services.satellite_service import SatelliteFloodDetectionService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
LOGGER = logging.getLogger("build_training_dataset")


def build_dataset(
    max_pos_per_event: int = 35,
    max_neg_per_event: int = 35,
    grid_size: int = 160,
) -> dict[str, Any]:
    ensure_project_directories()
    init_db()

    sat = SatelliteFloodDetectionService()
    fe = FeatureEngineeringService()

    all_samples: list[dict[str, Any]] = []
    all_polygons: list[dict[str, Any]] = []
    event_summaries: list[dict[str, Any]] = []
    total_area_km2 = 0.0

    for event in sat.list_events():
        LOGGER.info("Processing Sentinel-1 SAR event %s (%s - %s)...", event["event_id"], event["state"], event["region"])
        try:
            res = sat.detect_event_flood_and_samples(
                event,
                target_grid_size=grid_size,
                max_pos_samples=max_pos_per_event,
                max_neg_samples=max_neg_per_event,
            )
        except Exception as exc:
            LOGGER.warning("Event %s failed: %s", event["event_id"], exc)
            event_summaries.append({"event_id": event["event_id"], "state": event["state"], "available": False, "error": str(exc)})
            continue

        if not res.get("available"):
            LOGGER.warning("Event %s skipped: %s", event["event_id"], res.get("reason"))
            event_summaries.append({"event_id": event["event_id"], "state": event["state"], "available": False, "reason": res.get("reason")})
            continue

        n_pos = sum(1 for s in res["samples"] if s["flood_label"] == 1)
        n_neg = sum(1 for s in res["samples"] if s["flood_label"] == 0)
        LOGGER.info(
            "  -> %s: flood_px=%d, dry_px=%d, area=%.2f km2, sampled pos=%d neg=%d (post=%s)",
            event["event_id"], res["flood_pixels"], res["dry_pixels"], res["estimated_area_sq_km"], n_pos, n_neg, res["post_datetime"],
        )
        all_samples.extend(res["samples"])
        all_polygons.extend(res["polygons"])
        total_area_km2 += float(res["estimated_area_sq_km"])
        event_summaries.append({
            "event_id": res["event_id"],
            "state": res["state"],
            "region": res["region"],
            "event_date": res["event_date"],
            "available": True,
            "pre_scene_id": res["pre_scene_id"],
            "post_scene_id": res["post_scene_id"],
            "flood_pixels": res["flood_pixels"],
            "dry_pixels": res["dry_pixels"],
            "estimated_area_sq_km": res["estimated_area_sq_km"],
            "sampled_positive": n_pos,
            "sampled_negative": n_neg,
        })

    # Persist real Sentinel-1 SAR historical flood extent GeoJSON (Module A)
    extent_payload = {
        "type": "FeatureCollection",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_type": "historical_satellite_flood_extent",
        "methodology": (
            "Sentinel-1 C-band SAR RTC (Microsoft Planetary Computer STAC) matching-orbit pre/post "
            "backscatter change detection: flood = (post_VV - pre_VV <= -3.0 dB) AND (post_VV <= -14.5 dB), "
            "excluding ESA WorldCover 2021 permanent water (class 80), snow/ice (class 70), and pre-event water."
        ),
        "estimated_area_sq_km": round(total_area_km2, 3),
        "events_covered": [e for e in event_summaries if e.get("available")],
        "features": all_polygons,
    }
    extent_path = PROCESSED_DATA_DIR / "flood_extent.geojson"
    extent_path.write_text(json.dumps(extent_payload), encoding="utf-8")
    LOGGER.info("Saved historical SAR flood extent GeoJSON (%d polygons, %.2f km2 total) to %s", len(all_polygons), total_area_km2, extent_path)

    if not all_samples:
        report = {
            "status": "blocked",
            "reason": "No Sentinel-1 SAR samples could be extracted.",
            "events": event_summaries,
        }
        save_quality_report(report)
        return report

    raw_df = pd.DataFrame(all_samples)
    raw_sar_path = PROCESSED_DATA_DIR / "sar_raw_observations.csv"
    raw_df.to_csv(raw_sar_path, index=False)
    LOGGER.info("Saved %d raw SAR observations to %s", len(raw_df), raw_sar_path)

    # Enrich with real Copernicus DEM elevation/slope + ESA WorldCover 10m + HydroRIVERS Asia + NASA POWER/ERA5 rainfall
    enriched_df = fe.enrich_dataframe(raw_df)
    enriched_path = PROCESSED_DATA_DIR / "sar_enriched_observations.csv"
    enriched_df.to_csv(enriched_path, index=False)
    LOGGER.info("Saved %d enriched observations to %s", len(enriched_df), enriched_path)

    # Strict preprocessing & quality reporting (no silent imputation!)
    cleaned_df, quality_report = preprocess_training_dataframe(enriched_df)
    cleaned_path = PROCESSED_DATA_DIR / "flood_model_dataset.csv"
    cleaned_df.to_csv(cleaned_path, index=False)
    quality_report["events_summary"] = event_summaries
    save_dataset_metadata(quality_report)
    save_quality_report(quality_report)

    # Save acquisition metadata
    METADATA_DATA_DIR.mkdir(parents=True, exist_ok=True)
    (METADATA_DATA_DIR / "sar_events_metadata.json").write_text(json.dumps(event_summaries, indent=2), encoding="utf-8")
    DatasetAcquisitionRepository.record(
        source_name="sentinel1_sar_rtc_pipeline",
        status="available" if quality_report.get("data_preparation_status") == "ready_for_modeling" else "partial",
        records_fetched=len(cleaned_df),
        coverage={"states": list(quality_report.get("geographic_coverage", {}).get("states", {}).keys())},
        message=f"Built verified dataset: {len(cleaned_df)} rows ({quality_report.get('flood_observations')} flood, {quality_report.get('non_flood_observations')} dry).",
    )

    LOGGER.info(
        "DONE! Verified training dataset: %d rows (flood=1: %d, dry=0: %d) across %d states. Status=%s",
        len(cleaned_df),
        quality_report.get("flood_observations", 0),
        quality_report.get("non_flood_observations", 0),
        quality_report.get("geographic_coverage", {}).get("states_count", 0),
        quality_report.get("data_preparation_status"),
    )
    return quality_report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pos", type=int, default=35)
    parser.add_argument("--neg", type=int, default=35)
    parser.add_argument("--grid", type=int, default=160)
    args = parser.parse_args()
    build_dataset(max_pos_per_event=args.pos, max_neg_per_event=args.neg, grid_size=args.grid)
