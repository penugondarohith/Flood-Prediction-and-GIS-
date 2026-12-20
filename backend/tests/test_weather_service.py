import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ["WEATHER_SCHEDULER_ENABLED"] = "false"

from app import app
from services import weather_service


def _forecast_response(status_code=200, retry_after=None):
    response = Mock()
    response.status_code = status_code
    response.headers = {"Retry-After": retry_after} if retry_after is not None else {}
    response.raise_for_status.return_value = None
    response.json.return_value = {
        "latitude": 26.1445,
        "longitude": 91.7362,
        "current": {
            "time": "2026-12-20T09:00",
            "temperature_2m": 22.5,
            "relative_humidity_2m": 76,
            "rain": 0.2,
            "precipitation": 0.2,
            "weather_code": 61,
        },
        "daily": {"rain_sum": [3.2], "precipitation_sum": [3.2]},
    }
    return response


class WeatherServiceTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "weather_cache.db"
        self.database_patch = patch.object(weather_service, "WEATHER_DB", self.database_path)
        self.database_patch.start()
        weather_service.init_weather_cache()
        self.client = app.test_client()

    def tearDown(self):
        self.database_patch.stop()
        self.temporary_directory.cleanup()

    def test_weather_endpoint_reuses_cached_response(self):
        with patch.object(weather_service._SESSION, "get", return_value=_forecast_response()) as get:
            first = self.client.get("/api/weather?lat=26.1445&lon=91.7362")
            second = self.client.get("/api/weather?lat=26.1445&lon=91.7362")

        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.json["live"])
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.json["cached"])
        self.assertFalse(second.json["live"])
        self.assertEqual(get.call_count, 1)

    def test_retries_rate_limited_request_three_times_then_succeeds(self):
        responses = [_forecast_response(429, "0") for _ in range(3)]
        responses.append(_forecast_response())
        with patch.object(weather_service._SESSION, "get", side_effect=responses) as get:
            with patch.object(weather_service.time, "sleep"):
                result, status = weather_service.fetch_weather(26.1445, 91.7362)

        self.assertEqual(status, 200)
        self.assertTrue(result["live"])
        self.assertEqual(get.call_count, 4)

    def test_unavailable_weather_has_no_fabricated_rainfall_value(self):
        responses = [_forecast_response(429, "0") for _ in range(4)]
        with patch.object(weather_service._SESSION, "get", side_effect=responses):
            with patch.object(weather_service.time, "sleep"):
                result, status = weather_service.fetch_weather(26.1445, 91.7362)

        self.assertEqual(status, 429)
        self.assertFalse(result["available"])
        self.assertEqual(result["weather_status"], "unavailable")
        self.assertNotIn("daily_rain_sum_mm", result)

    def test_rate_limit_falls_back_to_last_successful_weather(self):
        with patch.object(weather_service._SESSION, "get", return_value=_forecast_response()):
            weather_service.fetch_weather(26.1445, 91.7362)
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "UPDATE weather_cache SET retrieved_at_epoch = ?",
                (weather_service.time.time() - weather_service.CACHE_TTL_SECONDS - 1,),
            )
            connection.commit()
        finally:
            connection.close()

        responses = [_forecast_response(429, "0") for _ in range(4)]
        with patch.object(weather_service._SESSION, "get", side_effect=responses):
            with patch.object(weather_service.time, "sleep"):
                result, status = weather_service.fetch_weather(26.1445, 91.7362, force_refresh=True)

        self.assertEqual(status, 200)
        self.assertTrue(result["available"])
        self.assertTrue(result["stale"])
        self.assertEqual(result["daily_rain_sum_mm"], 3.2)

    def test_only_one_worker_claims_each_scheduler_slot(self):
        self.assertTrue(weather_service._claim_scheduler_slot(123))
        self.assertFalse(weather_service._claim_scheduler_slot(123))


if __name__ == "__main__":
    unittest.main()
