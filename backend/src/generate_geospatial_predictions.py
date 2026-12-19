"""Generate GeoJSON predictions after a valid model and location dataset exist."""

from pathlib import Path
import geopandas as gpd

from .prediction import load_best_model, predict_features


BACKEND_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BACKEND_DIR / "models"
INPUT_PATH = BACKEND_DIR / "data" / "processed" / "flood_locations.geojson"
OUTPUT_PATH = BACKEND_DIR / "data" / "processed" / "flood_predictions.geojson"


if __name__ == "__main__":
    if not INPUT_PATH.exists():
        raise SystemExit(f"Location dataset not found: {INPUT_PATH}")
    model, preprocessing_pipeline, feature_order, metadata = load_best_model(MODELS_DIR)
    locations = gpd.read_file(INPUT_PATH)
    if locations.crs is None:
        raise ValueError("Input location GeoJSON must declare a coordinate reference system.")
    locations = locations.to_crs(epsg=4326)
    if locations.empty or locations.geometry.isna().any() or locations.geometry.is_empty.any():
        raise ValueError("Input location GeoJSON must contain non-empty geometries.")
    if not locations.geometry.geom_type.eq("Point").all():
        raise ValueError("Input location GeoJSON must contain point geometries.")
    if not locations.geometry.x.between(-180, 180).all() or not locations.geometry.y.between(-90, 90).all():
        raise ValueError("Input locations contain coordinates outside WGS84 bounds.")
    predictions = predict_features(model, preprocessing_pipeline, locations, feature_order)
    output = locations.copy()
    if "risk_category" in output.columns:
        output = output.drop(columns=["risk_category"])
    for column in predictions.columns:
        output[column] = predictions[column].to_numpy()
    output["data_type"] = "model_predictions"
    output["model_used"] = metadata["selected_model"]
    output["model_training_date_utc"] = metadata["training_date_utc"]
    output.to_file(OUTPUT_PATH, driver="GeoJSON")
    print(f"Saved predictions to {OUTPUT_PATH}")
