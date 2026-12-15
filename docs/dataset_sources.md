# Dataset Sources — Assam Phase 1

This document records authoritative sources and the practical acquisition status for the prototype. No flood observations or negative samples are fabricated. Files are only considered downloaded when they exist in backend/data/raw/.

| Dataset | Official source | Format / coverage | Useful attributes | Intended use | License / restrictions | Status |
|---|---|---|---|---|---|---|
| India Flood Inventory | [IIT Delhi / Zenodo record 11275211](https://zenodo.org/records/11275211) | Inspect current downloadable CSV/GeoJSON/Shapefile assets; India-wide historical inventory, filter to Assam after inspection | Record/event identifiers, date or year, administrative/geographic fields, geometry where supplied | Historical flood observations and labels | Follow the Zenodo record and asset license; retain citation and attribution | **Manual download required** |
| NASA POWER precipitation | [NASA POWER](https://power.larc.nasa.gov/) | API JSON/CSV; global gridded or point time series | Precipitation variables, date/time, latitude/longitude, API parameter metadata | Rainfall covariates aligned to observed flood dates/locations | NASA POWER data-use and citation guidance applies | **Manual/API extraction required** |
| Copernicus DEM | [Copernicus Data Space Ecosystem](https://dataspace.copernicus.eu/) | Downloadable DEM tiles, typically GeoTIFF; global coverage including Assam | Elevation raster values, tile extent, CRS and resolution | Elevation and terrain derivation | Copernicus Data Space terms and product-specific attribution | **Manual download required; access may require account** |
| HydroRIVERS | [HydroSHEDS HydroRIVERS](https://www.hydrosheds.org/products/hydrorivers) | Vector river network download, commonly shapefile/geodatabase; regional/global products | River geometry, reach identifiers, stream order and network attributes | Distance to river and drainage context | HydroSHEDS license/terms and required attribution | **Manual download required** |
| ESA WorldCover | [ESA WorldCover](https://esa-worldcover.org/) | Global land-cover raster products, commonly GeoTIFF/COG | Land-cover class and raster metadata | Secondary land-cover covariate | ESA WorldCover licence and attribution requirements | **Deferred (secondary priority)** |

## Two-day acquisition procedure

1. Download the India Flood Inventory assets from the Zenodo record and place original files unchanged in backend/data/raw/flood_inventory/.
2. Use the NASA POWER Data Access Viewer or API to request precipitation for the Assam study area and relevant historical period. Save the returned CSV/JSON and request parameters in backend/data/raw/nasa_power/.
3. Download only Copernicus DEM tiles intersecting Assam and the HydroRIVERS product needed for the first analysis. Preserve archives and metadata in their own subdirectories.
4. Defer ESA WorldCover until historical labels, rainfall, elevation and river layers are inspected.
5. Run python backend/src/inspect_datasets.py; never infer non-flooded labels merely because a location has no inventory record. Label construction belongs to Phase 2 and must document sampling assumptions.

## Current verified local status

At project initialization, backend/data/raw/ contains no source dataset files. Therefore no dataset is claimed as downloaded or inspected in this repository.
