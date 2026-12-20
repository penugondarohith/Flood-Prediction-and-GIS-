# Environmental Flood Detection & Geospatial Prediction (India)

End-to-end environmental flood detection and geospatial risk prediction system covering India, powered by a modular Flask backend, real satellite/environmental data connectors, and the existing React + Leaflet frontend.

**Live Frontend:** https://flood-prediction-and-gis.vercel.app/  
**Repository:** https://github.com/penugondarohith/Flood-Prediction-and-GIS-

## Key Capabilities

- **Module A — Historical Satellite Flood Detection (`sentinel-1-rtc`)**: Matching-orbit pre/post C-band SAR backscatter change detection via Microsoft Planetary Computer STAC, excluding ESA WorldCover 2021 permanent water bodies (class 80). Generated **242 verified flood-extent polygons (576.82 km²)** across documented Indian flood events.
- **Module B — India-wide Flood Risk Prediction**: Trained scikit-learn classification models evaluated with **strict event-grouped holdouts** (`GroupShuffleSplit` + 4-fold `GroupKFold` CV) over **639 verified observations (254 flood=1, 385 confirmed dry=0)** across **10 Indian states** (2018–2024), matched to:
  - **Copernicus DEM GLO-30 COG** elevation (m) & derived metric slope (°)
  - **ESA WorldCover 2021 10 m** land cover
  - **HydroRIVERS v10 Asia** exact metric distance to river (m, EPSG:7755)
  - **NASA POWER `PRECTOTCORR` / Open-Meteo ERA5** daily & rolling 3/7/15/30-day rainfall (mm)
- **Strict Data Integrity**: Zero fabricated labels, zero missing-treated-as-non-flood, zero silent feature imputation, zero hardcoded accuracies or predictions.
- **Preserved Frontend & Separate India Module**: Existing React UI, pages, navigation, charts, GIS maps, and the isolated `flood_prediction/` module remain intact and compatible.

## Documentation

- [Backend Architecture](docs/backend_architecture.md)
- [Dataset Sources & Provenance](docs/dataset_sources.md)
- [Automated Online Data Pipeline](docs/data_pipeline.md)
- [Model Training Methodology](docs/model_training.md)
- [Model Evaluation Summary](docs/model_evaluation.md)
- [REST API Documentation](docs/api_documentation.md)
- [Deployment Guide (Render + Vercel)](docs/deployment_guide.md)
- [Known Limitations & Scientific Caveats](docs/limitations.md)

## Quick Start (Windows PowerShell)

```powershell
# 1. Install backend dependencies & run server
cd backend
pip install -r requirements.txt
$env:FLASK_PORT = "5000"
python app.py

# 2. Run automated data pipeline & training (optional refresh)
python -m scripts.acquire_datasets
python -m scripts.build_training_dataset --pos 35 --neg 35 --grid 160
python -m scripts.validate_datasets
python -m scripts.train_models

# 3. Run unit & integration tests
python -m unittest discover -s tests -v

# 4. Run frontend (separate terminal)
cd ..\frontend
npm.cmd install
npm.cmd run dev
```

## Render Production Deployment

- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
- **Health Check Path:** `/api/health`
