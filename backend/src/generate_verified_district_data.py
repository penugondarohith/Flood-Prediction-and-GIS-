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

    matched = output.dropna(subset=["Percent_Flooded_Area"]).copy()
    matched = matched.to_crs(epsg=7755)
    matched["geometry"] = matched.geometry.centroid
    matched = matched.to_crs(epsg=4326)

    def observed_category(value: object) -> str:
        try:
            area = float(value)
        except (TypeError, ValueError):
            return "Low"
        if area >= 5.0:
            return "Very High"
        if area >= 2.0:
            return "High"
        if area >= 1.0:
            return "Moderate"
        return "Low"

    point_output = matched[[
        "district", "state_name", "Dist_Name", "Percent_Flooded_Area",
        "Parmanent_Water", "Corrected_Percent_Flooded_Area", "Human_fatality",
        "Human_injured", "Population", "Mean_Flood_Duration", "geometry",
    ]].rename(columns={
        "district": "location_name",
        "state_name": "state",
        "Dist_Name": "district_name",
    }).copy()
    point_output["location_identifier"] = point_output["location_name"].map(normalize_name)
    point_output["observed_flood_area_percent"] = point_output["Corrected_Percent_Flooded_Area"]
    point_output["observed_flood_area_category"] = point_output["observed_flood_area_percent"].map(observed_category)
    point_output["risk_category"] = point_output["observed_flood_area_category"]
    point_output["data_type"] = "observed_district_flood_area"
    point_output.to_file(PROCESSED_DIR / "flood_locations.geojson", driver="GeoJSON")

    print({
        "processed_features": str(PROCESSED_DIR / "processed_features.csv"),
        "district_geojson": str(PROCESSED_DIR / "district_flood_area.geojson"),
        "district_features": len(joined),
        "district_polygons": len(output),
        "flood_locations_geojson": str(PROCESSED_DIR / "flood_locations.geojson"),
        "flood_location_points": len(matched),
        "coordinates_crs": "EPSG:4326",
    })


if __name__ == "__main__":
    main()
