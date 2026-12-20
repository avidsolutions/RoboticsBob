"""Simulated teaching, contact acceptance, held-out transfer and refusal tests."""

import csv
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np

from enterprise import assembly as cell
from enterprise import assembly_vision as eye
from rb import learning, sim, teach
from rb.common import put, read


class Fixtures(unittest.TestCase):
    def test_material_uses_observations(self):
        frames = eye.capture(
            cell.SHIELD, 1.2, reflective=True, light=0.72, clutter=True
        )
        self.assertEqual(eye.detect(frames, cell.H)["route"], "reflective")
        _, diffuse, z = frames
        matte = (diffuse, diffuse, z)
        self.assertEqual(eye.detect(matte, cell.H)["route"], "matte")
        self.assertEqual(
            eye.detect((diffuse, diffuse, np.full_like(z, 500)), cell.H)["route"],
            "HOLD",
        )
        with self.assertRaises(ValueError):
            eye.detect((diffuse, diffuse, z.astype(np.uint8)), cell.H)

    def test_ambiguity_and_negative_vision(self):
        for issue in ("missing", "occluded"):
            result = cell.observe(
                cell.SHIELD, reflective=True, clutter=True, **{issue: True}
            )
            self.assertEqual(result, {"route": "HOLD", "reason": issue})
            with self.assertRaises(ValueError):
                cell.command({}, "moved", "pick", result)
        direct, diffuse, z = eye.capture(cell.SHIELD, 1.2, reflective=False)
        z[10:50, 20:60] = 480
        self.assertEqual(
            eye.detect((direct, diffuse, z), cell.H)["reason"], "ambiguous"
        )

    def test_key_profile(self):
        mask = eye.underside((9, 6))
        self.assertEqual(eye.gauge(mask)["route"], "insert")
        mask[68, 80] = 0
        with self.assertRaises(ValueError):
            eye.gauge(mask)
        self.assertEqual(eye.gauge(eye.underside((9, 7)))["route"], "HOLD")
        with self.assertRaises(ValueError):
            cell.connect(
                None, [{"step": cell.STAGES[0]}], {"key": {"route": "HOLD"}}, None
            )

    def test_reject_unusable_calibration(self):
        labels = eye.corrections(cell.SPEC, cell.H)
        with self.assertRaises(ValueError):
            eye.align(cell.SPEC, labels[:7])
        with self.assertRaises(ValueError):
            eye.align(cell.SPEC, labels + [labels[0]])
        bad = deepcopy(labels)
        bad[-1]["corrected_rad"][1] += 0.04
        with self.assertRaises(ValueError):
            eye.align(cell.SPEC, bad)
        bad[-1]["corrected_rad"] = None
        with self.assertRaises(ValueError):
            eye.align(cell.SPEC, bad)

    def test_import_offline_waypoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "recording.csv"
            xy = (0.135, 0.042)
            with p.open("w", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["stage", "x_m", "y_m", "shoulder_rad", "elbow_rad"])
                writer.writerow(["pick", *xy, *sim.ik(cell.SPEC, *xy)])
            self.assertEqual(teach.ingest(cell.SPEC, p)[0]["source"], "operator")
            with p.open("a") as handle:
                handle.write("pick,.141,.042,1,1\n")
            with self.assertRaises(ValueError):
                teach.ingest(cell.SPEC, p)

    def test_disallow_training_on_reserved_fixture(self):
        row = learning.demonstration(
            cell.SPEC, "place", cell.SOCKET, sim.ik(cell.SPEC, *cell.SOCKET), "operator"
        )
        with self.assertRaisesRegex(ValueError, "reserved physical target"):
            cell.benchmark(None, None, 42, [row], [])

    def test_sequence_requires_verified_predecessor(self):
        sequence = []
        for index, ok in ((1, True), (0, False)):
            with self.assertRaises(ValueError):
                cell.receipt(sequence, cell.STAGES[index], {"success": True}, ok)
        cell.receipt(sequence, cell.STAGES[0], {"success": True}, True)
        with self.assertRaises(ValueError):
            cell.receipt(sequence, cell.STAGES[0], {"success": True}, True)
        self.assertEqual(len(sequence), 1)

    def test_gate_rejects_bad_version_or_failed_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            row = {"simulated": True}
            version = cell.digest(row)
            p = d / (version + ".json")
            put(p, row)
            cell.select(d, version, {"legacy": True})
            prior = read(d / "active.json")
            with self.assertRaises(ValueError):
                cell.select(d, version, {"retention": False, "transfer": True})
            put(p, {"modified": True})
            with self.assertRaises(ValueError):
                cell.select(d, version, {"legacy": True})
            self.assertEqual(prior, read(d / "active.json"))


