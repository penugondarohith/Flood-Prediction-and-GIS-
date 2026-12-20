# Automated Online Data Pipeline

```text
Online Public Sources (Sentinel-1 RTC, Copernicus DEM, ESA WorldCover, NASA POWER, Open-Meteo ERA5)
  + Local Verified Vector Sources (HydroRIVERS Asia GDB, Survey of India Boundaries, IMD IFI v3)
        ↓
Data Acquisition Layer (backend/data_sources/*) — retries, rate limits, caching, timeouts
        ↓
Sentinel-1 SAR Pre/Post Change Detection (Module A)
  - Same relative orbit & orbit state required
  - Masks ESA WorldCover permanent water (80), snow/ice (70), pre-event water (< -16 dB)
  - Flood (1): (post_VV - pre_VV <= -3.0 dB) AND (post_VV <= -14.5 dB)
  - Confirmed dry non-flood (0): same-scene land with (post_VV >= -12.0 dB) AND |diff| <= 1.5 dB
        ↓
Environmental Feature Engineering (backend/services/feature_engineering.py)
  - Copernicus DEM GLO-30 COG elevation (m) & 3×3 metric slope (degrees)
  - ESA WorldCover 2021 10 m land-cover class
  - HydroRIVERS v10 Asia metric distance (m) in EPSG:7755 via STRtree
  - NASA POWER PRECTOTCORR / Open-Meteo ERA5 daily, 3d, 7d, 15d, 30d rainfall (mm)
        ↓
Strict Validation & Preprocessing (no silent imputation, no missing → 0)
        ↓
Event-Grouped ML Training & Evaluation (backend/ml/train.py)
        ↓
Model Registry & Flask REST APIs (backend/api/*)
```

## Windows PowerShell Commands

```powershell
cd backend
python -m scripts.acquire_datasets
python -m scripts.build_training_dataset --pos 35 --neg 35 --grid 160
python -m scripts.validate_datasets
python -m scripts.train_models
python -m unittest discover -s tests -v
```
