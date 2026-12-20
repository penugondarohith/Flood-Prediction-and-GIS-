"""Evaluation metrics, diagnostics, and plots for flood detection models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray | None = None,
) -> dict[str, Any]:
    """Compute comprehensive binary classification metrics including FPR and FNR."""
    y_true_arr = np.asarray(y_true, dtype=int)
    y_pred_arr = np.asarray(y_pred, dtype=int)

    cm = confusion_matrix(y_true_arr, y_pred_arr, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    roc_auc = None
    pr_auc = None
    if y_prob is not None and len(np.unique(y_true_arr)) == 2:
        try:
            roc_auc = round(float(roc_auc_score(y_true_arr, y_prob)), 4)
        except ValueError:
            roc_auc = None
        try:
            pr_auc = round(float(average_precision_score(y_true_arr, y_prob)), 4)
        except ValueError:
            pr_auc = None

    return {
        "accuracy": round(float(accuracy_score(y_true_arr, y_pred_arr)), 4),
        "precision": round(float(precision_score(y_true_arr, y_pred_arr, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true_arr, y_pred_arr, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true_arr, y_pred_arr, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true_arr, y_pred_arr, zero_division=0)), 4),
        "roc_auc": roc_auc,
        "pr_auc": pr_auc,
        "fpr": round(float(fpr), 4),
        "fnr": round(float(fnr), 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "support": {"negative": tn + fp, "positive": fn + tp, "total": tn + fp + fn + tp},
    }


def calibrate_risk_thresholds(y_val: np.ndarray, y_val_prob: np.ndarray) -> dict[str, float]:
    """Derive 4-tier probability thresholds (Low / Moderate / High / Very High) on validation set."""
    y_val_arr = np.asarray(y_val, dtype=int)
    probs = np.asarray(y_val_prob, dtype=float)
    if len(np.unique(y_val_arr)) < 2 or probs.size == 0:
        return {"moderate": 0.35, "high": 0.60, "very_high": 0.80}

    # Optimal F1 threshold anchored for flood-detection recall sensitivity
    prec, rec, thr = precision_recall_curve(y_val_arr, probs)
    if thr.size == 0:
        return {"moderate": 0.35, "high": 0.60, "very_high": 0.80}
    # Weighted F-beta (beta=1.5 favors recall to minimize missed floods)
    beta2 = 1.5 ** 2
    denom = beta2 * prec[:-1] + rec[:-1]
    fbeta = np.where(denom > 0, (1 + beta2) * prec[:-1] * rec[:-1] / denom, 0.0)
    best_thr = float(thr[int(np.argmax(fbeta))])
    high_thr = min(max(best_thr, 0.35), 0.78)
    mod_thr = round(max(0.15, high_thr * 0.65), 3)
    vhigh_thr = round(min(0.95, max(high_thr + 0.18, 0.78)), 3)
    return {
        "moderate": mod_thr,
        "high": round(high_thr, 3),
        "very_high": vhigh_thr,
    }


def save_confusion_matrix_plot(cm_dict: dict[str, int], model_name: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mat = np.array([[cm_dict["tn"], cm_dict["fp"]], [cm_dict["fn"], cm_dict["tp"]]])
    fig, ax = plt.subplots(figsize=(5, 4))
    im = ax.imshow(mat, cmap="Blues")
    fig.colorbar(im, ax=ax)
    ax.set_xticks([0, 1], labels=["Non-Flood (0)", "Flood (1)"])
    ax.set_yticks([0, 1], labels=["Non-Flood (0)", "Flood (1)"])
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Observed (SAR)")
    ax.set_title(f"Confusion Matrix — {model_name} (Test Holdout)")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(mat[i, j]), ha="center", va="center", color="black", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def save_roc_pr_plot(
    y_test: np.ndarray,
    probs_by_model: dict[str, np.ndarray],
    out_path: Path,
) -> None:
    if len(np.unique(y_test)) < 2 or not probs_by_model:
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2))
    for name, probs in probs_by_model.items():
        fpr, tpr, _ = roc_curve(y_test, probs)
        auc = roc_auc_score(y_test, probs)
        ax1.plot(fpr, tpr, label=f"{name} (AUC={auc:.3f})")

        prec, rec, _ = precision_recall_curve(y_test, probs)
        ap = average_precision_score(y_test, probs)
        ax2.plot(rec, prec, label=f"{name} (PR-AUC={ap:.3f})")

    ax1.plot([0, 1], [0, 1], "k--", linewidth=0.8)
    ax1.set_title("ROC Curves (Spatial/Event Holdout)")
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate (Recall)")
    ax1.legend(loc="lower right", fontsize=8)

    ax2.set_title("Precision-Recall Curves (Test Holdout)")
    ax2.set_xlabel("Recall")
    ax2.set_ylabel("Precision")
    ax2.legend(loc="lower left", fontsize=8)

    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def save_feature_importance_plot(importance: dict[str, float], model_name: str, out_path: Path) -> None:
    if not importance:
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    items = sorted(importance.items(), key=lambda kv: kv[1], reverse=False)
    labels = [k for k, _ in items]
    vals = [v for _, v in items]
    fig, ax = plt.subplots(figsize=(6.5, max(3.5, len(labels) * 0.45)))
    ax.barh(labels, vals, color="#2563eb")
    ax.set_xlabel("Aggregated Importance / |Coefficient|")
    ax.set_title(f"Feature Importance — {model_name}")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
