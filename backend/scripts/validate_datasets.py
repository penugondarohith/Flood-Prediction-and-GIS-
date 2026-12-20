"""Validate raw, processed, and training datasets and print a structured quality report."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import PROCESSED_DATA_DIR
from services.preprocessing_service import preprocess_training_dataframe, save_quality_report


def main() -> None:
    ds_path = PROCESSED_DATA_DIR / "flood_model_dataset.csv"
    if not ds_path.is_file():
        print(json.dumps({"status": "missing", "message": f"{ds_path} not found. Run build_training_dataset.py first."}, indent=2))
        raise SystemExit(1)
    df = pd.read_csv(ds_path)
    _, report = preprocess_training_dataframe(df)
    out = save_quality_report(report)
    print(f"Saved quality report to {out}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
