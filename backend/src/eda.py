"""EDA summaries and plots generated only from processed observations."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


FEATURES = ["rainfall", "elevation", "slope", "river_distance", "land_cover"]


def _numeric_frame(frame: pd.DataFrame) -> pd.DataFrame:
    columns = [column for column in FEATURES if column in frame.columns]
    return frame[columns].apply(pd.to_numeric, errors="coerce") if columns else pd.DataFrame(index=frame.index)


def _read_csv_or_empty(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def generate_eda(processed_dir: Path, report_dir: Path) -> dict[str, Any]:
    """Write actual summary statistics and charts; write no chart for missing data."""
    report_dir.mkdir(parents=True, exist_ok=True)
    model_path = processed_dir / "flood_model_dataset.csv"
    cleaned_path = processed_dir / "flood_cleaned.csv"
    model = _read_csv_or_empty(model_path)
    cleaned = _read_csv_or_empty(cleaned_path)
    numeric = _numeric_frame(model if not model.empty else cleaned)
    chart_paths: list[str] = []
    if not model.empty and "flood" in model.columns:
        _save_flood_distribution(model, report_dir / "flood_distribution.png")
        chart_paths.append("flood_distribution.png")
    for feature in [name for name in FEATURES if name in numeric.columns]:
        _save_feature_distribution(numeric[feature], feature, report_dir / f"{feature}_distribution.png")
        chart_paths.append(f"{feature}_distribution.png")
    if len(numeric.columns) >= 2 and len(numeric.dropna(how="all")):
        _save_heatmap(numeric, report_dir / "correlation_heatmap.png")
        chart_paths.append("correlation_heatmap.png")
    if not model.empty and "flood" in model.columns:
        _save_feature_comparison(model, numeric.columns, report_dir / "feature_comparison.png")
        chart_paths.append("feature_comparison.png")
    if {"latitude", "longitude"}.issubset(cleaned.columns):
        _save_location_plot(cleaned, report_dir / "geographical_distribution.png")
        chart_paths.append("geographical_distribution.png")
    summary = {
        "record_count": int(len(model) if not model.empty else len(cleaned)),
        "flood_distribution": (
            {str(k): int(v) for k, v in model["flood"].value_counts().sort_index().items()}
            if "flood" in model.columns else {}
        ),
        "feature_statistics": numeric.describe().round(6).to_dict() if not numeric.empty else {},
        "correlation": numeric.corr().round(6).to_dict() if len(numeric.columns) >= 2 else {},
        "charts": chart_paths,
        "insights": _insights(model, numeric),
        "status": "available" if len(chart_paths) else "no_valid_observations",
    }
    (processed_dir / "eda_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


def _save_flood_distribution(frame: pd.DataFrame, path: Path) -> None:
    plt.figure(figsize=(6, 4))
    frame["flood"].value_counts().sort_index().plot(kind="bar", color=["#22c55e", "#ef4444"])
    plt.title("Flood observation distribution")
    plt.xlabel("Flood label (0 = non-flood, 1 = flood)")
    plt.ylabel("Observations")
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def _save_feature_distribution(series: pd.Series, feature: str, path: Path) -> None:
    values = series.dropna()
    if values.empty:
        return
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    sns.histplot(values, kde=True, ax=axes[0])
    axes[0].set_title(f"{feature} distribution")
    axes[0].set_xlabel(feature)
    sns.boxplot(x=values, ax=axes[1])
    axes[1].set_title(f"{feature} box plot")
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close(fig)


def _save_heatmap(frame: pd.DataFrame, path: Path) -> None:
    plt.figure(figsize=(8, 6))
    sns.heatmap(frame.corr(), annot=True, cmap="coolwarm", center=0)
    plt.title("Environmental feature correlation")
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def _save_feature_comparison(frame: pd.DataFrame, features: list[str] | pd.Index, path: Path) -> None:
    if not features:
        return
    selected_features = list(features)
    melted = frame[selected_features + ["flood"]].melt(id_vars="flood", var_name="feature", value_name="value").dropna()
    if melted.empty:
        return
    plt.figure(figsize=(10, 5))
    sns.boxplot(data=melted, x="feature", y="value", hue="flood")
    plt.title("Environmental features by flood label")
    plt.xlabel("Feature")
    plt.ylabel("Value")
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def _save_location_plot(frame: pd.DataFrame, path: Path) -> None:
    points = frame.dropna(subset=["latitude", "longitude"])
    if points.empty:
        return
    plt.figure(figsize=(7, 5))
    plt.scatter(points["longitude"], points["latitude"], s=12, alpha=0.7)
    plt.title("Available geographical observations")
    plt.xlabel("Longitude")
    plt.ylabel("Latitude")
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def _insights(model: pd.DataFrame, numeric: pd.DataFrame) -> list[str]:
    insights: list[str] = []
    if model.empty:
        return ["No valid processed observations were available for EDA."]
    if "flood" in model.columns:
        insights.append(f"Observed label counts are {model['flood'].value_counts().sort_index().to_dict()}.")
    if len(numeric.columns) >= 2:
        insights.append("The correlation matrix was calculated from available numeric environmental features.")
    return insights
