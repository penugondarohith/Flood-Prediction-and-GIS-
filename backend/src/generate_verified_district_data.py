"""Generate verified district statistics and WGS84 GIS boundaries without fabricated predictions."""

from pathlib import Path
import re

import geopandas as gpd
import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BACKEND_DIR / "data" / "raw"
PROCESSED_DIR = BACKEND_DIR / "data" / "processed"


def normalize_name(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def main() -> None:
    flooded = pd.read_csv(RAW_DIR / "flood_inventory" / "District_FloodedArea.csv")
    impact = pd.read_csv(RAW_DIR / "flood_inventory" / "District_FloodImpact.csv")
    flooded["district_key"] = flooded["Dist_Name"].map(normalize_name)
    impact["district_key"] = impact["Dist_Name"].map(normalize_name)
    joined = flooded.merge(
        impact.drop(columns=["Dist_Name"]),
        on="district_key",
        how="left",
    )
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    joined.to_csv(PROCESSED_DIR / "processed_features.csv", index=False)

    boundary_path = RAW_DIR / "boundaries" / "district_nwic.shp"
    if not boundary_path.exists():
        raise SystemExit(f"District boundary Shapefile not found: {boundary_path}")
    boundaries = gpd.read_file(boundary_path)
    boundaries["district_key"] = boundaries["district"].map(normalize_name)
    output = boundaries.merge(joined, on="district_key", how="left")
    output = output.to_crs(epsg=4326)
    output.to_file(PROCESSED_DIR / "district_flood_area.geojson", driver="GeoJSON")

    print({
        "processed_features": str(PROCESSED_DIR / "processed_features.csv"),
        "district_geojson": str(PROCESSED_DIR / "district_flood_area.geojson"),
        "district_features": len(joined),
        "district_polygons": len(output),
        "coordinates_crs": "EPSG:4326",
    })


if __name__ == "__main__":
    main()
