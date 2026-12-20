"""Synthetic simulation exports, independent of ROS installations."""

import copy
import itertools
import json
import unittest
from pathlib import Path

import engine


def fixture(name):
    return json.loads((Path(__file__).parent / "examples" / f"{name}.json").read_text())


class TestRobotics(unittest.TestCase):
    def test_snapshots_and_recovery(self):
        for route in ("match", "inspect", "trace", "compare", "reconcile"):
            for suffix, status in (("", "REVIEW"), ("-hold", "HOLD"), ("", "REVIEW")):
                with self.subTest(route=route, status=status):
                    request = fixture(route + suffix)
                    original = copy.deepcopy(request)
                    result = engine.run(route, request)
                    self.assertEqual(result["status"], status)
                    self.assertEqual(bool(result["issues"]), status == "HOLD")
                    self.assertEqual(request, original)
                    json.dumps(result, allow_nan=False)

    def test_all_qos_directions(self):
        data = fixture("match")
        for r1, r2, d1, d2 in itertools.product(range(2), repeat=4):
            for role, r, d in (("publisher", r1, d1), ("subscriber", r2, d2)):
                data[role]["reliability"] = ["BEST_EFFORT", "RELIABLE"][r]
                data[role]["durability"] = ["VOLATILE", "TRANSIENT_LOCAL"][d]
            result = engine.run("match", data)
            self.assertEqual(result["status"] == "REVIEW", r1 >= r2 and d1 >= d2)
            self.assertEqual(result["historical_qos_match"], r1 >= r2 and d1 == d2 == 1)

    def test_unresolved_or_mismatched_endpoint(self):
        for key, value in (
            ("topic", "/other/scan"),
            ("topic_type", "std_msgs/msg/String"),
            ("reliability", "SYSTEM_DEFAULT"),
            ("durability", "UNKNOWN"),
        ):
            data = fixture("match")
            data["publisher"][key] = value
            self.assertEqual(engine.run("match", data)["status"], "HOLD")

    def test_scan_boundaries(self):
        good = engine.run("inspect", fixture("inspect"))
        self.assertEqual(good["observed_range_m"], [0.2, 5.0])
        self.assertEqual(good["valid_fraction"], 0.75)
        self.assertEqual(good["missing"], 1)
        bad = engine.run("inspect", fixture("inspect-hold"))
        self.assertEqual(bad["usable"], 1)
        self.assertEqual(bad["outside_bounds"], 2)

    def test_scan_gaps(self):
        for key, value in (
            ("ranges", []),
            ("ranges", [None] * 4),
            ("ranges", [1.0] * 3),
            ("intensities", [1]),
            ("angle_max", 0.9),
        ):
            data = fixture("inspect")
            data["scan"][key] = value
            self.assertEqual(engine.run("inspect", data)["status"], "HOLD")
        data = fixture("inspect")
        data["expected_frame"] = "robot2/laser"
        self.assertIn("frame mismatch", engine.run("inspect", data)["issues"])

    def test_transform_coverage(self):
        data = fixture("trace")
        data["tf_static"]["transforms"][0]["transform"] = {
            "translation": dict(x=0, y=0, z=0),
            "rotation": dict(x=0, y=0, z=0, w=1),
        }
        for when in (9, 10, 11):
            data["stamp"]["sec"] = when
            result = engine.run("trace", data)
            self.assertEqual(
                result["sensor_to_parent"], ["laser", "base_link", "odom", "map"]
            )
            self.assertEqual(len(result["dynamic_windows"]), 2)
            self.assertEqual(result["status"], "REVIEW")
        data["stamp"]["nanosec"] = 1
        self.assertEqual(len(engine.run("trace", data)["issues"]), 2)
        self.assertEqual(len(engine.run("trace", fixture("trace-hold"))["issues"]), 2)

    def test_invalid_chains(self):
        for failure in ("missing", "cycle", "above", "multiple", "reset", "conflict"):
            with self.subTest(failure=failure):
                data = fixture("trace")
                static = data["tf_static"]["transforms"]
                moving = data["tf"]["transforms"]
                if failure == "missing":
                    static.clear()
                elif failure == "cycle":
                    static[0]["header"]["frame_id"] = "laser"
                elif failure == "above":
                    static.append(
                        dict(header=static[0]["header"], child_frame_id="map")
                    )
                elif failure == "multiple":
                    moving[2]["header"]["frame_id"] = "other"
                elif failure == "reset":
                    moving.reverse()
                else:
                    moving.append(static[0])
                self.assertEqual(engine.run("trace", data)["status"], "HOLD")

    def test_joint_names_and_units(self):
        report = engine.run("compare", fixture("compare"))
        r, p = report["comparisons"]
        self.assertEqual((r["unit"], r["position"]), ("rad", -1.2))
        self.assertEqual((p["unit"], p["position"]), ("m", 0.03))
        held = engine.run("compare", fixture("compare-hold"))
        self.assertEqual(held["issues"], ["slide position outside model limits"])
        for change in (
            {"limits": {}},
            {"type": "continuous"},
            {"name": "other"},
            {"limits": {"lower": 5, "upper": 1}},
        ):
            data = fixture("compare")
            data["model"]["movable_joints"][0].update(change)
            self.assertEqual(engine.run("compare", data)["status"], "HOLD")

    def test_invalid_numeric_and_field_types(self):
        for route, key, value in (
            ("compare", "state.position", [0.03, False]),
            ("compare", "state.velocity", [1]),
            ("compare", "state.name", ["slide", "slide"]),
            ("compare", "model.links", True),
            ("compare", "model.movable_joints", "not an array"),
            ("inspect", "min_valid_fraction", -1),
            ("inspect", "min_valid_fraction", 1.001),
            ("inspect", "min_valid_fraction", 0),
            ("inspect", "scan.range_min", -1),
            ("inspect", "scan.angle_increment", 0),
            ("inspect", "scan.scan_time", -0.1),
            ("inspect", "scan.header", False),
            ("inspect", "scan.ranges", [1] * 65537),
            ("match", "subscriber.topic", "relative"),
            ("match", "publisher.topic_type", None),
            ("match", "publisher.durability", {}),
            ("match", "subscriber.reliability", 1),
            ("trace", "tf.transforms", False),
            ("trace", "stamp.sec", 2**31),
            ("trace", "stamp.nanosec", -1),
            ("trace", "stamp.sec", 2.5),
        ):
            with self.subTest(route=route, key=key):
                data = fixture(route)
                target = data
                fields = key.split(".")
                for name in fields[:-1]:
                    target = target[name]
                target[fields[-1]] = value
                with self.assertRaises(ValueError):
                    engine.run(route, data)
        for value in ("Infinity", "NaN", [], True, "unknown"):
            data = fixture("compare")
            data["model"]["movable_joints"][0]["limits"]["lower"] = value
            with self.assertRaises(ValueError):
                engine.run("compare", data)

    def test_mixed_capture_is_held_even_when_inputs_pass(self):
        result = engine.run("reconcile", fixture("reconcile-hold"))
        self.assertEqual(result["issues"], ["different capture IDs"])
        self.assertTrue(
            all(r["status"] == "REVIEW" for r in result["reports"].values())
        )
        for key in ("match", "inspect", "trace"):
            data = fixture("reconcile")
            data[key] = fixture(key + "-hold")
            self.assertEqual(engine.run("reconcile", data)["status"], "HOLD")

    def test_cross_export_inconsistency(self):
        for change in ("topic", "type", "stamp", "frame"):
            data = fixture("reconcile")
            if change == "topic":
                data["scan_topic"] = "/other/scan"
            elif change == "type":
                for endpoint in data["match"].values():
                    endpoint["topic_type"] = "std_msgs/msg/String"
            elif change == "stamp":
                data["trace"]["stamp"]["nanosec"] = 1
            else:
                data["inspect"]["expected_frame"] = "other"
                data["inspect"]["scan"]["header"]["frame_id"] = "other"
            result = engine.run("reconcile", data)
            self.assertTrue(
                all(r["status"] == "REVIEW" for r in result["reports"].values())
            )
            self.assertEqual(result["status"], "HOLD")
        data["captures"]["trace"] = False
        with self.assertRaises(ValueError):
            engine.run("reconcile", data)

    def test_reject_malformed(self):
        for route in ("match", "inspect", "trace", "compare", "reconcile"):
            for data in (None, {}, [], dict(fixture(route), action="publish")):
                with self.assertRaises(ValueError):
                    engine.run(route, data)
        for value in (True, float("nan"), float("inf"), "0.9", 10**100):
            data = fixture("inspect")
            data["scan"]["ranges"][0] = value
            with self.assertRaises(ValueError):
                engine.run("inspect", data)
        data = fixture("trace")
        data["stamp"]["nanosec"] = 10**9
        with self.assertRaises(ValueError):
            engine.run("trace", data)
        with self.assertRaises(ValueError):
            engine.run("publish", {})


if __name__ == "__main__":
    unittest.main()
