"""Execute Phase 3 training from the Phase 2 model dataset."""

from pathlib import Path
import json

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATASET_PATH = BACKEND_DIR / "data" / "processed" / "flood_model_dataset.csv"
MODELS_DIR = BACKEND_DIR / "models"
REPORTS_DIR = BACKEND_DIR / "reports"


if __name__ == "__main__":
    if not DATASET_PATH.exists() or DATASET_PATH.stat().st_size == 0:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        status = {
            "training_status": "blocked",
            "reason": f"Training dataset not found or empty: {DATASET_PATH}",
            "dataset_source": str(DATASET_PATH),
            "missing_requirements": [
                "Explicit binary flood target with both 0 and 1 classes",
                "Matched rainfall, elevation, slope, river-distance, and land-cover features",
                "Valid latitude and longitude coordinates for training observations",
            ],
        }
        (MODELS_DIR / "model_training_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
        print(json.dumps(status, indent=2))
        raise SystemExit(0)
    from .model_training import TrainingBlockedError, train_and_save
    try:
        metadata = train_and_save(DATASET_PATH, MODELS_DIR, REPORTS_DIR)
    except TrainingBlockedError as error:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        status = {
            "training_status": "blocked",
            "reason": str(error),
            "dataset_source": str(DATASET_PATH),
            "missing_requirements": [
                "Explicit binary flood target with both 0 and 1 classes",
                "Matched rainfall, elevation, slope, river-distance, and land-cover features",
                "Valid latitude and longitude coordinates for training observations",
            ],
        }
        (MODELS_DIR / "model_training_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
        print(json.dumps(status, indent=2))
    else:
        print(json.dumps(metadata, indent=2, default=str))
