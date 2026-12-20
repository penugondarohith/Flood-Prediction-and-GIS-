import os
import unittest
from unittest.mock import patch

from shapely.geometry import MultiPolygon, box

os.environ["WEATHER_SCHEDULER_ENABLED"] = "false"

from app import app
from flood_prediction import service


class IndiaPredictionTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.geometry_patch = patch.object(
            service,
            "_india_geometry",
            return_value=MultiPolygon([
                box(77.0, 28.0, 77.5, 28.8),
                box(72.5, 18.5, 73.2, 19.5),
            ]),
        )
        self.geometry_patch.start()

    def tearDown(self):
        self.geometry_patch.stop()

    def test_status_keeps_prediction_unavailable_pending_approved_data(self):
        with patch(
            "models.model_registry.get_model_metadata",
            return_value={"training_status": "blocked", "reason": "Awaiting approved data."},
        ):
            response = self.client.get("/api/india-prediction/status")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["available"])
        self.assertEqual(response.json["status"], "awaiting_approved_data")
        self.assertEqual(response.json["geographic_scope"], "India")
        self.assertTrue(response.json["missing_requirements"])

    def test_status_reports_ready_when_validated_india_model_exists(self):
        with patch(
            "models.model_registry.get_model_metadata",
            return_value={
                "training_status": "trained",
                "geographic_scope_validated": True,
                "model_version": "test-india-v1",
                "selected_model": "Random Forest",
                "geographic_scope_india_states": ["Assam", "Bihar"],
                "training_record_count": 639,
            },
        ), patch.object(service, "INDIA_BOUNDARY_PATH", service.INDIA_BOUNDARY_PATH):
            response = self.client.get("/api/india-prediction/status")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["available"])
        self.assertEqual(response.json["status"], "ready")

    def test_location_endpoint_accepts_valid_indian_coordinates(self):
        response = self.client.post(
            "/api/india-prediction/validate-location",
            json={"latitude": 28.6139, "longitude": 77.2090},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["valid"])
        self.assertEqual(response.json["geographic_scope"], "India")

    def test_location_endpoint_rejects_points_outside_india(self):
        response = self.client.post(
            "/api/india-prediction/validate-location",
            json={"latitude": 23.8103, "longitude": 90.4125},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["valid"])
        self.assertIn("outside", response.json["error"])

    def test_location_endpoint_rejects_invalid_coordinates(self):
        response = self.client.post(
            "/api/india-prediction/validate-location",
            json={"latitude": 100, "longitude": 90},
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json["valid"])

    def test_location_endpoint_requires_json_object(self):
        response = self.client.post("/api/india-prediction/validate-location", data="[]")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json["valid"])


if __name__ == "__main__":
    unittest.main()
