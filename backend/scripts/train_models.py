"""Train, evaluate, and persist flood prediction ML models + generate verified prediction GeoJSON."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import BACKEND_DIR, PROCESSED_DATA_DIR, ensure_project_directories
from database.db import init_db
from ml.predict import predict_single
from ml.train import train_and_evaluate_models


def generate_verified_prediction_geojson(dataset_path: Path, metadata: dict) -> Path | None:
    """Run the validated model on real feature-complete observations to produce flood_predictions.geojson."""
    if metadata.get("training_status") != "trained":
        return None
    df = pd.read_csv(dataset_path)
    features = []
    # Deduplicate slightly so map remains crisp & responsive
    for _, row in df.iterrows():
        cleaned = {
            "rainfall": float(row["rainfall"]),
            "elevation": float(row["elevation"]),
            "slope": float(row["slope"]),
            "river_distance": float(row["river_distance"]),
            "land_cover": int(row["land_cover"]),
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
        }
        pred, err, _ = predict_single(cleaned)
        if err or pred is None:
            continue
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [round(float(row["longitude"]), 6), round(float(row["latitude"]), 6)],
            },
            "properties": {
                "data_type": "model_predictions",
                "prediction_type": "flood_classification",
                "model_training_date_utc": metadata["training_date_utc"],
                "model_version": metadata["model_version"],
                "model_used": metadata["selected_model"],
                "country": "India",
                "state": str(row.get("state") or "Unknown"),
                "region": str(row.get("region") or ""),
                "event_id": str(row.get("event_id") or ""),
                "input_data_timestamp": str(row.get("event_date") or metadata["training_date_utc"]),
                "rainfall": round(float(row["rainfall"]), 2),
                "elevation": round(float(row["elevation"]), 2),
                "slope": round(float(row["slope"]), 2),
                "river_distance": round(float(row["river_distance"]), 2),
                "land_cover": int(row["land_cover"]),
                "predicted_class": pred["predicted_class"],
                "predicted_label": pred["predicted_label"],
                "flood_probability": pred["flood_probability"],
                "risk_category": pred["risk_category"],
                "observed_sar_label": int(row["flood_label"]),
            },
        })

    payload = {
        "type": "FeatureCollection",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": metadata["model_version"],
        "features": features,
    }
    out_path = PROCESSED_DATA_DIR / "flood_predictions.geojson"
    out_path.write_text(json.dumps(payload), encoding="utf-8")

    # Also save to flood_prediction module processed directory
    fp_out = BACKEND_DIR / "flood_prediction" / "data" / "processed" / "flood_predictions.geojson"
    fp_out.parent.mkdir(parents=True, exist_ok=True)
    fp_out.write_text(json.dumps(payload), encoding="utf-8")
    return out_path


def main() -> None:
    ensure_project_directories()
    init_db()
    meta = train_and_evaluate_models()
    print(json.dumps({
        "training_status": meta.get("training_status"),
        "selected_model": meta.get("selected_model"),
        "model_version": meta.get("model_version"),
        "split_counts": meta.get("split_counts"),
        "test_metrics": meta.get("metrics"),
        "calibrated_risk_thresholds": meta.get("calibrated_risk_thresholds"),
        "feature_importance": meta.get("feature_importance"),
        "reason": meta.get("reason"),
    }, indent=2))
    if meta.get("training_status") == "trained":
        out = generate_verified_prediction_geojson(PROCESSED_DATA_DIR / "flood_model_dataset.csv", meta)
        print(f"Generated verified prediction GeoJSON: {out}")


if __name__ == "__main__":
    main()
