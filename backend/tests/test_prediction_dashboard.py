import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ["WEATHER_SCHEDULER_ENABLED"] = "false"

import geopandas as gpd
import pandas as pd

import app as app_module
from config import PROCESSED_DATA_DIR
from flood_prediction.service import PREDICTIONS_OUTPUT_PATH
from models.model_registry import get_model_metadata, load_model_and_pipeline
from models.schemas import classify_probability_risk
from src.prediction import predict_features
from services import geo_service


class PredictionDashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    def test_dashboard_reports_observations_and_predictions_separately(self):
        prediction_features = [
            {"properties": {"predicted_class": 1, "risk_category": "High"}},
            {"properties": {"predicted_class": 0, "risk_category": "Low"}},
        ]
        with (
            patch.object(
                geo_service,
                "load_observed_locations",
                return_value={"available": True, "count": 688, "features": []},
            ),
            patch.object(
                geo_service,
                "load_model_predictions",
                return_value={
                    "available": True,
                    "count": 2,
                    "features": prediction_features,
                    "data_type": "model_predictions",
                },
            ),
            patch.object(
                geo_service,
                "get_prediction_model_status",
                return_value={"status": "ready"},
            ),
        ):
            result = geo_service.get_dashboard_stats()

        self.assertEqual(result["observed_location_count"], 688)
        self.assertEqual(result["prediction_count"], 2)
        self.assertEqual(result["predicted_flood_count"], 1)
        self.assertEqual(result["predicted_no_flood_count"], 1)
        self.assertTrue(result["model_predictions_available"])

    def test_dashboard_reports_four_risk_tiers_and_prediction_timestamp(self):
        prediction_features = [
            {"properties": {"risk_category": "Low"}},
            {"properties": {"risk_category": "Moderate"}},
            {"properties": {"risk_category": "High"}},
            {"properties": {"risk_category": "Very High"}},
        ]
        with (
            patch.object(
                geo_service,
                "load_observed_locations",
                return_value={"available": True, "count": 688, "features": []},
            ),
            patch.object(
                geo_service,
                "load_model_predictions",
                return_value={
                    "available": True,
                    "count": 4,
                    "features": prediction_features,
                    "data_type": "model_predictions",
                    "prediction_generated_at_utc": "2026-12-20T07:36:31+00:00",
                },
            ),
            patch.object(
                geo_service,
                "get_prediction_model_status",
                return_value={"status": "ready"},
            ),
        ):
            result = geo_service.get_dashboard_stats()

        self.assertEqual(result["low_risk_locations"], 1)
        self.assertEqual(result["moderate_risk_locations"], 1)
        self.assertEqual(result["high_risk_locations"], 1)
        self.assertEqual(result["very_high_risk_locations"], 1)
        self.assertEqual(
            result["latest_prediction_timestamp"],
            "2026-12-20T07:36:31+00:00",
        )

    def test_checked_in_prediction_geojson_matches_active_model_inference(self):
        metadata = get_model_metadata()
        model, pipeline = load_model_and_pipeline()
        source_features = pd.read_csv(PROCESSED_DATA_DIR / "flood_model_dataset.csv")
        prediction_geojson = gpd.read_file(PREDICTIONS_OUTPUT_PATH)
        inferred = predict_features(
            model,
            pipeline,
            source_features,
            metadata["input_features"],
        )

        self.assertEqual(len(inferred), len(prediction_geojson))
        self.assertTrue(
            (
                inferred["predicted_class"].to_numpy()
                == prediction_geojson["predicted_class"].to_numpy()
            ).all()
        )
        probability_differences = (
            inferred["flood_probability"].to_numpy()
            - prediction_geojson["flood_probability"].to_numpy()
        )
        self.assertLessEqual(abs(probability_differences).max(), 0.000051)
        self.assertTrue(geo_service.load_model_predictions()["available"])

    def test_calibrated_probability_thresholds_cover_all_four_risk_tiers(self):
        thresholds = {"moderate": 0.273, "high": 0.42, "very_high": 0.78}

        self.assertEqual(classify_probability_risk(0.1, thresholds), "Low")
        self.assertEqual(classify_probability_risk(0.3, thresholds), "Moderate")
        self.assertEqual(classify_probability_risk(0.5, thresholds), "High")
        self.assertEqual(classify_probability_risk(0.9, thresholds), "Very High")

    def test_observations_are_sanitized_and_remain_observations(self):
        source = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [91.7, 26.1]},
                "properties": {
                    "data_type": "observed_district_flood_area",
                    "risk_category": "High",
                    "observed_flood_area_category": "high",
                    "observed_flood_area_percent": 20,
                },
            }],
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "observations.geojson"
            path.write_text(json.dumps(source), encoding="utf-8")
            with patch.object(geo_service, "OBSERVATIONS_PATH", path):
                result = geo_service.load_observed_locations()

        properties = result["features"][0]["properties"]
        self.assertTrue(result["available"])
        self.assertEqual(result["data_type"], "observed_locations")
        self.assertNotIn("risk_category", properties)
        self.assertNotIn("observed_flood_area_category", properties)
        self.assertEqual(properties["observed_flood_area_percent"], 20)

    def test_prediction_geojson_requires_valid_current_model_output(self):
        metadata = {
            "training_status": "trained",
            "training_date_utc": "2026-01-01T00:00:00Z",
            "selected_model": "Random Forest",
            "geographic_scope": "Asia, including India",
            "geographic_scope_validated": True,
        }
        valid = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [91.7, 26.1]},
                "properties": {
                    "data_type": "model_predictions",
                    "prediction_type": "flood_classification",
                    "model_training_date_utc": metadata["training_date_utc"],
                    "model_version": "Random Forest@2026-01-01T00:00:00Z",
                    "country": "India",
                    "state": "Assam",
                    "input_data_timestamp": "2026-01-01T00:00:00Z",
                    "predicted_class": 1,
                },
            }],
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "predictions.geojson"
            path.write_text(json.dumps(valid), encoding="utf-8")
            self.assertTrue(geo_service._is_current_prediction_file(path, metadata))
            valid["features"][0]["properties"]["predicted_class"] = 2
            path.write_text(json.dumps(valid), encoding="utf-8")
            self.assertFalse(geo_service._is_current_prediction_file(path, metadata))

    def test_prediction_generation_endpoint_stays_blocked_without_model(self):
        with patch.object(
            geo_service,
            "get_model_metadata",
            return_value={
                "training_status": "blocked",
                "reason": "No verified binary target or matched features.",
                "missing_requirements": ["Coordinates and target labels are missing."],
            },
        ):
            response = self.client.post("/api/flood/predictions/generate")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["status"], "blocked")
        self.assertIn("Coordinates and target labels are missing.", response.json["missing_requirements"])

    def test_prediction_api_serves_and_refreshes_current_model_output(self):
        predictions = self.client.get("/api/flood/predictions")
        generation = self.client.post("/api/flood/predictions/generate")

        self.assertEqual(predictions.status_code, 200)
        self.assertTrue(predictions.json["available"])
        self.assertEqual(predictions.json["count"], 639)
        self.assertTrue(predictions.json["prediction_generated_at_utc"])
        self.assertEqual(
            predictions.json["features"][0]["properties"]["prediction_generated_at_utc"],
            predictions.json["prediction_generated_at_utc"],
        )
        self.assertEqual(generation.status_code, 200)
        self.assertEqual(generation.json["status"], "already_current")
        self.assertEqual(generation.json["prediction_count"], 639)

    def test_prediction_refresh_runs_when_feature_complete_inputs_exist(self):
        status = {
            "prediction_data_available": True,
            "prediction_inputs_available": True,
            "training_status": "trained",
            "can_generate_predictions": True,
        }
        with (
            patch.object(geo_service, "get_prediction_model_status", return_value=status),
            patch(
                "src.generate_geospatial_predictions.generate_geospatial_predictions",
                return_value={"status": "generated", "count": 12},
            ),
        ):
            result, status_code = geo_service.generate_model_predictions()

        self.assertEqual(status_code, 200)
        self.assertEqual(result["status"], "generated")
        self.assertEqual(result["count"], 12)

    def test_prediction_and_observation_endpoints_have_independent_shapes(self):
        import api.gis_routes as gis_routes
        with (
            patch.object(
                gis_routes,
                "load_observed_locations",
                return_value={"available": True, "data_type": "observed_locations", "count": 688},
            ),
            patch.object(
                gis_routes,
                "load_model_predictions",
                return_value={"available": False, "data_type": "model_predictions", "count": 0},
            ),
        ):
            observations = self.client.get("/api/flood/observations")
            predictions = self.client.get("/api/flood/predictions")

        self.assertEqual(observations.status_code, 200)
        self.assertEqual(observations.json["data_type"], "observed_locations")
        self.assertEqual(observations.json["count"], 688)
        self.assertEqual(predictions.status_code, 200)
        self.assertEqual(predictions.json["data_type"], "model_predictions")
        self.assertEqual(predictions.json["count"], 0)


if __name__ == "__main__":
    unittest.main()
