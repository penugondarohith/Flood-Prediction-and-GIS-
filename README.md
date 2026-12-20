# Flood Prediction and GIS Using Machine Learning

An educational flood susceptibility estimation prototype for Assam, India. The application will eventually combine historical flood observations with rainfall, elevation, river-network and land-cover information to support low, moderate and high susceptibility visualization. It is **not** a real-time flood forecasting or disaster-warning system.

## Phase 1 status

Implemented:

- Flask backend initialization with health and dataset inventory endpoints.
- Vite + React frontend with Tailwind CSS, basic navigation and backend connectivity status.
- Read-only CSV/GeoJSON inspection utility.
- Dataset-source documentation and acquisition guidance.
- Configuration-based project paths and reproducible dependency files.

Not implemented yet: preprocessing, exploratory analysis, training, prediction endpoints, GIS risk layers or the complete dashboard. Those are Phase 2+ work.

## Technology stack

React, Vite, Tailwind CSS, React Router, Axios, React Leaflet, Recharts, Lucide React; Python, Flask, Flask-CORS, Pandas, NumPy, scikit-learn, Matplotlib, Seaborn, GeoPandas, Shapely, Folium and Joblib.

## Architecture

The React client calls the Flask API. The backend keeps immutable source downloads in backend/data/raw/, future derived data in backend/data/processed/, and future serialized models in backend/models/. Phase 1 exposes only project, health and dataset inventory routes.

## Folder structure

backend/
  data/raw/          # local source downloads; see docs/dataset_sources.md
  data/processed/    # generated data; Phase 2+
  models/            # trained models; Phase 2+
  notebooks/         # analysis notebooks
  src/inspect_datasets.py
  app.py
  config.py
  requirements.txt
frontend/
  src/{components,pages,services,layouts,hooks,assets}
  package.json
  vite.config.js
docs/dataset_sources.md

## Setup and execution

### Backend (Windows PowerShell)

    cd backend
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    python app.py

The API runs at http://127.0.0.1:5000.

### Dataset inspection

    python backend/src/inspect_datasets.py

### Frontend

In a second terminal:

    cd frontend
    npm install
    npm run dev

Open the Vite URL, normally http://localhost:5173. The frontend uses VITE_API_URL when set, otherwise http://127.0.0.1:5000.

## Dataset sources

See docs/dataset_sources.md for official pages, formats, attributes, licensing notes, status and a time-boxed acquisition procedure. No source data is fabricated or silently converted into negative flood labels.

## Phase 2 status

Phase 2 preprocessing, geospatial validation, EDA generation, processed-data metadata, and Flask analysis endpoints are implemented. Run the pipeline from the backend directory:

    python -m src.run_preprocessing

Model training remains blocked until source data provide georeferenced flood and confirmed non-flood observations with matched environmental features. See docs/dataset_sources.md for verified local data status and download instructions. The pipeline does not treat an absent flood record as a confirmed non-flood label.

## Phase 3 status

The Logistic Regression and Random Forest training pipeline, evaluation report generation, Joblib persistence, model-status APIs, and React Models page are implemented. Training is currently blocked until a genuine binary Phase 2 model dataset is available. Run:

    python -m src.train_models

Model loading checks can be run with:

    python src/test_models.py


---

## Phase 4: Full-Stack Web Application

### New Backend Modules
- [backend/database/db.py](backend/database/db.py): SQLite persistence (`backend/database/predictions.db`) for `prediction_history`.
- [backend/services/model_service.py](backend/services/model_service.py): Phase 3 model/pipeline loading, input validation, and prediction execution.
- [backend/services/geo_service.py](backend/services/geo_service.py): GeoJSON loading, dashboard statistics, and analytics data aggregation.
- [backend/app.py](backend/app.py): Flask API exposing Phase 1–4 endpoints.

### API Endpoints
- `GET /api/health` — Backend health check.
- `GET /api/dashboard` — Dashboard statistics computed from available GeoJSON and SQLite history.
- `GET /api/flood-locations` — GeoJSON flood-risk locations.
- `POST /api/predict` — Validate environmental inputs, run the Phase 3 model, and save to SQLite.
- `GET /api/prediction-history` — Retrieve saved prediction history.
- `GET /api/model-info` — Model details, evaluation metrics, datasets, and limitations.
- `GET /api/analytics` — Chart-ready distributions, scatter data, and feature importance.

### Running Locally on Windows 11

1. **Start the Flask Backend** (in PowerShell):
   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   python app.py
   ```
   The API runs at `http://127.0.0.1:5000`.

2. **Start the React Frontend** (in a second PowerShell window):
   ```powershell
   cd frontend
   npm run dev
   ```
   The web app runs at `http://localhost:5173`.


---

## Phase 5: Optimization, Security & Deployment

### Performance & Security Enhancements
- **Model Caching**: `backend/services/model_service.py` caches the loaded Joblib model and preprocessing pipeline in memory using a thread-safe lock (`_MODEL_LOCK`).
- **Request Limits & CORS**: `backend/app.py` enforces a 1 MB `MAX_CONTENT_LENGTH` limit and supports `CORS_ORIGINS` / `FRONTEND_ORIGIN` environment variables.
- **Frontend Lazy Loading**: `frontend/src/App.jsx` uses `React.lazy` and `Suspense` for route-level code splitting.

### Deployment Instructions

#### 1. Backend Deployment (Render)
1. Push the repository to GitHub.
2. Create a new **Web Service** on Render pointing to the `backend` root directory.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4` (also defined in `backend/Procfile`).
5. Set Environment Variables (see `backend/.env.example`):
   - `FLASK_DEBUG=false`
   - `FRONTEND_ORIGIN=https://YOUR-VERCEL-APP.vercel.app`
   - `CORS_ORIGINS=https://YOUR-VERCEL-APP.vercel.app`
