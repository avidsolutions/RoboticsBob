import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import providers
import robotics


class SetupTests(unittest.TestCase):
    def test_catalog(self):
        rows = json.loads((robotics.HERE / "integrations/catalog.json").read_text())
        self.assertEqual(len(rows), len(robotics.CATALOG))
        for row in rows:
            self.assertTrue(row["docs"].startswith("https://"))
            self.assertTrue((robotics.HERE / row["skill"]).is_file())
            self.assertTrue(row["access"] and row["first_check"])
        for first, later in robotics.TRACKS.values():
            self.assertTrue(set(first + later) <= robotics.CATALOG.keys())

    def test_tiers_and_demo(self):
        self.assertEqual(robotics.plan("beginner", "workshop")["start_with"], ["sqlite"])
        self.assertIn("opencv", robotics.plan("expert", "workshop")["start_with"])
        self.assertEqual([r["current"] for r in robotics.demo()], ["A", "unknown", "B"])
        self.assertEqual(robotics.demo()[1]["last_seen"], "A")

    def test_private_evidence(self):
        t = datetime(2026, 1, 2, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as dir_, sqlite3.connect(":memory:") as db:
            f = Path(dir_) / "trace"
            f.write_text("fixture")
            a = SimpleNamespace(op="record", observed=t.isoformat(), context="rig-r1",
                                ttl_hours=1, scope="fixture", version="1", evidence=f, integration="sqlite")
            robotics.journal(db, a, t)
            robotics.journal(db, a, t)
            s = SimpleNamespace(op="status", context="rig-r1")
            self.assertEqual(robotics.journal(db, s, t)[0]["state"], "fresh")
            self.assertEqual(robotics.journal(db, s, t + timedelta(hours=1))[0]["state"], "expired")
            self.assertEqual(robotics.journal(db, SimpleNamespace(op="status", context="rig-r2"), t), [])
            f.write_text("changed")
            self.assertEqual(robotics.journal(db, s, t)[0]["state"], "evidence-changed")
            with self.assertRaises(ValueError):
                robotics.journal(db, a, t)
            f.unlink()
            self.assertEqual(robotics.journal(db, s, t)[0]["state"], "evidence-unavailable")

    def test_tripo(self):
        api = Mock(return_value={"code": 0, "data": {"balance": 0, "secret": "omit"}})
        self.assertEqual(providers.tripo(fetch=api), {"balance": 0})
        api.assert_called_once_with("https://openapi.tripo3d.ai/v3/account/balance", "TRIPO_API_KEY")
        for bad in ({"code": 1, "data": {"balance": 8}}, {"code": 0, "data": {}}):
            with self.assertRaises(ValueError):
                providers.tripo(fetch=lambda *args: bad)
        job = "123e4567-e89b-42d3-a456-426614174000"
        api.return_value = {"code": 0, "data": {"task_id": job, "status": "success", "output": "omit"}}
        self.assertEqual(providers.tripo(job, api), {"status": "success"})
        api.assert_called_with("https://openapi.tripo3d.ai/v3/tasks/" + job, "TRIPO_API_KEY")
        api.return_value["data"].update(files_expired=False, files_expire_at="2026-12-09T00:00:00Z")
        self.assertEqual(providers.tripo(job, api), {"status":"success", "files_expired":False,
            "files_expire_at":"2026-12-09T00:00:00Z"})
        del api.return_value["data"]["task_id"]
        with self.assertRaises(ValueError):
            providers.tripo(job, api)
        with self.assertRaises(ValueError):
            providers.tripo("../escape", api)

    def test_onshape(self):
        document = "a" * 24
        self.assertEqual(providers.onshape(document, lambda *_: {"id": document})["id"], document)
        with self.assertRaises(ValueError):
            providers.onshape(document, lambda *_: {"id": "wrong"})
        with self.assertRaises(ValueError):
            providers.onshape("a/b", lambda *_: {})

    @unittest.skipUnless(find_spec("cadquery"), "optional CAD dependency")
    def test_cad(self):
        self.assertEqual(providers.cad_roundtrip()["dimensions_mm"], [20, 10, 3])
