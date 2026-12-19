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
    model, feature_order = load_best_model(MODELS_DIR)
    locations = gpd.read_file(INPUT_PATH)
    predictions = predict_features(model, locations, feature_order)
    output = locations.copy()
    for column in predictions.columns:
        output[column] = predictions[column].to_numpy()
    output["risk_category"] = output["flood_probability"].map(
        lambda value: "Low" if value < 0.34 else "Moderate" if value < 0.67 else "High"
    )
    output.to_file(OUTPUT_PATH, driver="GeoJSON")
    print(f"Saved predictions to {OUTPUT_PATH}")
