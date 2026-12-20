"""Generate isolated Asia-scope predictions from validated feature inputs."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile
from typing import Any

import geopandas as gpd
import pandas as pd

from config import MODELS_DIR
from flood_prediction.geography import validate_asia_geodataframe
from flood_prediction.service import (
    PREDICTION_INPUTS_PATH,
    PREDICTIONS_OUTPUT_PATH,
)
from models.schemas import classify_probability_risk
from .prediction import load_best_model, predict_features


def generate_geospatial_predictions() -> dict[str, Any]:
    if not PREDICTION_INPUTS_PATH.is_file():
        raise FileNotFoundError(
            "No feature-complete prediction input GeoJSON is installed in the Flood Prediction module."
        )

    model, preprocessing_pipeline, feature_order, metadata = load_best_model(MODELS_DIR)
    scope = " ".join(
        str(metadata.get("geographic_scope", ""))
        .strip()
        .lower()
        .replace("_", " ")
        .replace(",", " ")
        .split()
    )
    if scope not in {"asia", "asia including india"} or metadata.get("geographic_scope_validated") is not True:
        raise ValueError("The trained model is not validated for the Asia study region.")
    if not metadata.get("training_date_utc") or not metadata.get("selected_model"):
        raise ValueError("The trained model is missing its version or training timestamp.")

    locations = gpd.read_file(PREDICTION_INPUTS_PATH)
    if locations.empty or locations.crs is None:
        raise ValueError("Prediction inputs must be non-empty and declare a coordinate reference system.")
    if locations.geometry.isna().any() or locations.geometry.is_empty.any():
        raise ValueError("Prediction inputs contain empty geometries.")
    if not locations.geometry.geom_type.eq("Point").all():
        raise ValueError("Prediction inputs must contain point geometries.")

    locations = locations.to_crs("EPSG:4326")
    if (
        not locations.geometry.x.between(-180, 180).all()
        or not locations.geometry.y.between(-90, 90).all()
    ):
        raise ValueError("Prediction inputs contain coordinates outside WGS84 bounds.")
    validate_asia_geodataframe(locations)

    for column in ("country", "input_data_timestamp"):
        if column not in locations.columns or locations[column].isna().any():
            raise ValueError(f"Prediction inputs must include '{column}' for every location.")
    admin_column = next(
        (column for column in ("state", "admin_region") if column in locations.columns),
        None,
    )
    if admin_column is None or locations[admin_column].isna().any():
        raise ValueError("Prediction inputs must include state or admin_region for every location.")

    predictions = predict_features(model, preprocessing_pipeline, locations, feature_order)
    if not predictions["predicted_class"].isin([0, 1]).all():
        raise ValueError("The trained model returned a non-binary flood classification.")
    if (
        not pd.to_numeric(predictions["flood_probability"], errors="coerce")
        .between(0, 1)
        .all()
    ):
        raise ValueError("The trained model returned an invalid flood probability.")

    output = locations.copy()
    for column in ("risk_category", "observed_flood_area_category"):
        if column in output.columns:
            output = output.drop(columns=[column])
    for column in predictions.columns:
        output[column] = predictions[column].to_numpy()
    output["data_type"] = "model_predictions"
    output["prediction_type"] = "flood_classification"
    output["model_used"] = metadata["selected_model"]
    output["model_version"] = metadata.get("model_version") or (
        f"{metadata['selected_model']}@{metadata['training_date_utc']}"
    )
    output["model_training_date_utc"] = metadata["training_date_utc"]

    thresholds = metadata.get("calibrated_risk_thresholds")
    if not isinstance(thresholds, dict):
        raise ValueError("The trained model is missing calibrated risk thresholds.")
    moderate = thresholds.get("moderate")
    high = thresholds.get("high")
    very_high = thresholds.get("very_high")
    if not (
        isinstance(moderate, (int, float))
        and isinstance(high, (int, float))
        and isinstance(very_high, (int, float))
        and 0 <= moderate <= high <= very_high <= 1
    ):
        raise ValueError("The trained model has invalid calibrated risk thresholds.")
    output["risk_category"] = output["flood_probability"].map(
        lambda probability: classify_probability_risk(
            float(probability),
            thresholds,
        )
    )

    PREDICTIONS_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    output["prediction_generated_at_utc"] = generated_at
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=".geojson",
            prefix="flood-predictions-",
            dir=PREDICTIONS_OUTPUT_PATH.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
        output.to_file(temporary_path, driver="GeoJSON")
        os.replace(temporary_path, PREDICTIONS_OUTPUT_PATH)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()

    return {
        "available": True,
        "status": "generated",
        "type": "FeatureCollection",
        "count": len(output),
        "source_file": PREDICTIONS_OUTPUT_PATH.name,
        "model_version": output["model_version"].iloc[0],
        "model_training_date_utc": metadata["training_date_utc"],
        "prediction_generated_at_utc": generated_at,
        "prediction_type": "flood_classification",
        "predicted_flood_count": int(output["predicted_class"].eq(1).sum()),
        "predicted_no_flood_count": int(output["predicted_class"].eq(0).sum()),
    }


if __name__ == "__main__":
    result = generate_geospatial_predictions()
    print(f"Generated {result['count']} predictions at {PREDICTIONS_OUTPUT_PATH}")
