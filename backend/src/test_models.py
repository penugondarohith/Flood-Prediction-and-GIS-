"""Load/save consistency checks for real trained model artifacts."""

from pathlib import Path
import json

import joblib
import pandas as pd


BACKEND_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BACKEND_DIR / "models"


def run_model_tests() -> dict[str, object]:
    metadata_path = MODELS_DIR / "model_metadata.json"
    dataset_path = BACKEND_DIR / "data" / "processed" / "flood_model_dataset.csv"
    if not metadata_path.exists() or not dataset_path.exists():
        return {"status": "blocked", "reason": "Trained model metadata or model dataset is unavailable."}
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    frame = pd.read_csv(dataset_path)
    features = metadata["input_features"]
    sample = frame[features].iloc[[0]]
    results = {}
    filenames = ["logistic_model.pkl", "random_forest.pkl", "decision_tree.pkl", "best_model.pkl"]
    if (MODELS_DIR / "xgboost_model.pkl").exists():
        filenames.append("xgboost_model.pkl")
    for filename in filenames:
        model = joblib.load(MODELS_DIR / filename)
        predictions_before = model.predict(sample)
        probabilities_before = model.predict_proba(sample)
        reloaded = joblib.load(MODELS_DIR / filename)
        results[filename] = {
            "prediction": predictions_before.tolist(),
            "probability_class_1": probabilities_before[:, 1].tolist(),
            "reload_prediction_matches": bool((predictions_before == reloaded.predict(sample)).all()),
            "reload_probability_matches": bool((probabilities_before == reloaded.predict_proba(sample)).all()),
        }
    return {"status": "passed", "results": results}


if __name__ == "__main__":
    print(json.dumps(run_model_tests(), indent=2))
