import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from services import model_service
from flood_prediction import geography
from src.data_loader import discover_raw_files
from src.model_training import TrainingBlockedError, validate_training_data
from src.preprocessing import prepare_numeric_features, prepare_target


class PipelineGuardrailTests(unittest.TestCase):
    def test_dataset_discovery_ignores_hidden_repository_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "flood.csv").write_text("flood\n1\n", encoding="utf-8")
            hidden = root / ".vercel"
            hidden.mkdir()
            (hidden / "repo.json").write_text('{"metadata": true}', encoding="utf-8")

            self.assertEqual(
                [path.name for path in discover_raw_files(root)],
                ["flood.csv"],
            )

    def test_numeric_feature_preparation_does_not_impute_unmatched_values(self):
        source = pd.DataFrame({"Rain": [None, 42]})

        result = prepare_numeric_features(source, {"rainfall": "Rain"})

        self.assertTrue(pd.isna(result.loc[0, "rainfall"]))
        self.assertEqual(result.loc[1, "rainfall"], 42)

    def test_unresolved_labels_are_not_converted_to_non_flood(self):
        target, details = prepare_target(
            pd.DataFrame({"flood": [1, None]}),
            "flood",
        )

        self.assertIsNone(target)
        self.assertFalse(details["available"])

    def test_training_validation_requires_an_explicit_binary_target(self):
        frame = pd.DataFrame({
            "rainfall": [10],
            "elevation": [20],
            "slope": [1],
            "river_distance": [300],
            "land_cover": [40],
            "latitude": [26.1],
            "longitude": [91.7],
        })

        with self.assertRaisesRegex(TrainingBlockedError, "Target column 'flood' is missing"):
            validate_training_data(frame)

    def test_training_validation_requires_an_asia_boundary(self):
        frame = pd.DataFrame({
            "rainfall": [10] * 10,
            "elevation": [20] * 10,
            "slope": [1] * 10,
            "river_distance": [300] * 10,
            "land_cover": [40] * 10,
            "latitude": [26.1] * 10,
            "longitude": [91.7] * 10,
            "flood": [0, 1] * 5,
        })
        with (
            patch.object(geography, "ASIA_BOUNDARY_PATH", Path("missing-asia-boundary.geojson")),
            patch.object(geography, "_ASIA_GEOMETRY", None),
        ):
            with self.assertRaisesRegex(TrainingBlockedError, "Asia geographic validation failed"):
                validate_training_data(frame)

    def test_prediction_input_rejects_non_worldcover_codes(self):
        payload = {
            "rainfall": 10,
            "elevation": 20,
            "slope": 1,
            "river_distance": 300,
            "land_cover": 999,
        }

        cleaned, error = model_service.validate_prediction_input(payload)

        self.assertIsNone(cleaned)
        self.assertIn("ESA WorldCover", error)

    def test_blocked_training_manifest_overrides_stale_model_metadata(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            models_directory = Path(temporary_directory)
            (models_directory / "model_metadata.json").write_text(
                json.dumps({"training_status": "trained"}),
                encoding="utf-8",
            )
            (models_directory / "model_training_status.json").write_text(
                json.dumps({
                    "training_status": "blocked",
                    "reason": "Current dataset has no verified negative labels.",
                }),
                encoding="utf-8",
            )
            with patch.object(model_service, "MODELS_DIR", models_directory):
                result = model_service.get_model_metadata()

        self.assertEqual(result["training_status"], "blocked")
        self.assertIn("verified negative labels", result["reason"])

    def test_prediction_endpoint_service_gate_stays_closed_when_blocked(self):
        with patch.object(
            model_service,
            "get_model_metadata",
            return_value={"training_status": "dataset_unavailable", "reason": "No dataset."},
        ):
            result, error, status_code = model_service.run_prediction({})

        self.assertIsNone(result)
        self.assertEqual(error, "No dataset.")
        self.assertEqual(status_code, 503)


if __name__ == "__main__":
    unittest.main()
