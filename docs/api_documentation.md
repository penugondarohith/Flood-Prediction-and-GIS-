# REST API Documentation

All endpoints return structured JSON responses with appropriate HTTP status codes (`200`, `201`, `400`, `404`, `405`, `409`, `413`, `500`, `502`, `503`).

## System Endpoints
- `GET /` — API health summary & active model status
- `GET /api/health` — Liveness probe
- `GET /api/system/status` — Database, dataset coverage, model status, satellite extent availability
- `GET /api/model-info` — Active model provenance, features, metrics, thresholds, limitations

## Dataset & Pipeline Endpoints
- `GET /api/datasets` — Raw dataset inventory
- `GET /api/datasets/status` — Cached online/local source availability
- `GET /api/datasets/coverage` — Geographic/temporal coverage and source-wise counts
- `GET /api/datasets/quality` — Data quality report JSON
- `POST /api/datasets/acquire` — Live probe of all configured data connectors
- `GET /api/data/summary` · `GET /api/data/status` · `GET /api/data/eda`
- `GET /api/training-data/status`
- `GET /api/pipeline/status` · `POST /api/pipeline/run`

## Training & Model Endpoints
- `POST /api/train` — Run event-grouped ML training & persist validated artifacts
- `GET /api/training/status` · `GET /api/training/history`
- `GET /api/model/evaluation` — Full validation/test metrics, confusion matrix, thresholds
- `GET /api/models/status` · `GET /api/models/metrics` · `GET /api/models/feature-importance`

## Prediction & Explainability Endpoints
- `POST /api/predict` — JSON body: `{ "rainfall", "elevation", "slope", "river_distance", "land_cover", "latitude"?, "longitude"? }`
- `POST /api/location-predict` — Same as `/api/predict` plus strict India-boundary enforcement and alert creation
- `GET /api/prediction-history` — Persisted predictions (SQLite dev / PostgreSQL prod)
- `GET /api/risk-map` — Current validated prediction GeoJSON
- `POST /api/explain-prediction` — SHAP or normalized feature-importance explanation
- `GET /api/india-prediction/status` · `POST /api/india-prediction/validate-location`

## Satellite, Historical & GIS Endpoints
- `GET /api/satellite/availability?lat=&lon=` — Planetary Computer Sentinel-1 RTC query
- `GET /api/satellite/events` — Curated historical Indian flood events catalog
- `GET /api/flood-extent` — Observed Sentinel-1 SAR flood-extent GeoJSON (Module A)
- `GET /api/historical-floods?limit=200` — IMD India Flood Inventory v3 records & yearly trend
- `GET /api/flood-locations` · `GET /api/flood/model-status` · `GET /api/flood/observations` · `GET /api/flood/predictions` · `POST /api/flood/predictions/generate`
- `GET /api/district-risk` · `GET /api/state-risk`

Observation and model-prediction GeoJSON are separate layers. The prediction endpoint only serves outputs validated against the active model metadata; it never converts observed records into predictions. The generate endpoint refreshes predictions when validated feature-complete inputs are installed, otherwise it reports the already-current output or a structured error. Prediction GeoJSON includes the model version, per-location probabilities and calibrated risk category, input date, and generation timestamp when available. `/api/dashboard/overview` reports distinct counts for Low, Moderate, High, and Very High predictions.

## Environmental, Alerts, Analytics & Response Endpoints
- `GET /api/weather?lat=&lon=&refresh=false` · `GET /api/location-search?q=` · `GET /api/environmental-data?lat=&lon=`
- `GET /api/alerts` · `POST /api/alerts/acknowledge` · `GET /api/notifications` · `GET/POST /api/alert-preferences`
- `GET /api/dashboard` · `GET /api/dashboard/overview` · `GET /api/analytics` (includes Plotly traces) · `GET /api/advanced-analytics` · `GET /api/feature-importance` · `GET /api/reports` · `GET /api/reports/csv`
- `GET /api/impact-assessment?lat=&lon=` · `POST /api/decision-support` · `GET /api/response/dashboard` · `GET /api/response/situation-summary` · `GET/POST /api/emergency/shelters` · `GET/POST /api/emergency/resources` · `POST /api/routes/plan`
