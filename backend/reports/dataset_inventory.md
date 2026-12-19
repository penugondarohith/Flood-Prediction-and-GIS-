# Dataset Inventory

| Dataset | Original Location | Backend Destination | Status |
|---|---|---|---|
| India_Flood_Inventory_v3.csv | Project root | backend/data/raw/flood_inventory/India_Flood_Inventory_v3.csv | Copied; 6876 rows; valid tabular data; 916 Assam rows; latitude/longitude fields are entirely missing |
| District_FloodedArea.csv | Project root | backend/data/raw/flood_inventory/District_FloodedArea.csv | Copied; 732 rows; district-level flooded-area data; no coordinates |
| District_FloodImpact.csv | Project root | backend/data/raw/flood_inventory/District_FloodImpact.csv | Copied; 732 rows; no coordinates |
| POWER_Point...csv | Project root | backend/data/raw/rainfall/POWER_Point...csv | Copied; 1827 rows; valid precipitation/rainfall, temperature, and humidity; location is Hyderabad (17.385, 78.4867), not Assam |
| POWER_Regional...csv | Project root | backend/data/raw/rainfall/POWER_Regional...csv | Copied; 10220 rows; PW precipitable-water field, not matched daily rainfall |
| district_nwic.shp (+ shx/dbf/prj) | district_nwic_shp/ | backend/data/raw/boundaries/ | Copied; 733 polygons; CRS EPSG:7755; must be transformed to WGS84 before GeoJSON use |
| district_nwic.GeoJSON | district_nwic_geojson/ | backend/data/raw/boundaries/district_nwic.GeoJSON | Copied; 733 features; CRS EPSG:7755; must be transformed to EPSG:4326 |
| district_nwic.kmz | Project root | backend/data/raw/boundaries/district_nwic.kmz | Copied; boundary alternative |
| HydroRIVERS_v10_ar.gdb | Project root | backend/data/raw/rivers/HydroRIVERS_v10_ar.gdb | Copied; valid EPSG:4326 MultiLineString layer; dataset bounds are Arctic region and does not cover India |
| RF25_indselect_rfp25.nc | Project root | Not copied | Corrupted/empty: 0 bytes |
| Unconfirmed 684151.crdownload | Project root | Not copied | Incomplete download |
| Unconfirmed 708455.crdownload | Project root | Not copied | Incomplete download |

## Missing for model/GeoJSON generation

- Elevation/DEM raster or elevation column
- HydroRIVERS dataset covering India (the available HydroRIVERS GDB is Arctic coverage)
- Matched daily rainfall for the flood inventory observations
- Valid latitude/longitude values for Assam flood observations
- Explicit binary flood target
- Trained model artifact and metadata

No flood-location GeoJSON or model predictions were fabricated.
