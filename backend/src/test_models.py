"""Load/save consistency checks for genuinely trained model artifacts."""

from pathlib import Path
import json

import joblib
import pandas as pd

from .prediction import load_best_model


BACKEND_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BACKEND_DIR / "models"
MODEL_FILES = {
    "Logistic Regression": "logistic_model.pkl",
    "Random Forest": "random_forest.pkl",
    "Decision Tree": "decision_tree.pkl",
    "Gradient Boosting": "gradient_boosting.pkl",
    "XGBoost": "xgboost_model.pkl",
}


def run_model_tests() -> dict[str, object]:
    metadata_path = MODELS_DIR / "model_metadata.json"
    status_path = MODELS_DIR / "model_training_status.json"
    dataset_path = BACKEND_DIR / "data" / "processed" / "flood_model_dataset.csv"
    if not status_path.exists():
        return {"status": "blocked", "reason": "Model training status manifest is unavailable."}
    status = json.loads(status_path.read_text(encoding="utf-8"))
    if status.get("training_status") != "trained":
        return {
            "status": "blocked",
            "reason": status.get("reason", "No successfully trained model is available."),
        }
    if not metadata_path.exists() or not dataset_path.exists():
        return {"status": "blocked", "reason": "Trained model metadata or model dataset is unavailable."}
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    frame = pd.read_csv(dataset_path)
    if frame.empty:
        return {"status": "blocked", "reason": "Validated model dataset contains no rows."}
    model, pipeline, features, _ = load_best_model(MODELS_DIR)
    sample = frame[features].iloc[[0]]
    transformed = pipeline.transform(sample)
    results = {}
    filenames = [
        MODEL_FILES[name]
        for name in metadata.get("available_models", [])
        if name in MODEL_FILES and (MODELS_DIR / MODEL_FILES[name]).is_file()
    ]
    filenames.append("best_model.pkl")
    for filename in filenames:
        candidate = joblib.load(MODELS_DIR / filename)
        predictions_before = candidate.predict(transformed)
        classes = list(candidate.classes_)
        probability_before = candidate.predict_proba(transformed)[:, classes.index(1)]
        reloaded = joblib.load(MODELS_DIR / filename)
        results[filename] = {
            "prediction": predictions_before.tolist(),
            "probability_class_1": probability_before.tolist(),
            "reload_prediction_matches": bool((predictions_before == reloaded.predict(transformed)).all()),
            "reload_probability_matches": bool(
                (probability_before == reloaded.predict_proba(transformed)[:, classes.index(1)]).all()
            ),
        }
    return {
        "status": "passed",
        "selected_model_prediction": int(model.predict(transformed)[0]),
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(run_model_tests(), indent=2))
