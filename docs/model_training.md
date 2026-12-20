# Model Training Methodology

## Data & Label Construction
- **Verified dataset:** `backend/data/processed/flood_model_dataset.csv`
- **Total observations:** 639 (254 SAR-observed flood = `1`, 385 SAR-observed dry land = `0`)
- **States covered (10):** Andhra Pradesh, Assam, Bihar, Gujarat, Kerala, Maharashtra, Odisha, Punjab, Uttar Pradesh, West Bengal
- **Date span:** 2018-08-27 to 2024-09-01 (11 documented Indian flood events)
- **Label rule:** No missing flood records are ever treated as non-flood (`0`). Every negative sample is confirmed dry land from the **same Sentinel-1 SAR RTC scene and orbit** (`post_VV >= -12.0 dB` and `|post_VV - pre_VV| <= 1.5 dB`), excluding permanent water bodies (ESA WorldCover class 80).

## Split Strategy & Leakage Prevention
- **Strict event-grouped holdout (`GroupShuffleSplit` on `event_id`):**
  - Train + Validation (GroupKFold 4-fold CV for model selection & threshold calibration): 462 samples
  - Untouched Test Holdout (completely unseen flood events): 177 samples (72 flood, 105 dry)
- Zero event leakage and zero duplicate pixel leakage between splits.
- Feature scaling (`StandardScaler`) and categorical encoding (`OneHotEncoder(handle_unknown="ignore")`) are fit strictly inside each fold.

## Models Evaluated
1. **Logistic Regression** (`class_weight="balanced"`, `max_iter=1000`)
2. **Random Forest Classifier** (`n_estimators=300`, `max_depth=12`, `min_samples_leaf=3`, `class_weight="balanced_subsample"`)
3. **Gradient Boosting Classifier** (`n_estimators=150`, `max_depth=3`, `learning_rate=0.05`, `subsample=0.85`)
4. **XGBoost Classifier** *(automatically included when `xgboost` is installed)*

## Risk Threshold Calibration
Four-tier probability thresholds (`Low`, `Moderate`, `High`, `Very High`) are calibrated strictly on validation/OOF probabilities using an F-beta (`beta=1.5`) objective that prioritizes flood-detection recall.
