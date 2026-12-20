"""Feature engineering service matching real rainfall, DEM elevation, slope, river distance, and land cover."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

import pandas as pd

from data_sources.copernicus_dem import CopernicusDemConnector
from data_sources.esa_worldcover import EsaWorldCoverConnector
from data_sources.hydrorivers import HydroRiversConnector
from data_sources.nasa_power import NasaPowerConnector
from data_sources.open_meteo import OpenMeteoRainfallConnector
from models.schemas import ESA_WORLDCOVER_CLASSES

LOGGER = logging.getLogger(__name__)


class FeatureEngineeringService:
    def __init__(self) -> None:
        self.power = NasaPowerConnector()
        self.open_meteo = OpenMeteoRainfallConnector()
        self.dem = CopernicusDemConnector()
        self.worldcover = EsaWorldCoverConnector()
        self.rivers = HydroRiversConnector()

    def enrich_point_features(
        self,
        latitude: float,
        longitude: float,
        event_date: str | date,
        prefer_open_meteo_for_rain: bool = False,
    ) -> dict[str, Any]:
        """Fetch real environmental features for a single (lat, lon, date) observation."""
        dem_res = self.dem.sample_elevation_and_slope(latitude, longitude)
        lc_res = self.worldcover.sample_land_cover(latitude, longitude)
        riv_res = self.rivers.distances_to_nearest_river_m([(latitude, longitude)])[0]

        rain_res: dict[str, Any] = {}
        rain_err = None
        providers = (
            (self.open_meteo.fetch_historical_windows, self.power.fetch_rainfall_windows)
            if prefer_open_meteo_for_rain
            else (self.power.fetch_rainfall_windows, self.open_meteo.fetch_historical_windows)
        )
        for fn in providers:
            try:
                rain_res = fn(latitude, longitude, event_date)
                if rain_res.get("rainfall") is not None:
                    break
            except Exception as exc:
                rain_err = str(exc)

        lc_code = lc_res.get("land_cover")
        return {
            "latitude": round(float(latitude), 6),
            "longitude": round(float(longitude), 6),
            "event_date": str(event_date)[:10],
            "rainfall": rain_res.get("rainfall"),
            "rainfall_3d": rain_res.get("rainfall_3d"),
            "rainfall_7d": rain_res.get("rainfall_7d"),
            "rainfall_15d": rain_res.get("rainfall_15d"),
            "rainfall_30d": rain_res.get("rainfall_30d"),
            "historical_rainfall": rain_res.get("historical_rainfall"),
            "rainfall_source": rain_res.get("source"),
            "elevation": dem_res.get("elevation_m"),
            "slope": dem_res.get("slope_deg"),
            "elevation_source": dem_res.get("source"),
            "river_distance": riv_res.get("river_distance_m"),
            "river_source": riv_res.get("source"),
            "nearest_ord_flow": riv_res.get("nearest_ord_flow"),
            "land_cover": lc_code,
            "land_cover_label": ESA_WORLDCOVER_CLASSES.get(lc_code) if lc_code is not None else None,
            "land_cover_source": lc_res.get("source"),
            "errors": {
                k: v
                for k, v in {
                    "rainfall": rain_err if rain_res.get("rainfall") is None else None,
                    "dem": dem_res.get("error"),
                    "land_cover": lc_res.get("error"),
                    "river": riv_res.get("error"),
                }.items()
                if v
            },
        }

    def enrich_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Batch-enrich a DataFrame containing latitude, longitude, and event_date.

        Groups DEM and WorldCover reads by tile and HydroRIVERS reads via STRtree
        for fast processing without redundant remote requests.
        """
        if df.empty:
            return df.copy()
        out = df.copy().reset_index(drop=True)
        points = [(float(r["latitude"]), float(r["longitude"])) for _, r in out.iterrows()]

        LOGGER.info("Sampling Copernicus DEM elevation & slope for %d points...", len(points))
        dem_results = self.dem.sample_points_grouped(points)
        LOGGER.info("Sampling ESA WorldCover 2021 10m for %d points...", len(points))
        lc_results = self.worldcover.sample_points_grouped(points)
        LOGGER.info("Computing HydroRIVERS v10 Asia metric river distances for %d points...", len(points))
        riv_results = self.rivers.distances_to_nearest_river_m(points)

        out["elevation"] = [r.get("elevation_m") for r in dem_results]
        out["slope"] = [r.get("slope_deg") for r in dem_results]
        out["elevation_source"] = [r.get("source") for r in dem_results]
        out["land_cover"] = [r.get("land_cover") for r in lc_results]
        out["land_cover_label"] = [r.get("land_cover_label") for r in lc_results]
        out["land_cover_source"] = [r.get("source") for r in lc_results]
        out["river_distance"] = [r.get("river_distance_m") for r in riv_results]
        out["nearest_ord_flow"] = [r.get("nearest_ord_flow") for r in riv_results]
        out["river_source"] = [r.get("source") for r in riv_results]

        # Rainfall: cache by rounded (0.25 deg, event_date) so nearby pixels in the same event reuse the exact ERA5/POWER cell!
        rain_cache: dict[tuple[float, float, str], dict[str, Any]] = {}
        r1, r3, r7, r15, r30, rh, rsrc = [], [], [], [], [], [], []
        for idx, row in out.iterrows():
            lat = float(row["latitude"])
            lon = float(row["longitude"])
            ev_date = str(row["event_date"])[:10]
            # 0.2 deg (~22 km) key matches NASA POWER / ERA5 native grid spacing cleanly
            ckey = (round(lat * 5) / 5, round(lon * 5) / 5, ev_date)
            if ckey not in rain_cache:
                data: dict[str, Any] = {}
                try:
                    data = self.power.fetch_rainfall_windows(lat, lon, ev_date)
                except Exception as exc:
                    LOGGER.warning("NASA POWER failed at %s: %s", ckey, exc)
                if data.get("rainfall") is None:
                    try:
                        data = self.open_meteo.fetch_historical_windows(lat, lon, ev_date)
                    except Exception as exc:
                        LOGGER.warning("Open-Meteo ERA5 failed at %s: %s", ckey, exc)
                rain_cache[ckey] = data
            d = rain_cache[ckey]
            r1.append(d.get("rainfall"))
            r3.append(d.get("rainfall_3d"))
            r7.append(d.get("rainfall_7d"))
            r15.append(d.get("rainfall_15d"))
            r30.append(d.get("rainfall_30d"))
            rh.append(d.get("historical_rainfall"))
            rsrc.append(d.get("source"))

        out["rainfall"] = r1
        out["rainfall_3d"] = r3
        out["rainfall_7d"] = r7
        out["rainfall_15d"] = r15
        out["rainfall_30d"] = r30
        out["historical_rainfall"] = rh
        out["rainfall_source"] = rsrc
        return out
