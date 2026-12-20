# Deployment Guide (Render Backend + Vercel Frontend)

## Backend (Render)

- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
- **Health Check Path:** `/api/health`

### Required / Recommended Environment Variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL (+ PostGIS) connection string for production persistence (defaults to SQLite locally) |
| `PERSISTENT_DATA_ROOT` | Mount path of Render Persistent Disk (e.g., `/var/data`) so datasets, model artifacts, and reports survive redeploys |
| `FRONTEND_ORIGIN` | `https://flood-prediction-and-gis.vercel.app` |
| `CORS_ORIGINS` | Comma-separated allowed origins |
| `WEATHER_SCHEDULER_ENABLED` | `true` or `false` |
| `EARTHDATA_TOKEN` | *(Optional)* Required only for NASA GPM IMERG granule downloads |
| `COPERNICUS_CLIENT_ID` / `COPERNICUS_CLIENT_SECRET` | *(Optional)* Copernicus CDSE credentials (Planetary Computer S1-RTC works without auth) |
| `GEE_PROJECT_ID` | *(Optional)* Google Earth Engine project ID |

## Frontend (Vercel)

- **Root Directory:** `frontend`
- **Build Command:** `npm run build`
- **Environment Variable:** `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`
- Deploy the backend and frontend from the same project revision. Verify `GET /api/flood/predictions` and `GET /api/flood/model-status` on the Render URL after deploy; a healthy `/api/health` alone does not confirm the prediction routes are deployed.

## Local Windows PowerShell Run

```powershell
# Backend
cd backend
pip install -r requirements.txt
$env:FLASK_PORT = "5000"
python app.py

# Frontend (new terminal)
cd frontend
npm.cmd install
npm.cmd run dev
```

## Persistence Notice

Render's ephemeral local filesystem resets across deployments. Mount a Persistent Disk (setting `PERSISTENT_DATA_ROOT=/var/data`) or store trained artifacts and raw datasets in object storage (S3/R2/GCS), and use managed PostgreSQL with PostGIS via `DATABASE_URL` for prediction history, alerts, shelters, and training run logs.
