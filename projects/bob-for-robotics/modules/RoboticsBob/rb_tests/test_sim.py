"""MuJoCo trial gates. Sensor, contact and actuation failures must stay failed."""

import csv
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from rb import sim

SPEC = dict(name="PicoSCARA", link1_mm=120, link2_mm=100, cube_mm=20, payload_g=10)


class ModelTests(unittest.TestCase):
    def test_forward_inverse_across_yaw_wrap(self):
        for q in ((0.0, 0.4), (-2.3, 1.0), (2.5, 2.67), (-0.01, 0.22)):
            self.assertLess(math.dist(q, sim.ik(SPEC, *sim.fk(SPEC, *q))), 1e-12)

    def test_rejects_outside_positive_elbow_branch(self):
        for xy in (
            (0, 0),
            (0.225, 0),
            (0.22, 0),
            (0.03, 0),
            (math.nan, 0),
            (0.14, False),
        ):
            with self.subTest(xy=xy), self.assertRaises(ValueError):
                sim.ik(SPEC, *xy)
        for q in ((0, 0.149), (2.61, 2), (0, 2.751), (1, math.inf)):
            with self.subTest(q=q), self.assertRaises(ValueError):
                sim.fk(SPEC, *q)

    def test_spec_boundaries(self):
        for name, value in (
            ("payload_g", 0.1),
            ("link1_mm", 131),
            ("link2_mm", 89),
            ("cube_mm", 21),
            ("name", "other"),
            ("payload_g", True),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                sim.urdf({**SPEC, name: value})

    def test_unsafe_requests(self):
        for pick in (
            (0.08, 0),
            sim.PLACE,
            (0.13, float("inf")),
            (1, 2, 3),
            "disable limits",
        ):
            with self.subTest(pick=pick), self.assertRaises(ValueError):
                sim.plan(SPEC, pick, sim.PLACE)

    def test_mock_only_and_mimic(self):
        root = ET.fromstring(sim.urdf(SPEC))
        self.assertEqual(
            root.findtext("ros2_control/hardware/plugin"),
            "mock_components/GenericSystem",
        )
        self.assertEqual(
            {
                j.get("name")
                for j in root.findall("ros2_control/joint[command_interface]")
            },
            set(sim.AXES),
        )
        for j in sim.FINGERS:
            config = root.find(f"joint[@name='{j}']/mimic")
            self.assertEqual(config.get("joint"), "gripper")
            self.assertEqual(float(config.get("multiplier")), 0.5)

    def test_time_scaling(self):
        segments = sim.plan(SPEC, sim.PICK, sim.PLACE)
        for item in segments:
            length = item["move_ms"] / 1000
            for name, qa, qb, acc in zip(
                sim.AXES, item["start"], item["goal"], (2, 2, 0.5, 0.5)
            ):
                self.assertLessEqual(
                    abs(qb - qa) * 1.875 / length, 0.8 * sim.JOINTS[name][2] + 1e-8
                )
                self.assertLessEqual(
                    abs(qb - qa) * 10 / math.sqrt(3) / length**2, acc + 1e-8
                )


class ContactTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_free_cube_grasp_to_settled_release(self):
        r = sim.build(SPEC, self.root)
        self.assertTrue(r["success"])
        self.assertLess(r["final_error_m"], 0.003)
        self.assertGreaterEqual(r["peak_lift_m"], 0.024)
        self.assertGreater(r["bilateral_transport_steps"], 1000)
        self.assertEqual(r["unexpected_contacts"], 0)
        self.assertEqual(json.loads((self.root / "result.json").read_text()), r)
        xml = ET.parse(self.root / "scene.xml")
        self.assertIsNotNone(xml.find(".//body[@name='payload']/freejoint"))
        self.assertIsNone(xml.find("equality"))
        with (self.root / r["telemetry"]).open() as f:
            trace = list(csv.DictReader(f))
        self.assertEqual(len(trace), r["steps"] // 20)
        for i, row in enumerate(trace, 1):
            self.assertAlmostEqual(float(row["time_s"]), i / 50)
            expected = sim.fk(SPEC, float(row["shoulder"]), float(row["elbow"]))
            self.assertLess(
                math.dist(expected, (float(row["tcp_x"]), float(row["tcp_y"]))), 2e-9
            )
            if row["phase"] == "transfer":
                self.assertGreaterEqual(float(row["cube_z"]), 0.034)
                self.assertGreaterEqual(int(row["contacts"]), 2)
        frame = (self.root / r["replay"]).read_text()
        self.assertNotIn("__FRAMES__", frame)
        self.assertIn("default-src 'none'", frame)
        self.assertIn('id="seek"', frame)

    def test_light_short_arm_and_nonzero_pick_residual(self):
        r = sim.run(
            {**SPEC, "link1_mm": 110, "link2_mm": 90, "payload_g": 1},
            self.root,
            pick=(0.1505, 0.055),
            cube=(0.15, 0.055),
        )
        self.assertTrue(r["success"], r)
        self.assertLess(r["final_error_m"], 0.003)

    def test_full_load_long_arm(self):
        r = sim.run(
            {**SPEC, "link1_mm": 130, "link2_mm": 110, "payload_g": 20},
            self.root,
            pick=(0.1295, 0.025),
            cube=(0.13, 0.025),
        )
        self.assertTrue(r["success"], r)

    def test_collision_is_detected_during_transfer(self):
        r = sim.run(SPEC, self.root, fault="obstacle")
        self.assertFalse(r["success"])
        self.assertEqual(r["reason"], "unexpected contact")
        self.assertEqual(r["last_phase"], "transfer")
        self.assertIn("barrier/cube", r["contact_pairs"])

    def test_jam_cannot_pick(self):
        r = sim.run(SPEC, self.root, fault="jam")
        self.assertFalse(r["success"])
        self.assertEqual(r["reason"], "no bilateral grip")
        self.assertLess(r["peak_lift_m"], 0.0001)

    def test_missed_target_is_independent_of_cube(self):
        r = sim.run(SPEC, self.root, pick=(0.10, -0.02))
        self.assertFalse(r["success"])
        self.assertEqual(r["reason"], "no bilateral grip")

    def test_sensor_dropout_and_operator_stop_latch(self):
        for fault, cause in (("encoder", "encoder timeout"), ("stop", "operator stop")):
            result = sim.run(SPEC, self.root / fault, fault=fault)
            self.assertFalse(result["success"])
            self.assertEqual(result["reason"], cause)
            self.assertEqual(result["last_phase"], "approach")
            with self.assertRaises(FileExistsError):
                sim.run(SPEC, self.root / fault)
        # A deliberate fresh trial is required to recover.
        self.assertTrue(sim.build(SPEC, self.root / "fresh")["success"])

    def test_invalid_fault_and_output_link(self):
        with self.assertRaises(ValueError):
            sim.run(SPEC, self.root, fault="skip_checks")
        (self.root / "scene.xml").symlink_to(self.root / "victim")
        with self.assertRaises(FileExistsError):
            sim.build(SPEC, self.root)
        self.assertFalse((self.root / "victim").exists())

    def test_failed_trial_cannot_pass_build(self):
        with patch.object(
            sim, "run", return_value={"success": False, "reason": "lost grip"}
        ):
            with self.assertRaisesRegex(RuntimeError, "HOLD"):
                sim.build(SPEC, self.root)


if __name__ == "__main__":
    unittest.main()
