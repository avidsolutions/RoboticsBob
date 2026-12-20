"""Create temporary de-identified fixtures without storing telemetry in this package."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from enterprise.maintenance_replay import COLUMNS, RISE, RULES, VELOCITY, evaluate
from enterprise.maintenance_sensors import Detector, compare_detectors


class Holdout(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.path = Path(workspace.name) / "private.csv"
        self.header = ",".join(COLUMNS) + "\n"
        self.healthy = "A7324,0,0.65,21,1.52,33.15,healthy\n"
        self.fault = "A7324,10,0.65,21,2.23,37.2,fault\n"
        self.base = self.header + self.healthy + self.fault

    def test_frozen_snapshot(self):
        model = Detector()
        for expected, actual in [(model.v, VELOCITY), (model.t, RISE)]:
            self.assertAlmostEqual(expected.slope, actual.slope)
            self.assertAlmostEqual(expected.intercept, actual.intercept)
            self.assertAlmostEqual(expected.sigma, actual.sigma)
        calibration = compare_detectors(model)["methods"]
        for method, cutoff, _ in RULES[:2]:
            self.assertAlmostEqual(cutoff, calibration[method]["cutoff"])

    def test_generated_fixture_no_training_or_row_export(self):
        self.path.write_text(self.base + "A0009,0,0.9,35,2.99,51.1,healthy\n")
        with patch.object(Detector, "__init__", side_effect=AssertionError("training")):
            result = evaluate(self.path)
        self.assertEqual(result["rows"], 3)
        self.assertEqual(result["assets"], 2)
        self.assertEqual(result["outside_training_load_or_ambient"], 1)
        self.assertTrue(result["fewer_than_100_healthy"])
        for method in result["methods"].values():
            self.assertEqual((method["tp"], method["fp"]), (1, 1))
            self.assertEqual(method["false_alarm_rate"], 0.5)
            self.assertFalse(method["observed_fpr_at_most_1pct"])
        self.assertNotIn("A7324", json.dumps(result))
        self.assertNotIn("private.csv", json.dumps(result))

    def test_absent_alerts_and_frozen_cutoffs(self):
        self.path.write_text(self.base)
        reference = evaluate(self.path)
        self.path.write_text(
            self.header
            + self.healthy
            + self.healthy.replace(",0,", ",2,").replace("healthy", "fault")
        )
        result = evaluate(self.path)
        self.assertEqual(reference["model_sha256"], result["model_sha256"])
        self.assertNotEqual(reference["dataset_sha256"], result["dataset_sha256"])
        self.assertIsNone(result["methods"]["conditioned"]["precision"])
        self.assertEqual(result["methods"]["workflow"]["fn"], 1)

    def test_reject_bad_columns_labels_order_and_measurements(self):
        for invalid in (
            self.base.replace("tick_s", "identifier"),
            self.header + self.healthy,
            self.base + self.fault,
            self.base.replace("1.52", "nan"),
            self.base.replace("0.65", "1.5"),
            self.base.replace("A7324", "unapproved"),
            self.base.replace("healthy", "train"),
            self.base.replace("1.52", "=1+1"),
            self.base.replace("healthy", "healthy,description"),
        ):
            self.path.write_text(invalid)
            with self.assertRaises(ValueError):
                evaluate(self.path)