6. Note on persistence: Render's ephemeral filesystem resets local SQLite (`predictions.db`) on redeploy; attach a Render Persistent Disk or use a managed PostgreSQL database for production history.

#### 2. Frontend Deployment (Vercel)
1. Import the GitHub repository in Vercel and set the Root Directory to `frontend`.
2. Framework Preset: **Vite** (`npm run build`, output `dist`).
3. SPA Routing: Configured in `frontend/vercel.json`.
4. Set Environment Variable (see `frontend/.env.example`):
   - `VITE_API_BASE_URL=https://YOUR-RENDER-BACKEND.onrender.com`


---

## Phase 6: Intelligent Monitoring, Early Warning & Explainable AI

### New Backend Endpoints
- `GET /api/weather?lat=...&lon=...` — Live weather observations and daily rainfall sum from Open-Meteo.
- `GET /api/location-search?q=...` — Location geocoding search via Open-Meteo Geocoding API.
- `POST /api/location-predict` — Location-based flood prediction with automated alert generation.
- `GET /api/alerts` & `POST /api/alerts/acknowledge` — Model-generated flood alerts with duplicate prevention and acknowledgement.
- `GET /api/notifications` — In-app notification history.
- `GET /api/alert-preferences` & `POST /api/alert-preferences` — Notification and risk-threshold preferences.
- `POST /api/explain-prediction` — Explainable AI (SHAP / feature contributions) for individual predictions.
- `GET /api/historical-floods` — Verified historical flood inventory analysis (`India_Flood_Inventory_v3.csv`).
- `GET /api/reports/csv` — Downloadable CSV report of prediction history.

Weather forecasts are requested by the backend only. Successful responses are cached in SQLite for 15 minutes by rounded coordinates and shared by weather, environmental-data, and disaster-response endpoints. Forecast requests are serialized and spaced, retry HTTP 429 responses up to three times (honoring `Retry-After`), and return the last successful cached observation when refresh fails. A backend scheduler refreshes up to 20 recently used coordinates every 15 minutes; the SQLite slot guard prevents duplicate scheduled runs across workers. Set `WEATHER_SCHEDULER_ENABLED=false` to disable it. The Monitoring page fetches weather on entry or when **Refresh Weather** is selected; it does not poll on dashboard renders.


---

## Phase 7: Satellite Monitoring, Data Fusion & Decision Support

### New Backend Endpoints
- `GET /api/satellite/availability` — Sentinel-1 SAR imagery metadata via Copernicus Data Space STAC API.
- `GET /api/flood-extent` — Verified satellite-derived `flood_extent.geojson` (never fabricated).
- `GET /api/environmental-data` — Multi-source environmental data fusion & alignment status.
- `GET /api/impact-assessment` — Nearby infrastructure exposure (hospitals, schools, major roads) via OpenStreetMap Overpass API.
- `POST /api/decision-support` — Structured decision-support report combining verified system data.
- `GET /api/advanced-analytics` — Combined analytics, historical yearly counts, and satellite flood area.
- `GET /api/pipeline/status` & `POST /api/pipeline/run` — Manual environmental processing pipeline status and trigger.


---

## Phase 8: Disaster Response, Shelters & Evacuation Routing

### New Backend Endpoints
- `GET /api/response/dashboard` — Centralized disaster-response summary.
- `GET /api/response/situation-summary` — AI-assisted situation summary & preparedness checklist over verified data.
- `GET /api/emergency/shelters` & `POST /api/emergency/shelters` — SQLite-backed emergency shelter management.
- `GET /api/emergency/resources` & `POST /api/emergency/resources` — SQLite-backed relief resource tracking.
- `POST /api/routes/plan` — Evacuation route planning via OSRM (OpenStreetMap) with spatial safety disclaimers.

## India-only Flood Prediction

The Flood Prediction page uses the isolated `backend/flood_prediction/` service and `GET /api/india-prediction/status`. `POST /api/india-prediction/validate-location` checks points against a bundled WGS84 India boundary derived by dissolving the 733 existing Survey of India district polygons. Predictions remain disabled until an approved India-wide dataset with verified labels and matched environmental features, plus India-specific model artifacts, are installed in the module's own data/model directories. Existing Phase 3 artifacts are not used as a fallback.

## Asia-scope model prediction data

The Overview Dashboard and Flood Risk Map keep observed district flood-area records separate from model predictions. The existing 688-feature `backend/data/processed/flood_locations.geojson` is an observed-data layer and is never counted as model output. Additive APIs expose the overview (`GET /api/dashboard/overview`), model readiness (`GET /api/flood/model-status`), observations (`GET /api/flood/observations`), and current predictions (`GET /api/flood/predictions`); `POST /api/flood/predictions/generate` is gated on validated model and input data. The existing `/api/dashboard` and `/api/flood-locations` endpoints remain available.

Current training and prediction generation are blocked: the local inventory has no valid coordinates or explicit binary target, environmental features are not matched to observations, and no trained model artifacts are installed. Asia-scope training additionally requires the approved boundary at `backend/flood_prediction/data/boundaries/asia_boundary.geojson`. Prediction generation requires feature-complete, timestamped points in `backend/flood_prediction/data/processed/prediction_inputs.geojson`; generated outputs stay in that module directory. Do not treat the district observations or unversioned SQLite history as current predictions.

Run the backend from the `backend` directory with `python app.py`. The model status and missing requirements are available at `http://127.0.0.1:5000/api/flood/model-status`.