class ContactTrials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name)
        cls.summary = cell.run(cls.out, seed=42)

    def test_seeded_model_transfer(self):
        result = self.summary
        self.assertEqual(result, read(self.out / "summary.json"))
        self.assertEqual(result["training"]["operator_waypoints"], 0)
        self.assertEqual(result["training"]["synthetic_corrections"], 12)
        scores = result["benchmark"]
        self.assertEqual(scores["retention_after"]["passed"], 64)
        self.assertEqual(scores["legacy_after"]["held_out"], 128)
        self.assertEqual(scores["transfer_after"]["passed"], 64)
        self.assertEqual(scores["transfer_before"]["passed"], 0)
        self.assertGreater(scores["transfer_before"]["refused"], 0)
        self.assertEqual(len(read(self.out / "benchmark.json")["trials"]), 128)
        degraded = deepcopy(scores)
        degraded["retention_after"]["rate"] = 0.95
        self.assertFalse(cell.gate(degraded)["retained_cell"])
        self.assertTrue((self.out / "teach.html").is_file())

    def test_grasp_stop_and_recovery(self):
        miss = read(self.out / "failed-grasp" / "result.json")
        self.assertEqual(miss["reason"], "no bilateral grip")
        self.assertIsNone(miss["fault"])
        self.assertTrue(cell.retryable(miss, cell.SHIELD))
        self.assertFalse(
            cell.retryable({**miss, "unexpected_contacts": 1}, cell.SHIELD)
        )
        self.assertFalse(cell.retryable(miss, cell.CONNECTOR))
        self.assertEqual(self.summary["recovery"]["passed"], 3)
        self.assertEqual(
            {x["route"] for x in self.summary["recovery"]["trials"]},
            {"reflective", "matte"},
        )

    def test_physics_and_operational_accounting(self):
        challenge = self.summary["challenge"]
        control = challenge["fixed_alignment"]
        self.assertTrue(control["rim_contact"])
        self.assertFalse(control["success"])
        seated = challenge["learned_alignment"]
        self.assertTrue(seated["success"])
        self.assertGreaterEqual(seated["depth_mm"], 5.1)
        self.assertGreaterEqual(seated["lateral_margin_mm"], 0.1)
        self.assertGreater(seated["transport_ticks"], 0)
        self.assertEqual(seated["unexpected_pairs"], [])
        self.assertEqual(challenge["correct_refusals"], 3)
        self.assertEqual(cell.verify_sequence(self.out), 2)
        self.assertEqual(self.summary["metrics"]["attempted"], 3)
        self.assertEqual(self.summary["metrics"]["verified"], 2)
        self.assertEqual(self.summary["quality"]["first_pass_yield"], 0.5)

    def test_comparison_matches_telemetry(self):
        self.assertTrue((self.out / "comparison.html").is_file())
        for run in ("fixed-connector", "connector"):
            profile = read(self.out / run / "profile.json")
            end = profile[-1]
            actual = read(self.out / run / "result.json")
            self.assertEqual(end["ms"], actual["steps"])
            self.assertEqual(end["rim"], actual["rim_contact"])
            self.assertAlmostEqual(end["axis_mm"], actual["axis_error_mm"], places=4)
            self.assertEqual(len(end["corners_mm"]), 8)

    def test_inconsistent_evidence_denied(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for path in ("connector", "recovered-grasp"):
                (d / path).mkdir()
                put(d / path / "result.json", read(self.out / path / "result.json"))
            put(d / "sequence.json", read(self.out / "sequence.json")[::-1])
            with self.assertRaises(ValueError):
                cell.verify_sequence(d)

    def test_candidate_restored_offline(self):
        release = self.summary["release"]
        self.assertTrue(release["rollback_verified"])
        self.assertFalse(release["physical_authorized"])
        active = read(self.out / "versions" / "active.json")
        self.assertEqual(active["version"], release["candidate_sha256"])
        self.assertNotEqual(active["version"], release["baseline_sha256"])
        with self.assertRaises(ValueError):
            cell.run(self.out)


if __name__ == "__main__":
    unittest.main()
