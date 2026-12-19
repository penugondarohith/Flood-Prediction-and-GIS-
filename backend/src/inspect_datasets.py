"""Read-only inspection utility for CSV and GeoJSON files in backend/data/raw."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
RAW_DATA_DIR = BACKEND_DIR / "data" / "raw"
SUPPORTED = {".csv", ".geojson", ".json"}


def coordinate_ranges(frame: pd.DataFrame) -> dict[str, Any] | None:
    candidates = [("latitude", "longitude"), ("lat", "lon"), ("lat", "lng")]
    normalized = {str(column).strip().lower(): column for column in frame.columns}
    for latitude, longitude in candidates:
        if latitude in normalized and longitude in normalized:
            lat_values = pd.to_numeric(frame[normalized[latitude]], errors="coerce").dropna()
            lon_values = pd.to_numeric(frame[normalized[longitude]], errors="coerce").dropna()
            if not lat_values.empty and not lon_values.empty:
                return {
                    "latitude": [float(lat_values.min()), float(lat_values.max())],
                    "longitude": [float(lon_values.min()), float(lon_values.max())],
                }
    return None


def inspect_csv(path: Path) -> dict[str, Any]:
    return summarize_frame(path, pd.read_csv(path))


def inspect_geojson(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        payload = json.load(stream)
    features = payload.get("features", []) if isinstance(payload, dict) else []
    frame = pd.json_normalize([feature.get("properties", {}) for feature in features])
    summary = summarize_frame(path, frame)
    summary["geometry_types"] = sorted(
        {feature.get("geometry", {}).get("type", "Unknown") for feature in features}
    )
    return summary


def summarize_frame(path: Path, frame: pd.DataFrame) -> dict[str, Any]:
    return {
        "file": str(path),
        "rows": int(frame.shape[0]),
        "columns": int(frame.shape[1]),
        "column_names": [str(column) for column in frame.columns],
        "missing_values": {
            str(key): int(value) for key, value in frame.isna().sum().items() if value
        },
        "duplicate_records": int(frame.duplicated().sum()),
        "coordinate_ranges": coordinate_ranges(frame),
    }


def inspect_all(raw_dir: Path = RAW_DATA_DIR) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for path in sorted(raw_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED:
            continue
        try:
            result = inspect_csv(path) if path.suffix.lower() == ".csv" else inspect_geojson(path)
            results.append(result)
        except Exception as error:
            results.append({"file": str(path), "error": f"{type(error).__name__}: {error}"})
    return results


if __name__ == "__main__":
    print(json.dumps({"raw_directory": str(RAW_DATA_DIR), "datasets": inspect_all()}, indent=2))
