# Model Evaluation Summary

All metrics below are **real, unfabricated** results evaluated on **177 samples from completely unseen held-out Indian flood events** (`72` flood=1, `105` confirmed dry=0).

- **Selected model (by 4-fold GroupKFold CV composite score):** `Logistic Regression` (`logistic_regression-india-v1-2026-12-20`)
- **Calibrated risk thresholds (OOF):** Moderate ≥ `0.273`, High ≥ `0.420`, Very High ≥ `0.780`

## Held-Out Test Event Metrics (Threshold = 0.50)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.6554 | 0.6279 | 0.3750 | 0.4696 | 0.6988 | 0.6159 | 0.1524 | 0.6250 |
| Random Forest | 0.6949 | 1.0000 | 0.2500 | 0.4000 | 0.7722 | 0.7377 | 0.0000 | 0.7500 |
| Gradient Boosting | 0.5989 | 0.5455 | 0.0833 | 0.1446 | 0.6327 | 0.5103 | 0.0476 | 0.9167 |

## Normalized Feature Importance (Active Model)

| Feature | Importance |
|---|---:|
| `land_cover` | 0.6411 |
| `slope` | 0.2224 |
| `rainfall` | 0.0643 |
| `river_distance` | 0.0492 |
| `elevation` | 0.0230 |

## Generated Artifacts
- `backend/artifacts/models/best_model.joblib`
- `backend/artifacts/models/preprocessing_pipeline.joblib`
- `backend/artifacts/models/model_metadata.json`
- `backend/artifacts/reports/model_comparison.json`
- `backend/artifacts/reports/confusion_matrix.png`
- `backend/artifacts/reports/roc_pr_curves.png`
- `backend/artifacts/reports/feature_importance.png`
- `backend/artifacts/reports/model_evaluation_report.md`
