# Comprehensive unit & integration tests for the rebuilt India-wide Flood Prediction & GIS backend.

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd

os.environ["WEATHER_SCHEDULER_ENABLED"] = "false"

import app as app_module
from data_sources.copernicus_dem import _compute_slope_deg, copernicus_tile_name
from data_sources.esa_worldcover import worldcover_tile_name
from data_sources.nasa_power import NasaPowerConnector
from ml.evaluate import calibrate_risk_thresholds, compute_classification_metrics
from ml.train import train_and_evaluate_models
from models.schemas import classify_probability_risk, validate_coordinates, validate_prediction_payload
from services.label_validation import validate_binary_labels
from services.preprocessing_service import preprocess_training_dataframe


class RebuiltBackendUnitTests(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    # --- Coordinate & Schema Validation ---
    def test_validate_coordinates_bounds(self):
        self.assertIsNone(validate_coordinates(26.14, 91.74)[1])
        self.assertIsNotNone(validate_coordinates(95.0, 91.74)[1])
        self.assertIsNotNone(validate_coordinates(26.14, 190.0)[1])
        self.assertIsNotNone(validate_coordinates(float("nan"), 91.74)[1])
        self.assertIsNotNone(validate_coordinates(True, 91.74)[1])

    def test_validate_prediction_payload_rejects_missing_and_invalid(self):
        _, err = validate_prediction_payload({"rainfall": 20})
        self.assertIsNotNone(err)
        _, err = validate_prediction_payload({
            "rainfall": 100, "elevation": 50, "slope": 2, "river_distance": 300, "land_cover": 999
        })
        self.assertIn("ESA WorldCover", err)
        cleaned, err = validate_prediction_payload({
            "rainfall": 100, "elevation": 50, "slope": 2, "river_distance": 300, "land_cover": 40,
            "latitude": 26.14, "longitude": 91.74,
        })
        self.assertIsNone(err)
        self.assertEqual(cleaned["land_cover"], 40)

    # --- Tile Naming & Slope Calculation ---
    def test_copernicus_and_worldcover_tile_names(self):
        self.assertEqual(copernicus_tile_name(26.14, 91.74), "Copernicus_DSM_COG_10_N26_00_E091_00_DEM")
        self.assertEqual(worldcover_tile_name(26.14, 91.74), "ESA_WorldCover_10m_2021_v200_N24E090_Map")

    def test_slope_calculation_flat_and_tilted(self):
        flat = np.full((3, 3), 100.0)
        self.assertAlmostEqual(_compute_slope_deg(flat, 0.00027778, 0.00027778, 26.0), 0.0, places=3)
        # Rising 30 m per ~30 m north -> ~45 degrees
        tilted = np.array([[0.0, 0.0, 0.0], [30.7, 30.7, 30.7], [61.4, 61.4, 61.4]])
        slope = _compute_slope_deg(tilted, 0.00027778, 0.00027778, 26.0)
        self.assertTrue(40.0 < slope < 50.0, f"Expected ~45 deg slope, got {slope}")

    # --- NASA POWER Connector (mocked HTTP) ---
    def test_nasa_power_windows_and_sentinel_handling(self):
        mock_http = MagicMock()
        daily_raw = {f"202307{d:02d}": 10.0 for d in range(1, 31)}
        daily_raw["20230715"] = -999.0  # missing sentinel
        mock_http.get_json.return_value = {"properties": {"parameter": {"PRECTOTCORR": daily_raw}}}
        conn = NasaPowerConnector(client=mock_http)
        res = conn.fetch_rainfall_windows(26.14, 91.74, "2023-07-30")
        self.assertEqual(res["rainfall"], 10.0)
        self.assertEqual(res["rainfall_3d"], 30.0)
        self.assertEqual(res["rainfall_7d"], 70.0)
        self.assertIsNone(res["rainfall_30d"])  # missing day must NOT be silently imputed!

    # --- Label Validation & Preprocessing Guardrails ---
    def test_label_validation_rejects_missing_and_unverified_negatives(self):
        df_missing = pd.DataFrame({"flood_label": [1, None, 0]})
        self.assertFalse(validate_binary_labels(df_missing)["valid"])

        df_single = pd.DataFrame({"flood_label": [1, 1, 1]})
        self.assertFalse(validate_binary_labels(df_single)["valid"])

        df_unverified = pd.DataFrame({
            "flood_label": [1, 0],
            "observation_confidence": ["sentinel1_sar_change_detection", "missing_record_assumed_dry"],
        })
        self.assertFalse(validate_binary_labels(df_unverified)["valid"])

        df_valid = pd.DataFrame({
            "flood_label": [1, 0],
            "observation_confidence": ["sentinel1_sar_change_detection", "sentinel1_sar_dry_land_same_scene"],
        })
        self.assertTrue(validate_binary_labels(df_valid)["valid"])

    def test_preprocessing_drops_incomplete_without_imputation(self):
        df = pd.DataFrame({
            "event_id": ["E1", "E1", "E1"],
            "event_date": ["2023-07-01"] * 3,
            "state": ["Assam"] * 3,
            "latitude": [26.1, 26.2, 200.0],
            "longitude": [91.7, 91.8, 91.9],
            "rainfall": [50.0, None, 30.0],
            "elevation": [55.0, 60.0, 50.0],
            "slope": [1.0, 2.0, 1.0],
            "river_distance": [500.0, 800.0, 400.0],
            "land_cover": [40, 10, 40],
            "flood_label": [1, 0, 1],
            "observation_confidence": [
                "sentinel1_sar_change_detection",
                "sentinel1_sar_dry_land_same_scene",
                "sentinel1_sar_change_detection",
            ],
        })
        cleaned, report = preprocess_training_dataframe(df)
        self.assertEqual(report["invalid_coordinates_removed"], 1)
        self.assertEqual(report["incomplete_feature_rows_dropped"], 1)
        self.assertEqual(len(cleaned), 1)

    # --- Metrics & Risk Thresholds ---
    def test_classification_metrics_and_risk_tiers(self):
        y_true = np.array([0, 0, 1, 1])
        y_pred = np.array([0, 1, 0, 1])
        y_prob = np.array([0.1, 0.6, 0.4, 0.9])
        m = compute_classification_metrics(y_true, y_pred, y_prob)
        self.assertEqual(m["confusion_matrix"], {"tn": 1, "fp": 1, "fn": 1, "tp": 1})
        self.assertAlmostEqual(m["fpr"], 0.5)
        self.assertAlmostEqual(m["fnr"], 0.5)
        thr = calibrate_risk_thresholds(y_true, y_prob)
        self.assertEqual(classify_probability_risk(0.95, thr), "Very High")
        self.assertEqual(classify_probability_risk(0.05, thr), "Low")
        self.assertIsNone(classify_probability_risk(0.5, None))

    # --- New REST API Endpoints ---
    def test_core_new_api_endpoints(self):
        for route in (
            "/api/health",
            "/api/system/status",
            "/api/datasets",
            "/api/datasets/status",
            "/api/datasets/coverage",
            "/api/training-data/status",
            "/api/training/status",
            "/api/training/history",
            "/api/district-risk",
            "/api/state-risk",
            "/api/risk-map",
            "/api/feature-importance",
            "/api/reports",
            "/api/satellite/events",
        ):
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"GET {route} returned {resp.status_code}")

    def test_unknown_route_returns_json_404(self):
        resp = self.client.get("/api/does-not-exist-xyz")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("error", resp.json)

    def test_location_predict_rejects_bad_json(self):
        resp = self.client.post("/api/location-predict", data="not-json")
        self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()
