# Phase 3 Model Evaluation Report

## Current status

Model training is **blocked** because the Phase 2 output backend/data/processed/flood_model_dataset.csv does not exist and the verified Phase 2 dataset contains zero observations.

No Logistic Regression or Random Forest model, metric, probability score, or comparison chart has been fabricated.

## Required before training

- A real processed dataset containing environmental feature columns such as rainfall, elevation, slope, river_distance, and optional land_cover.
- An explicit flood target containing both valid classes: 0 and 1.
- A scientifically defensible source for non-flood observations. Missing flood records must not be converted into class 0.

Once those conditions are met, run:

    python -m src.train_models

The pipeline will create genuine model metadata, evaluation metrics, confusion matrices, feature importance, ROC curves where valid, and Joblib model files.
