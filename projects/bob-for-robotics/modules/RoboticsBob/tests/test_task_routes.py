import sqlite3
import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from robotics import CATALOG, plan
from setup_workspace import profile
from task_routes import task

PROMPTS = {
    "microduck": "Make a little two-legged robot walk.",
    "oomwoo": "Can the robot sweep my apartment?",
    "rebot": "Test a tabletop arm before buying it.",
    "lerobot": "Teach the arm by showing it how to sort parts.",
    "text-to-cad": "Make a printable bracket for my wrist camera.",
    "lingbot-map": "Map the workshop from a phone video.",
    "supermimic": "Get my humanoid to copy a dance.",
    "lingbot-vla": "Make the robot follow verbal instructions.",
    "aspire": "Find out why the gripper keeps dropping the cup.",
}


class TaskRouting(unittest.TestCase):
    def test_each_outcome_routes_offline(self):
        self.assertEqual({k for k, v in CATALOG.items() if "task" in v}, set(PROMPTS))
        offline = Mock(side_effect=AssertionError)
        for expected, goal in PROMPTS.items():
            with self.subTest(expected=expected):
                result = task(CATALOG, goal, fetch=offline)
                self.assertEqual(result["id"], expected)
                self.assertTrue(result["steps"] and result["reference"])
        offline.assert_not_called()

    def test_ambiguous_unrelated_and_explicit(self):
        self.assertEqual(task(CATALOG, "Clean the floor and design a bracket")["status"], "multiple")
        self.assertEqual(task(CATALOG, "Review the quarterly budget")["status"], "no-match")
        self.assertEqual(task(CATALOG, "my saved clip", "lingbot-map")["id"], "lingbot-map")

    def test_integrity_failures_preserve_the_recipe(self):
        for data in [b"different", b""]:
            result = task(CATALOG, "rebot", load=True, fetch=lambda _: data)
            self.assertIn("differs", result["source_issue"])
            self.assertEqual(result["evidence"]["scope"], "bundled procedure")
        with tempfile.TemporaryDirectory() as directory:
            result = task(CATALOG, "rebot", checkout=Path(directory))
            self.assertIn("source_issue", result)

    def test_setup_profile_preserves_previous_goal_on_failure(self):
        with sqlite3.connect(":memory:") as db:
            saved = profile(db, "bench", "expert", PROMPTS["rebot"])
            self.assertEqual(saved["plan"], profile(db, "bench")["plan"])
            with self.assertRaises(ValueError):
                profile(db, "bench", "expert", "something unrelated")
            self.assertEqual(profile(db, "bench")["plan"], saved["plan"])
        self.assertEqual(plan("expert", "workshop")["start_with"][0], "sqlite")
