# Model Evaluation Report

- **Status:** `trained`
- **Selected model:** **Logistic Regression** (`logistic_regression-india-v1-2026-12-20`)
- **Split strategy:** `event_grouped_spatial_holdout` (zero event leakage)
- **Total verified samples:** 639 (flood=1: 254, confirmed dry=0: 385)
- **Train / Val / Test:** 355 / 107 / 177
- **States covered:** Andhra Pradesh, Assam, Bihar, Gujarat, Kerala, Maharashtra, Odisha, Punjab, Uttar Pradesh, West Bengal
- **Calibrated risk thresholds:** Moderate ≥ 0.273, High ≥ 0.42, Very High ≥ 0.78

## Test Holdout Metrics (Threshold = 0.50)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.6554 | 0.6279 | 0.3750 | 0.4696 | 0.6988 | 0.6159 | 0.1524 | 0.6250 |
| Random Forest | 0.6949 | 1.0000 | 0.2500 | 0.4000 | 0.7722 | 0.7377 | 0.0000 | 0.7500 |
| Gradient Boosting | 0.5989 | 0.5455 | 0.0833 | 0.1446 | 0.6327 | 0.5103 | 0.0476 | 0.9167 |

## Feature Importance (Best Model)

| Feature | Normalized Importance |
|---|---:|
| land_cover | 0.6411 |
| slope | 0.2224 |
| rainfall | 0.0643 |
| river_distance | 0.0492 |
| elevation | 0.0230 |
