"""Regression cases for the non-actuating two-robot mapping lab."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from rb import navigation as nav


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.samples, _ = nav.fixture()

    def test_survey_does_not_read_scoring_truth(self):
        with patch.object(nav, "_truth", side_effect=AssertionError("truth leak")):
            grid, poses = nav.map_scans(self.samples)
        self.assertEqual(len(poses), 45)
        self.assertEqual(len(grid), 223)
        self.assertFalse(grid[(9, 6)])
        self.assertTrue(grid[(9, 5)])
        self.assertNotIn((9, 4), grid)

    def test_corrupt_scan_breaks_map(self):
        for member, value in (
            ("angle_increment", 0.0),
            ("ranges", [0.1, None, 0.1, 0.1]),
            ("ranges", [0.1, 0.1, 0.1, 0.11]),
            ("ranges", [0.1] * 5),
        ):
            samples, _ = nav.fixture()
            samples[1]["scan"][member] = value
            with self.subTest(member=member), self.assertRaises(ValueError):
                nav.map_scans(samples)

    def test_frame_and_time_mismatch(self):
        self.samples[2]["scan"]["header"]["stamp"]["sec"] = 1
        with self.assertRaises(ValueError):
            nav.map_scans(self.samples)
        self.samples[2]["scan"]["header"] = {
            "frame_id": "camera",
            "stamp": {"sec": 2, "nanosec": 0},
        }
        with self.assertRaises(ValueError):
            nav.map_scans(self.samples)

    def test_contradictory_endpoint(self):
        self.samples[1]["scan"]["ranges"][1] = 0.1
        with self.assertRaisesRegex(ValueError, "conflicting"):
            nav.map_scans(self.samples)

    def test_odometry_jump_or_marker_outlier(self):
        for channel, value in (
            ("marker_m", [1.5, 1.5]),
            ("wheel_delta_m", [0.2, 0.2]),
            ("marker_m", [float("nan"), 0.0]),
            ("marker_m", [True, False]),
        ):
            samples, _ = nav.fixture()
            samples[2][channel] = value
            with self.assertRaises(ValueError):
                nav.map_scans(samples)

    def test_default_two_robot_schedule(self):
        grid, _ = nav.map_scans(self.samples)
        a = nav.plan(grid, nav.WEST, nav.EAST)
        with self.assertRaisesRegex(ValueError, "collision"):
            nav.verify(grid, a, nav.plan(grid, nav.EAST, nav.WEST))
        b = nav.plan(grid, nav.EAST, nav.WEST, a)
        self.assertEqual((len(a), len(b)), (13, 16))
        self.assertEqual((b[0], b[-1]), (nav.EAST, nav.WEST))
        self.assertGreater(nav.verify(grid, a, b), 0.0214)

    def test_edge_swap_between_samples(self):
        p, q = (2, 2), (3, 2)
        corridor = {p: False, q: False}
        with self.assertRaisesRegex(ValueError, "edge swap"):
            nav.verify(corridor, [p, q], [q, p])
        with self.assertRaisesRegex(ValueError, "no route"):
            nav.plan(corridor, q, p, [p, q])

    def test_parked_and_future_goal_protection(self):
        grid, _ = nav.map_scans(self.samples)
        reserve = [(1, 2), (2, 2), (3, 2), (4, 2)]
        with self.assertRaisesRegex(ValueError, "parked"):
            nav.plan(grid, (3, 1), (4, 2), reserve)
        b = nav.plan(grid, (3, 1), (3, 2), reserve)
        self.assertGreaterEqual(len(b), 4)
        self.assertGreater(nav.verify(grid, reserve, b), 0)

    def test_unknown_occupied_or_impossible_routes(self):
        grid, _ = nav.map_scans(self.samples)
        for cell in ((0, 0), (9, 5), (-1, 0), (True, 1)):
            with self.assertRaises(ValueError):
                nav.plan(grid, nav.WEST, cell)
        grid[(9, 6)] = True
        with self.assertRaisesRegex(ValueError, "no route"):
            nav.plan(grid, nav.WEST, nav.EAST)

    def test_illegal_paths(self):
        grid, _ = nav.map_scans(self.samples)
        for path in (
            [],
            [(2, 2), (4, 2)],
            [(2, 2), (3, 3)],
            [(0, 0)],
            [(3, 4), (4, 4)],
        ):
            with self.assertRaises(ValueError):
                nav.verify(grid, path, [nav.EAST])

    def test_build_is_reproducible_and_no_overwrites(self):
        with tempfile.TemporaryDirectory() as root:
            a, b = Path(root) / "a", Path(root) / "b"
            report = nav.build(a)
            self.assertFalse(report["physical_authorized"])
            self.assertLess(report["fused_rmse_m"], 0.007)
            self.assertGreater(report["odometry_rmse_m"], 0.13)
            self.assertEqual(report["independent_route_conflict_ticks"], [6])
            ElementTree.parse(a / "routes.svg")
            nav.build(b)
            self.assertEqual(
                {p.name: p.read_bytes() for p in a.iterdir()},
                {p.name: p.read_bytes() for p in b.iterdir()},
            )
            with self.assertRaises(FileExistsError):
                nav.build(a)
