# Known Limitations & Scientific Caveats

1. **Sentinel-1 C-band SAR physics**: SAR detects specular reflection from open standing water. Urban double-bounce (flooded streets between tall buildings), dense forest canopy, and wind-roughened water surfaces can produce false negatives (missed floods).
2. **Spatial resolution mismatch**: Rainfall features come from gridded reanalysis (NASA POWER ~55 km / Open-Meteo ERA5 ~10 km), elevation/slope from Copernicus DEM GLO-30 (~30 m), land cover from ESA WorldCover (10 m), and river proximity from HydroRIVERS Asia vector reaches.
3. **India Flood Inventory v3 coordinates**: All 6,876 IMD records lack exact point latitude/longitude in the source CSV; they represent **positive flood events only** (no non-flood labels) and are never converted into negative labels.
4. **External source availability**:
   - Dartmouth Flood Observatory (`floodobservatory.colorado.edu`) intermittently times out and is reported honestly as unavailable when unreachable.
   - NASA GPM IMERG granule downloads require `EARTHDATA_TOKEN`; metadata search via NASA CMR is public.
   - Global Flood Database raster layers are hosted via Google Earth Engine and require `GEE_PROJECT_ID`.
5. **Not an official warning system**: Model outputs represent statistical flood probability conditioned on environmental variables and historical SAR events across selected Indian floodplains. Always verify official IMD, CWC, and NDMA/SDMA advisories.
