"""Reusable, read-only loaders and structural inspection for raw datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

import pandas as pd

try:
    import geopandas as gpd
except ImportError:  # Keep CSV-only inspection usable if geospatial extras are absent.
    gpd = None


SUPPORTED_TABULAR = {".csv", ".json", ".geojson", ".parquet"}
SUPPORTED_VECTOR = {".geojson", ".gpkg", ".shp"}


def discover_raw_files(raw_dir: Path) -> list[Path]:
    """Return supported source files, excluding repository placeholders."""
    if not raw_dir.exists():
        return []
    files = []
    for path in raw_dir.rglob("*"):
        relative_path = path.relative_to(raw_dir)
        if (
            path.is_file()
            and path.name != ".gitkeep"
            and not any(part.startswith(".") for part in relative_path.parts)
            and (path.suffix.lower() in SUPPORTED_TABULAR or path.suffix.lower() in SUPPORTED_VECTOR)
        ):
            files.append(path)
    return sorted(files)


def load_dataset(path: Path) -> pd.DataFrame:
    """Load one supported source into a DataFrame or GeoDataFrame."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        if path.name.lower().startswith("power_"):
            with path.open(encoding="utf-8-sig") as stream:
                header_lines = 0
                for line in stream:
                    header_lines += 1
                    if line.strip() == "-END HEADER-":
                        break
            return pd.read_csv(path, skiprows=header_lines)
        return pd.read_csv(path)
    if suffix == ".parquet":
        return pd.read_parquet(path)
    if suffix in {".geojson", ".gpkg", ".shp"}:
        if gpd is None:
            raise RuntimeError("GeoPandas is required to load vector datasets.")
        return gpd.read_file(path)
    if suffix == ".json":
        return pd.read_json(path)
    raise ValueError(f"Unsupported dataset format: {path.suffix}")


def inspect_frame(path: Path, frame: pd.DataFrame, relative_to: Path | None = None) -> dict[str, Any]:
    missing = frame.isna().sum()
    try:
        display_path = path.relative_to(relative_to).as_posix() if relative_to else path.name
    except ValueError:
        display_path = path.name
    return {
        "file": display_path,
        "format": path.suffix.lower().lstrip("."),
        "rows": int(frame.shape[0]),
        "columns": int(frame.shape[1]),
        "column_names": [str(column) for column in frame.columns],
        "data_types": {str(key): str(value) for key, value in frame.dtypes.items()},
        "missing_values": {str(key): int(value) for key, value in missing.items() if value},
        "missing_percentages": {
            str(key): round(float(value / len(frame) * 100), 3)
            for key, value in missing.items() if value and len(frame)
        },
        "duplicate_records": int(frame.duplicated().sum()),
        "crs": str(getattr(frame, "crs", None)),
    }


def load_all_datasets(raw_dir: Path) -> tuple[dict[str, pd.DataFrame], list[dict[str, Any]]]:
    """Load every supported file and return frames plus per-file inspection results."""
    frames: dict[str, pd.DataFrame] = {}
    inspections: list[dict[str, Any]] = []
    for path in discover_raw_files(raw_dir):
        try:
            frame = load_dataset(path)
            relative_path = path.relative_to(raw_dir).as_posix()
            frames[relative_path] = frame
            inspections.append(inspect_frame(path, frame, raw_dir))
        except Exception as error:
            inspections.append({
                "file": path.relative_to(raw_dir).as_posix(),
                "error": f"{type(error).__name__}: {error}",
            })
    return frames, inspections


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")
