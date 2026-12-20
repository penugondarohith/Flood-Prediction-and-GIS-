# Backend Architecture

The rebuilt backend follows a modular, service-oriented Flask architecture designed for real multi-source environmental data ingestion, reproducible ML training, satellite flood detection, and India-wide geospatial risk prediction.

## Folder Structure

```text
backend/
├── app.py                     # Thin Flask app factory, CORS, error handlers, blueprint registration
├── config.py                  # Environment-driven config (SQLite dev / PostgreSQL+PostGIS prod)
├── requirements.txt           # Production & geospatial ML dependencies
├── Procfile                   # Gunicorn WSGI start command for Render
├── .env.example               # Documented environment variables (no secrets)
├── api/                       # Modular Flask blueprints (health, datasets, training, prediction, analytics, weather, historical, satellite, gis, response)
├── data_sources/              # Independent online/local dataset connectors with retry, rate-limiting, caching
├── services/                  # Orchestration services (acquisition, geospatial, preprocessing, feature engineering, label validation, satellite, training, prediction, analytics)
├── models/                    # Domain schemas, ESA WorldCover validation, thread-safe model registry
├── database/                  # SQLite (dev) / PostgreSQL+PostGIS (prod) schema & repository wrappers
├── ml/                        # Event-grouped training, evaluation metrics/plots, model validation, inference
├── flood_prediction/          # Preserved separate India-only boundary & readiness module
├── scripts/                   # Reproducible CLI pipelines (acquire, validate, preprocess, build_training_dataset, train_models)
├── data/
│   ├── raw/                   # Preserved original datasets (git-ignored for large rasters)
│   ├── processed/             # flood_model_dataset.csv, flood_extent.geojson, flood_predictions.geojson, flood_locations.geojson
│   ├── metadata/              # Source status cache & acquisition metadata
│   └── geo/                   # Reference geographical data
├── artifacts/
│   ├── models/                # best_model.joblib, preprocessing_pipeline.joblib, model_metadata.json
│   └── reports/               # model_comparison.json, data_quality_report.json, plots (.png), evaluation report (.md)
└── tests/                     # Unit & integration tests (mocked HTTP + guardrail tests)
```

## Separation of Concerns

- **Module A — Historical Satellite Flood Detection**: Sentinel-1 C-band SAR RTC pre/post change detection (`services/satellite_service.py`) produces verified observed flood extents (`flood_extent.geojson`) while masking permanent water bodies (ESA WorldCover class 80), snow/ice (class 70), and pre-event standing water.
- **Module B — India-wide Flood Risk Prediction**: Trained scikit-learn classification models (`ml/train.py`, `ml/predict.py`) operate strictly on validated environmental features and India boundary checks (`flood_prediction/`, `services/prediction_service.py`).
