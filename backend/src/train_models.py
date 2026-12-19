"""Execute Phase 3 training from the validated Phase 2 model dataset."""

from pathlib import Path
import json


BACKEND_DIR = Path(__file__).resolve().parent.parent
DATASET_PATH = BACKEND_DIR / "data" / "processed" / "flood_model_dataset.csv"
DATASET_METADATA_PATH = BACKEND_DIR / "data" / "processed" / "dataset_metadata.json"
DATASET_SOURCE = "data/processed/flood_model_dataset.csv"
MODELS_DIR = BACKEND_DIR / "models"
REPORTS_DIR = BACKEND_DIR / "reports"


def write_status(status: dict) -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    (MODELS_DIR / "model_training_status.json").write_text(
        json.dumps(status, indent=2), encoding="utf-8"
    )


def write_status_report(status: dict) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    dataset_source = Path(status.get("dataset_source", DATASET_PATH.name)).name
    lines = [
        "# Phase 3 model training status",
        "",
        f"- Status: **{status.get('training_status', 'unknown')}**",
        f"- Dataset: `data/processed/{dataset_source}`",
        f"- Reason: {status.get('reason') or 'No failure reported.'}",
        "",
        "## Requirements not satisfied",
        "",
    ]
    requirements = status.get("missing_requirements", [])
    lines.extend(f"- {item}" for item in requirements)
    if not requirements:
        lines.append("- None reported.")
    lines.extend([
        "",
        "Training is only enabled for verified binary flood labels and matched environmental observations. "
        "Missing flood records are never interpreted as confirmed non-flood observations.",
        "",
    ])
    (REPORTS_DIR / "model_evaluation_report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


if __name__ == "__main__":
    required = [
        "Explicit binary flood target containing both 0 and 1 classes",
        "Matched rainfall, elevation, slope, river-distance, and land-cover features",
        "Valid latitude and longitude coordinates for training observations",
    ]
    preprocessing_metadata = {}
    if DATASET_METADATA_PATH.exists():
        try:
            preprocessing_metadata = json.loads(
                DATASET_METADATA_PATH.read_text(encoding="utf-8")
            )
        except (json.JSONDecodeError, OSError) as error:
            status = {
                "training_status": "failed",
                "reason": f"Could not read preprocessing metadata: {error}",
                "dataset_source": DATASET_SOURCE,
                "missing_requirements": required,
            }
            write_status(status)
            write_status_report(status)
            print(json.dumps(status, indent=2))
            raise SystemExit(2)

    if not DATASET_METADATA_PATH.exists():
        training_status = "dataset_unavailable"
        reason = "Preprocessing metadata is unavailable; run python -m src.run_preprocessing first."
    elif preprocessing_metadata.get("data_preparation_status") != "ready_for_modeling":
        training_status = (
            "dataset_unavailable"
            if preprocessing_metadata.get("data_preparation_status") == "dataset_unavailable"
            else "blocked"
        )
        reason = "Preprocessing did not validate the current data for model training."
        required = preprocessing_metadata.get("warnings", required)
    elif not DATASET_PATH.exists() or DATASET_PATH.stat().st_size == 0:
        training_status = "dataset_unavailable"
        reason = f"Training dataset not found or empty: {DATASET_PATH}"
    else:
        training_status = None
        reason = ""

    if training_status is not None:
        status = {
            "training_status": training_status,
            "reason": reason,
            "dataset_source": DATASET_SOURCE,
            "missing_requirements": required,
        }
        write_status(status)
        write_status_report(status)
        print(json.dumps(status, indent=2))
        raise SystemExit(2)

    from .model_training import TrainingBlockedError, train_and_save

    write_status({
        "training_status": "training",
        "reason": "Model training is in progress.",
        "dataset_source": DATASET_SOURCE,
        "missing_requirements": [],
    })
    try:
        metadata = train_and_save(DATASET_PATH, MODELS_DIR, REPORTS_DIR)
    except TrainingBlockedError as error:
        status = {
            "training_status": "blocked",
            "reason": str(error),
            "dataset_source": DATASET_SOURCE,
            "missing_requirements": required,
        }
        write_status(status)
        print(json.dumps(status, indent=2))
        raise SystemExit(2)
    except Exception as error:
        status = {
            "training_status": "failed",
            "reason": f"{type(error).__name__}: {error}",
            "dataset_source": DATASET_SOURCE,
            "missing_requirements": [],
        }
        write_status(status)
        write_status_report(status)
        raise
    else:
        write_status({
            "training_status": "trained",
            "reason": None,
            "dataset_source": str(DATASET_PATH),
            "selected_model": metadata["selected_model"],
            "best_model_file": metadata["best_model_file"],
            "missing_requirements": [],
        })
        print(json.dumps(metadata, indent=2, default=str))
