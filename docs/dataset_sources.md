# Dataset Sources & Provenance

| Dataset | Official URL | Variables & Units | Spatial / Temporal Coverage | Auth Required | License |
|---|---|---|---|---|---|
| **Sentinel-1 SAR RTC** (Microsoft Planetary Computer) | https://planetarycomputer.microsoft.com/dataset/sentinel-1-rtc | VV / VH backscatter (converted to dB) | Global land, 10–30 m, 2014–present | No (public SAS token) | CC-BY 4.0 / Copernicus |
| **Copernicus DEM GLO-30 COG** (AWS S3) | https://copernicus-dem-30m.s3.amazonaws.com/ | Elevation (m); slope (degrees, derived) | Global incl. 100% India, ~30 m | No | Free public access |
| **ESA WorldCover 2021 v200** (AWS S3) | https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ | Land-cover class codes (10–100) | Global incl. 100% India, 10 m, 2021 | No | CC-BY 4.0 |
| **HydroRIVERS v10 Asia** (HydroSHEDS) | https://www.hydrosheds.org/products/hydrorivers | River centerlines, flow order, discharge; metric distance (m) | Asia incl. 100% India (1,428,959 reaches) | No (local GDB) | Free academic/non-commercial |
| **NASA POWER Daily API** | https://power.larc.nasa.gov/api/temporal/daily/point | `PRECTOTCORR` daily & 3/7/15/30d rainfall (mm) | Global, 0.5°×0.625°, 1981–present | No | Public Domain |
| **Open-Meteo ERA5 Archive & Forecast** | https://archive-api.open-meteo.com/v1/archive | `precipitation_sum` daily & rolling windows + 7-day forecast (mm) | Global, ~9–11 km, 1940–present | No | CC-BY 4.0 |
| **NASA GPM IMERG (CMR Metadata)** | https://gpm.nasa.gov/data/imerg | `GPM_3IMERGDF` daily rainfall (mm/day) | Global 60°S–60°N, 0.1°, 2000–present | Yes (`EARTHDATA_TOKEN`) for granule download | NASA Open Data |
| **SRTM / AWS Terrarium DEM** | https://s3.amazonaws.com/elevation-tiles-prod/geotiff | Elevation GeoTIFF tiles (secondary fallback) | Global incl. India | No | Open Data |
| **India Flood Inventory v3 (IMD)** | Local repo (`India_Flood_Inventory_v3.csv`) | Historical flood events (class 1 only), 1967–2023 | 6,876 IMD records across India | No | Preserved project dataset |
| **Survey of India District Boundaries** | Local repo (`district_nwic.shp`, `india_boundary.geojson`) | 733 district polygons + India union boundary | India (EPSG:7755 → EPSG:4326) | No | Preserved project dataset |
| **Dartmouth Flood Observatory** | https://floodobservatory.colorado.edu/Version3/FloodArchive.xlsx | Global major flood events (1985–present) | Global (endpoint intermittently times out; handled gracefully) | No | Academic research |
| **Global Flood Database** | https://global-flood-database.cloudtostreet.ai/ | MODIS 250 m satellite flood maps (2000–2018) | Global (raster export requires GEE) | Optional GEE | CC-BY 4.0 |

## ESA WorldCover 2021 Class Encoding

| Code | Category |
|---|---|
| 10 | Tree cover |
| 20 | Shrubland |
| 30 | Grassland |
| 40 | Cropland |
| 50 | Built-up |
| 60 | Bare / sparse vegetation |
| 70 | Snow and ice |
| 80 | Permanent water bodies |
| 90 | Herbaceous wetland |
| 95 | Mangroves |
| 100 | Moss and lichen |
