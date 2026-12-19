# Dataset Sources — Assam Flood Model

This guide records the verified local data status and the steps for obtaining the missing training sources. Keep downloaded source files under `backend/data/raw/`; do not commit large rasters or geodatabases.

## Current local status

| Dataset | Status | Notes |
|---|---|---|
| India Flood Inventory | Present | The CSV is readable, but has no valid event coordinates or explicit binary flood target. It cannot alone produce model training labels. |
| HydroRIVERS Asia | Present and verified | The `HydroRIVERS_v10_as.gdb` layer is EPSG:4326 and has river features intersecting the Assam boundary. The Arctic `ar` geodatabase is not suitable for Assam. |
| Copernicus DEM | Incomplete | One valid tile covers 91–92°E, 26–27°N only. More tiles are needed for statewide coverage; slope is derived from the DEM. |
| ESA WorldCover | Incomplete | Only the N24E096 and N27E096 tiles are present. Six additional tiles are linked below for full Assam coverage. |
| Flood labels and coordinates | Missing | The Global Flood Database (GFD) must be queried and exported through Earth Engine. It is not a direct ZIP download. |
| Regional daily rainfall | Missing | Existing point files cover isolated locations; the 2025 regional POWER file contains precipitable water (`PW`), not rainfall. The empty IMD NetCDF file is unusable. |

The existing flood inventory has no valid latitude/longitude values and no confirmed non-flood observations. Do not infer a `0` label from the absence of a flood-inventory record.

## 1. Get georeferenced flood observations from GFD

The [Global Flood Database v1](https://developers.google.com/earth-engine/datasets/catalog/GLOBAL_FLOOD_DB_MODIS_EVENTS_V1) contains mapped flood events from 2000–2018. It is accessed as the Earth Engine collection `GLOBAL_FLOOD_DB/MODIS_EVENTS/V1`, not as a standalone Assam download. Its license is CC BY-NC 4.0; check that those terms fit the intended use.

### Register and open the dataset

1. Sign in to the intended Google account and open [Earth Engine registration](https://console.cloud.google.com/earth-engine).
2. At the Earth Engine welcome screen, choose **I WANT TO REGISTER A NEW PROJECT** if there is no authorized project. Follow the prompts and register it for the appropriate use. If you already have an authorized project, choose the existing-project option instead.
3. After registration is complete, open the [GFD Code Editor example](https://code.earthengine.google.com/?scriptPath=Examples:Datasets/GLOBAL_FLOOD_DB/GLOBAL_FLOOD_DB_MODIS_EVENTS_V1). If the editor asks for a Cloud project, select the one just registered.
4. Run this in the Code Editor to check whether GFD has events overlapping Assam:

```javascript
var assam = ee.Geometry.Rectangle(
  [89.69866, 24.13614, 96.01788, 27.97148], null, false
);
var events = ee.ImageCollection('GLOBAL_FLOOD_DB/MODIS_EVENTS/V1')
  .filterBounds(assam);

print('GFD events overlapping Assam:', events.size());
Map.centerObject(assam, 7);
```

Check the Console count before exporting. If it is zero, this collection has no intersecting event for that geometry, so do not export an empty image.

### Export an event to Google Drive

After confirming the event count is greater than zero, run this test export. It exports the first intersecting event; repeat with the other relevant events for a useful training sample.

```javascript
var event = ee.Image(events.first());
print('Exported event ID:', event.get('id'));

Export.image.toDrive({
  image: event
    .select(['flooded', 'jrc_perm_water', 'clear_perc'])
    .clip(assam),
  description: 'GFD_Assam_test',
  folder: 'GFD_Assam',
  fileNamePrefix: 'GFD_Assam_test',
  region: assam,
  scale: 30,
  maxPixels: 1e13
});
```

Open the **Tasks** tab, click **Run** on the export, and authorize it. When the task completes, download the GeoTIFF from the `GFD_Assam` folder in Google Drive and put it under `backend/data/raw/flood_masks/`.

The `flooded` band records surface-water observations. Exclude permanent water with `jrc_perm_water`, and use `clear_perc` when deciding which dry observations are trustworthy negatives. Preserve each event ID/date when preparing samples.

## 2. Get daily rainfall from NASA POWER

The NASA POWER daily API allows **at most 366 days per request**. A request for 2000–2018 in one URL fails with “Please do not request a time period greater than 366 days.” Download one calendar year at a time instead.

[Direct CSV for 2000](https://power.larc.nasa.gov/api/temporal/daily/regional?parameters=PRECTOTCORR&community=AG&longitude-min=89&longitude-max=97&latitude-min=24&latitude-max=28&start=20000101&end=20001231&format=CSV)

To download each year from 2000 through 2018 in Windows PowerShell, open PowerShell in the repository root and run:

```powershell
$ErrorActionPreference = 'Stop'
$outDir = 'backend\data\raw\rainfall'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

for ($year = 2000; $year -le 2018; $year++) {
    $start = '{0}0101' -f $year
    $end = '{0}1231' -f $year
    $url = 'https://power.larc.nasa.gov/api/temporal/daily/regional?parameters=PRECTOTCORR&community=AG&longitude-min=89&longitude-max=97&latitude-min=24&latitude-max=28&start={0}&end={1}&format=CSV' -f $start, $end
    $outFile = Join-Path $outDir ('POWER_Assam_{0}.csv' -f $year)

    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $outFile

    if (-not (Select-String -Quiet -Path $outFile -Pattern '^LAT,LON,YEAR,DOY,PRECTOTCORR$')) {
        throw "NASA POWER did not return the expected CSV for $year. Check the response in $outFile."
    }

    Write-Host "Downloaded and validated $year"
}
```

Each output is a regional daily grid with `PRECTOTCORR` (corrected precipitation, mm/day), latitude, longitude, year and day-of-year. The grid is coarser than IMD's 0.25° data, but provides spatial coverage rather than one point. If opening a direct link in a browser displays CSV text, use **Save as**; the PowerShell method saves each yearly response directly.

The [IMD 0.25° rainfall page](https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html) is an alternative: select and download individual years there. Do not use the current zero-byte `RF25_indselect_rfp25.nc`.

## Remaining spatial coverage

### Copernicus DEM

Use the [Copernicus DEM AWS registry](https://registry.opendata.aws/copernicus-dem/) or its [STAC catalog](https://copernicus-dem-30m-stac.s3.amazonaws.com/) to obtain the one-degree tiles intersecting the study locations. The existing tile is only the Guwahati-area tile; it does not cover all Assam. A [direct example tile](https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N26_00_E091_00_DEM/Copernicus_DSM_COG_10_N26_00_E091_00_DEM.tif) shows the file layout. Derive slope from the downloaded DEM tiles.

### ESA WorldCover

The following six 10 m tiles are missing from the local folder:

- [N24E087](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N24E087_Map.tif), [N24E090](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N24E090_Map.tif), [N24E093](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N24E093_Map.tif)
- [N27E087](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N27E087_Map.tif), [N27E090](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N27E090_Map.tif), [N27E093](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N27E093_Map.tif)

The 2021 land-cover layer post-dates GFD's 2000–2018 events. Treat it as a current/static susceptibility feature, not as the historical land cover at each event date.

## Before training

All layers must be matched to georeferenced event observations and dates. The final table needs valid coordinates, rainfall, elevation, derived slope, river distance, land cover, and defensible flood (`1`) and observed non-flood (`0`) labels. Downloading source layers alone does not create that model-ready table.
