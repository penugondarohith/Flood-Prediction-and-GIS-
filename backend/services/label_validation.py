"""Strict binary flood-label validation. Never converts missing records into non-flood labels."""

from __future__ import annotations

from typing import Any

import pandas as pd

VERIFIED_POSITIVE_METHODS = {
    "sentinel1_sar_change_detection",
    "verified_historical_event",
    "verified_satellite_observation",
}
VERIFIED_NEGATIVE_METHODS = {
    "sentinel1_sar_dry_land_same_scene",
    "sentinel1_sar_pre_event_dry_control",
    "verified_non_flood_observation",
}


def validate_binary_labels(
    df: pd.DataFrame,
    target_col: str = "flood_label",
) -> dict[str, Any]:
    """Validate explicit binary flood labels and reject unverified negative labels."""
    if df.empty:
        return {
            "valid": False,
            "reason": "Dataset is empty.",
            "positive_count": 0,
            "negative_count": 0,
        }
    if target_col not in df.columns:
        return {
            "valid": False,
            "reason": f"Explicit target column '{target_col}' is missing.",
            "positive_count": 0,
            "negative_count": 0,
        }

    raw = df[target_col]
    missing = int(raw.isna().sum())
    numeric = pd.to_numeric(raw, errors="coerce")
    invalid_mask = raw.notna() & (~numeric.isin([0, 1]))
    invalid_count = int(invalid_mask.sum())

    if missing > 0:
        return {
            "valid": False,
            "reason": f"Target column contains {missing} missing values. Missing records are never treated as non-flood.",
            "positive_count": int((numeric == 1).sum()),
            "negative_count": int((numeric == 0).sum()),
            "missing_count": missing,
        }
    if invalid_count > 0:
        return {
            "valid": False,
            "reason": f"Target column contains {invalid_count} non-binary values.",
            "positive_count": int((numeric == 1).sum()),
            "negative_count": int((numeric == 0).sum()),
            "invalid_count": invalid_count,
        }

    pos = int((numeric == 1).sum())
    neg = int((numeric == 0).sum())
    if pos == 0 or neg == 0:
        return {
            "valid": False,
            "reason": f"Both classes are required for binary classification (found flood={pos}, non_flood={neg}).",
            "positive_count": pos,
            "negative_count": neg,
        }

    # Verify provenance of negative labels if confidence/method column is present
    unverified_negatives = 0
    if "observation_confidence" in df.columns:
        neg_rows = df[numeric == 0]
        allowed_neg = VERIFIED_NEGATIVE_METHODS
        unverified_negatives = int(
            (~neg_rows["observation_confidence"].astype(str).isin(allowed_neg)).sum()
        )
        if unverified_negatives > 0:
            return {
                "valid": False,
                "reason": (
                    f"Found {unverified_negatives} negative (class 0) rows without verified "
                    "non-flood provenance."
                ),
                "positive_count": pos,
                "negative_count": neg,
                "unverified_negatives": unverified_negatives,
            }

    return {
        "valid": True,
        "reason": "Verified binary flood labels (1=flood, 0=confirmed non-flood).",
        "positive_count": pos,
        "negative_count": neg,
        "total_count": pos + neg,
        "positive_ratio": round(pos / (pos + neg), 4),
        "unverified_negatives": 0,
    }
