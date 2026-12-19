# Phase 2 EDA and preprocessing report

## Dataset overview

- Source selected: C:\Users\VvidyasagarM\Downloads\Flood-Prediction-and-GIS--main\Flood-Prediction-and-GIS--main\backend\data\raw\flood_inventory\India_Flood_Inventory_v3.csv
- Raw records: 916
- Processed records: 916
- Preparation status: blocked_for_training

## Available environmental features

None identified from available files.

## Missing values and duplicates

- Missing-value summary: {"counts": {"Animal Fatality": 837, "Area Affected": 916, "Description of Casualties/injured": 736, "District_LGD_Codes": 9, "Districts": 6, "Event Souce ID": 916, "Extent of damage ": 579, "Human Displaced": 888, "Human fatality": 594, "Human injured": 886, "Latitude": 916, "Location": 916, "Longitude": 916, "Main Cause": 5, "Severity": 916}, "percentages": {"Animal Fatality": 91.376, "Area Affected": 100.0, "Description of Casualties/injured": 80.349, "District_LGD_Codes": 0.983, "Districts": 0.655, "Event Souce ID": 100.0, "Extent of damage ": 63.21, "Human Displaced": 96.943, "Human fatality": 64.847, "Human injured": 96.725, "Latitude": 100.0, "Location": 100.0, "Longitude": 100.0, "Main Cause": 0.546, "Severity": 100.0}}
- Exact duplicates removed: 0

## Target availability

{
  "available": false,
  "reason": "No explicit flood target column was found."
}

## Data quality issues and limitations

- Filtered State to Assam records for the configured study region.
- Coordinate columns were present but no valid WGS84 coordinates remained.
- Matched rainfall records aligned with flood observations are unavailable; the current POWER file contains precipitable water, not a daily rainfall feature.
- Elevation/Copernicus DEM data is unavailable.
- HydroRIVERS or river-distance data is unavailable.
- No valid WGS84 latitude/longitude records remain in the available flood inventory.
- No trained Phase 3 model artifact is available; GeoJSON predictions cannot be generated from an ML model.
- A valid binary target and aligned observations are required before model training.

No binary model dataset is exported unless an explicit valid flood target is present. Absence of a historical flood record is not treated as a non-flood observation.

## Recommendations for Phase 3

- Acquire and inspect the India Flood Inventory first.
- Obtain matched rainfall, elevation and river-distance features.
- Establish a documented, scientifically defensible negative-sample source before binary classification.
- Re-run the preprocessing pipeline, then review class balance and spatial leakage risks.

## EDA outputs

- EDA status: no_valid_observations
- Charts generated: None; no valid observations were available.
- Insights: No valid processed observations were available for EDA.
