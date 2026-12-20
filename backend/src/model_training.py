"""Phase 3 model training, evaluation, persistence, and reporting.

Training is deliberately blocked when Phase 2 does not provide real binary
labels and usable environmental features.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from flood_prediction.geography import validate_asia_coordinates


FEATURE_ORDER = ["rainfall", "elevation", "slope", "river_distance", "land_cover"]
TARGET_COLUMN = "flood"
RANDOM_STATE = 42
LAND_COVER_CODES = {10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100}
CONTINUOUS_FEATURES = ["rainfall", "elevation", "slope", "river_distance"]


class TrainingBlockedError(RuntimeError):
    """Raised when real Phase 2 data is insufficient for honest training."""


@dataclass
class TrainingData:
    frame: pd.DataFrame
    features: list[str]
    target: pd.Series
    split_strategy: str
    groups: pd.Series | None = None


def load_model_dataset(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise TrainingBlockedError(f"Training dataset not found: {path}")
    try:
        frame = pd.read_csv(path)
    except pd.errors.EmptyDataError as error:
        raise TrainingBlockedError(f"Training dataset is empty: {path}") from error
    if frame.empty:
        raise TrainingBlockedError("Training dataset contains zero observations.")
    return frame


def validate_training_data(frame: pd.DataFrame) -> TrainingData:
    missing_features = [feature for feature in FEATURE_ORDER if feature not in frame.columns]
    if missing_features:
        raise TrainingBlockedError(
            "Matched environmental feature columns are missing: " + ", ".join(missing_features)
        )
    available_features = list(FEATURE_ORDER)
    if TARGET_COLUMN not in frame.columns:
        raise TrainingBlockedError("Target column 'flood' is missing.")
    missing_coordinates = [column for column in ("latitude", "longitude") if column not in frame.columns]
    if missing_coordinates:
        raise TrainingBlockedError(
            "Valid geospatial training coordinates are missing: " + ", ".join(missing_coordinates)
        )
    coordinates = frame.loc[frame.index, ["latitude", "longitude"]].apply(pd.to_numeric, errors="coerce")
    valid_coordinates = coordinates["latitude"].between(-90, 90) & coordinates["longitude"].between(-180, 180)
    if not valid_coordinates.all():
        raise TrainingBlockedError("Valid geospatial training coordinates are required for every model observation.")
    clean = frame[available_features + [TARGET_COLUMN]].copy()
    clean = clean.apply(pd.to_numeric, errors="coerce").dropna()
    labels = clean[TARGET_COLUMN]
    if not labels.isin([0, 1]).all():
        raise TrainingBlockedError("Target labels must contain only numeric 0 and 1 values.")
    if labels.nunique() != 2:
        raise TrainingBlockedError("Both flood classes 0 and 1 are required for classification.")
    if len(clean) < 10:
        raise TrainingBlockedError("At least 10 valid observations are required for a stable train/test split.")
    if labels.value_counts().min() < 2:
        raise TrainingBlockedError("Each flood class needs at least two valid observations.")
    land_cover_values = clean["land_cover"]
    valid_integer_codes = land_cover_values.mod(1).eq(0)
    if not valid_integer_codes.all():
        raise TrainingBlockedError("Land-cover observations must use integer ESA WorldCover 2021 class codes.")
    invalid_land_cover = sorted(set(land_cover_values.astype(int)) - LAND_COVER_CODES)
    if invalid_land_cover:
        raise TrainingBlockedError(
            "Land-cover values must be valid ESA WorldCover 2021 class codes; "
            f"unsupported values: {invalid_land_cover}"
        )
    training_coordinates = frame.loc[clean.index, ["latitude", "longitude"]].apply(
        pd.to_numeric,
        errors="coerce",
    )
    try:
        validate_asia_coordinates(
            zip(training_coordinates["latitude"], training_coordinates["longitude"])
        )
    except (OSError, ValueError) as error:
        raise TrainingBlockedError(f"Asia geographic validation failed: {error}") from error
    group_column = next(
        (column for column in ("event_id", "event", "district", "district_name", "admin2") if column in frame.columns),
        None,
    )
    groups = frame.loc[clean.index, group_column] if group_column else None
    if groups is None or groups.isna().any() or groups.nunique() < 2:
        coordinates = frame.loc[clean.index, ["latitude", "longitude"]].apply(pd.to_numeric, errors="coerce")
        groups = (
            coordinates["latitude"].round(1).astype(str)
            + ":"
            + coordinates["longitude"].round(1).astype(str)
        )
        group_column = "0.1-degree coordinate grid"
    strategy = f"grouped split by {group_column}" if groups.nunique() >= 2 else "stratified random split"
    if groups.nunique() < 2:
        groups = None
    return TrainingData(clean, available_features, clean[TARGET_COLUMN].astype("int8"), strategy, groups)


def split_data(data: TrainingData) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, str]:
    x = data.frame[data.features]
    y = data.target
    if data.groups is not None and data.groups.nunique() >= 2:
        for seed in range(RANDOM_STATE, RANDOM_STATE + 50):
            splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
            train_index, test_index = next(splitter.split(x, y, data.groups))
            y_train, y_test = y.iloc[train_index], y.iloc[test_index]
            if y_train.nunique() == 2 and y_test.nunique() == 2:
                return (
                    x.iloc[train_index],
                    x.iloc[test_index],
                    y_train,
                    y_test,
                    data.split_strategy,
                )
        raise TrainingBlockedError(
            "Could not create an event/geography-held-out split containing both flood classes."
        )
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )
    return x_train, x_test, y_train, y_test, data.split_strategy


def build_preprocessing_pipeline() -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("continuous", StandardScaler(), CONTINUOUS_FEATURES),
            ("land_cover", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["land_cover"]),
        ],
        sparse_threshold=0.0,
        verbose_feature_names_out=False,
    )


def build_models() -> dict[str, Any]:
    models = {
        "Logistic Regression": LogisticRegression(
            max_iter=1000, class_weight="balanced", random_state=RANDOM_STATE
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=100, random_state=RANDOM_STATE, class_weight="balanced"
        ),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=8, min_samples_leaf=2, random_state=RANDOM_STATE, class_weight="balanced"
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            n_estimators=100, learning_rate=0.05, max_depth=3, random_state=RANDOM_STATE
        ),
    }
    try:
        from xgboost import XGBClassifier
    except ImportError:
        pass
    else:
        models["XGBoost"] = XGBClassifier(
            n_estimators=100,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=RANDOM_STATE,
            eval_metric="logloss",
        )
    return models


def evaluate_model(model: Any, x_test: Any, y_test: pd.Series) -> dict[str, Any]:
    predictions = model.predict(x_test)
    classes = list(model.classes_)
    if 1 not in classes:
        raise TrainingBlockedError("A trained classifier does not expose the positive flood class.")
    probabilities = model.predict_proba(x_test)[:, classes.index(1)]
    metrics: dict[str, Any] = {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
        "f1_score": float(f1_score(y_test, predictions, zero_division=0)),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=[0, 1]).tolist(),
        "classification_report": classification_report(y_test, predictions, labels=[0, 1], zero_division=0, output_dict=True),
        "probability_class_1": probabilities.tolist(),
    }
    metrics["roc_auc"] = float(roc_auc_score(y_test, probabilities)) if y_test.nunique() == 2 else None
    return metrics


def _model_score(metrics: dict[str, Any]) -> tuple[float, float, float, float]:
    return (
        metrics["recall"],
        metrics["f1_score"],
        metrics["roc_auc"] if metrics["roc_auc"] is not None else float("-inf"),
        metrics["precision"],
    )


def train_and_save(dataset_path: Path, models_dir: Path, reports_dir: Path) -> dict[str, Any]:
    frame = load_model_dataset(dataset_path)
    data = validate_training_data(frame)
    x_train, x_test, y_train, y_test, split_strategy = split_data(data)
    if y_train.nunique() != 2 or y_test.nunique() != 2:
        raise TrainingBlockedError("The selected held-out split does not contain both classes.")
    preprocessing_pipeline = build_preprocessing_pipeline()
    x_train_processed = preprocessing_pipeline.fit_transform(x_train)
    x_test_processed = preprocessing_pipeline.transform(x_test)
    models = build_models()
    evaluations: dict[str, Any] = {}
    models_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    try:
        dataset_source = dataset_path.resolve().relative_to(models_dir.resolve().parent).as_posix()
    except ValueError:
        dataset_source = dataset_path.name
    for name, model in models.items():
        model.fit(x_train_processed, y_train)
        evaluations[name] = evaluate_model(model, x_test_processed, y_test)
        filename = {
            "Logistic Regression": "logistic_model.pkl",
            "Random Forest": "random_forest.pkl",
            "Decision Tree": "decision_tree.pkl",
            "Gradient Boosting": "gradient_boosting.pkl",
            "XGBoost": "xgboost_model.pkl",
        }[name]
        joblib.dump(model, models_dir / filename)
    best_name = max(evaluations, key=lambda name: _model_score(evaluations[name]))
    best_filename = {
        "Logistic Regression": "logistic_model.pkl",
        "Random Forest": "random_forest.pkl",
        "Decision Tree": "decision_tree.pkl",
        "Gradient Boosting": "gradient_boosting.pkl",
        "XGBoost": "xgboost_model.pkl",
    }[best_name]
    joblib.dump(models[best_name], models_dir / "best_model.pkl")
    transformed_features = list(preprocessing_pipeline.get_feature_names_out())
    metadata = {
        "training_status": "trained",
        "selected_model": best_name,
        "model_type": type(models[best_name]).__name__,
        "training_date_utc": datetime.now(timezone.utc).isoformat(),
        "input_features": data.features,
        "feature_columns": data.features,
        "transformed_feature_names": transformed_features,
        "target_column": TARGET_COLUMN,
        "training_record_count": int(len(x_train)),
        "testing_record_count": int(len(x_test)),
        "total_valid_record_count": int(len(data.frame)),
        "class_distribution": {
            str(label): int(count) for label, count in data.target.value_counts().sort_index().items()
        },
        "class_imbalance_ratio": float(
            data.target.value_counts().max() / data.target.value_counts().min()
        ),
        "validation_strategy": split_strategy,
        "dataset_source": dataset_source,
        "geographic_scope": "Asia, including India",
        "geographic_scope_validated": True,
        "metrics": evaluations,
        "best_model_file": best_filename,
        "preprocessing_pipeline_file": "preprocessing_pipeline.pkl",
        "feature_importance": _feature_importance(models["Random Forest"], transformed_features),
        "available_models": list(models),
    }
    joblib.dump(preprocessing_pipeline, models_dir / "preprocessing_pipeline.pkl")
    (models_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2, default=str), encoding="utf-8")
    pd.DataFrame([
        {"model": name, **{key: value for key, value in metrics.items() if key in ("accuracy", "precision", "recall", "f1_score", "roc_auc")}}
        for name, metrics in evaluations.items()
    ]).to_csv(reports_dir / "model_evaluation.csv", index=False)
    _write_evaluation_report(metadata, reports_dir / "model_evaluation_report.md")
    _save_figures(
        evaluations,
        models,
        transformed_features,
        x_test_processed,
        y_test,
        reports_dir / "figures",
    )
    return metadata


def _feature_importance(model: Any, features: list[str]) -> dict[str, float]:
    values = getattr(model, "feature_importances_", [])
    return {feature: float(value) for feature, value in zip(features, values)}


def _save_figures(
    evaluations: dict[str, Any],
    models: dict[str, Any],
    features: list[str],
    x_test: Any,
    y_test: pd.Series,
    figure_dir: Path,
) -> None:
    figure_dir.mkdir(parents=True, exist_ok=True)
    names = list(evaluations)
    metric_names = ["accuracy", "precision", "recall", "f1_score"]
    values = [[evaluations[name][metric] for name in names] for metric in metric_names]
    plt.figure(figsize=(9, 5))
    pd.DataFrame(values, index=metric_names, columns=names).plot(kind="bar")
    plt.title("Model performance comparison")
    plt.ylabel("Score")
    plt.ylim(0, 1)
    plt.tight_layout()
    plt.savefig(figure_dir / "model_performance_comparison.png", dpi=150)
    plt.close()
    for name in names:
        plt.figure(figsize=(4, 4))
        sns.heatmap(evaluations[name]["confusion_matrix"], annot=True, fmt="d", cmap="Blues", cbar=False)
        plt.title(f"{name} confusion matrix")
        plt.xlabel("Predicted label")
        plt.ylabel("True label")
        plt.tight_layout()
        filename = name.lower().replace(" ", "_") + "_confusion_matrix.png"
        plt.savefig(figure_dir / filename, dpi=150)
        plt.close()
    forest = models.get("Random Forest")
    if forest is not None:
        importances = _feature_importance(forest, features)
        pd.Series(importances).sort_values().plot(
            kind="barh", figsize=(7, 4), title="Random Forest feature importance"
        )
        plt.xlabel("Importance")
        plt.tight_layout()
        plt.savefig(figure_dir / "random_forest_feature_importance.png", dpi=150)
        plt.close()
    if any(evaluations[name]["roc_auc"] is not None for name in names):
        plt.figure(figsize=(6, 5))
        for name in names:
            if evaluations[name]["roc_auc"] is None:
                continue
            probabilities = evaluations[name]["probability_class_1"]
            false_positive, true_positive, _ = roc_curve(y_test, probabilities)
            plt.plot(false_positive, true_positive, label=f"{name} (AUC={evaluations[name]['roc_auc']:.3f})")
        plt.plot([0, 1], [0, 1], "--", color="grey")
        plt.title("ROC curve")
        plt.xlabel("False positive rate")
        plt.ylabel("True positive rate")
        plt.legend()
        plt.tight_layout()
        plt.savefig(figure_dir / "roc_curve.png", dpi=150)
        plt.close()


def _write_evaluation_report(metadata: dict[str, Any], path: Path) -> None:
    model_names = list(metadata["metrics"])
    metric_names = ("accuracy", "precision", "recall", "f1_score", "roc_auc")
    lines = [
        "# Phase 3 model evaluation report",
        "",
        f"- Dataset: {metadata['dataset_source']}",
        f"- Features: {', '.join(metadata['input_features'])}",
        f"- Target: {metadata['target_column']}",
        f"- Split: {metadata['validation_strategy']}",
        f"- Training records: {metadata['training_record_count']}",
        f"- Testing records: {metadata['testing_record_count']}",
        "",
        f"## Selected model: {metadata['selected_model']}",
        "",
        "Selection prioritizes recall, then F1-score, ROC-AUC and precision because missed flood observations are costly.",
        "",
        "| Metric | " + " | ".join(model_names) + " |",
        "|" + "|".join(["---"] + [":---:" for _ in model_names]) + "|",
    ]
    for metric in metric_names:
        values = [metadata["metrics"][name].get(metric) for name in model_names]
        lines.append(f"| {metric} | " + " | ".join(str(value) for value in values) + " |")
    lines.extend([
        "",
        "## Limitations",
        "",
        "- Scores are estimates from held-out data and are not calibrated probabilities unless calibration is separately evaluated.",
        "- A random split is weaker than event- or geography-held-out validation when no usable grouping column exists.",
        "- Feature importance is associational, not causal.",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
