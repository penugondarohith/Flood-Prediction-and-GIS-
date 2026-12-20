"""Re-run strict preprocessing and generate dataset_metadata.json & data_quality_report.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import PROCESSED_DATA_DIR
from services.preprocessing_service import preprocess_training_dataframe, save_dataset_metadata, save_quality_report


def main() -> None:
    raw_sar = PROCESSED_DATA_DIR / "sar_enriched_observations.csv"
    if not raw_sar.is_file():
        print(json.dumps({"status": "missing", "message": f"{raw_sar} not found. Run build_training_dataset.py first."}, indent=2))
        raise SystemExit(1)
    df = pd.read_csv(raw_sar)
    cleaned, report = preprocess_training_dataframe(df)
    cleaned.to_csv(PROCESSED_DATA_DIR / "flood_model_dataset.csv", index=False)
    save_dataset_metadata(report)
    save_quality_report(report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
