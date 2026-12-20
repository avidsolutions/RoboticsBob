"""Integration checks for the application, evidence replay and read-only tool contract."""

import shutil
import tempfile
import unittest
from pathlib import Path

from enterprise import suite
from enterprise.core import VERSION
from enterprise.registry import profiles
from enterprise.review_api import SCHEMA, Snapshot, secret
from partner import parse
from rb.common import files, put, read


class Integrated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.out = cls.root / "scenario"
        cls.checked = suite.run(cls.out)
        cls.rev = cls.checked["revision"]

    def copy(self):
        return shutil.copytree(self.out, self.root / self._testMethodName)

    def alter(self, out):
        inventory = files(out)
        inventory.pop("manifest.json")
        put(out / "manifest.json", inventory)
        with self.assertRaises(ValueError):
            suite.verify(out)

    def test_full_cycle(self):
        self.assertEqual(suite.verify(self.out, self.rev), self.checked)
        report = read(self.out / "report.json")
        self.assertIs(report["physical_authorized"], False)
        self.assertEqual(report["production_release"], "HOLD")
        self.assertEqual(report["contracts"], 225)
        self.assertEqual(len(report["journal"]["destinations"]), 6)
        self.assertEqual(report["journal"]["pending"], 0)
        self.assertEqual(
            len((self.out / "events.ndjson").read_bytes().splitlines()),
            report["journal"]["event_count"],
        )
        kpis = report["kpis"]
        self.assertEqual(
            [kpis[w]["verified"] for w in report["workflows"]], [2, 999, 2]
        )
        self.assertEqual(kpis["warehouse"]["unverified_completions"], 1)
        self.assertEqual({i["area"] for i in report["issues"]}, set(suite.PROFILES))
        self.assertIn(
            'roboticsbob_verified{workflow="warehouse",environment="simulation"} 999\n',
            (self.out / "metrics.prom").read_text(),
        )
        self.assertNotIn("__RESULTS__", (self.out / "index.html").read_text())
        self.assertFalse(read(self.out / "erp-preview.json")["posted"])

    def test_challenger_does_not_promote(self):
        path = self.out / "maintenance"
        challenger = read(path / "candidate.json")
        original = read(path / "detector-comparison.json")
        self.assertFalse(original["methods"]["conditioned"]["frozen_budget_met"])
        self.assertFalse(challenger["promoted"])
        self.assertTrue(challenger["passes_simulation"])
        self.assertEqual(
            challenger["input_scores_sha256"],
            "4e4de4463a47c4e47f32e7d09eff8005f507ceec46311658fe645658bd09234b",
        )
        self.assertLessEqual(challenger["calibration_false_alarms"], 25)
        self.assertEqual(challenger["held_out"]["tp"], 4950)
        self.assertEqual(challenger["held_out"]["fp"], 35)
        self.assertEqual(read(path / "detector.json")["threshold"], 4)

    def test_cannot_overwrite(self):
        with self.assertRaises(FileExistsError):
            suite.run(self.out)
        with self.assertRaises(ValueError):
            suite.run(suite.BASE / "reports")
        with self.assertRaises(ValueError):
            suite.run(self.root / "not-created", seed=True)
        self.assertFalse((self.root / "not-created").exists())

    def test_tampering_and_pin(self):
        with self.assertRaises(ValueError):
            suite.verify(self.out, "0" * 64)
        bad = self.copy()
        (bad / "index.html").write_text("modified")
        with self.assertRaises(ValueError):
            suite.verify(bad)
        inventory = files(bad)
        inventory.pop("manifest.json")
        put(bad / "manifest.json", inventory)
        with self.assertRaises(ValueError):
            suite.verify(bad, self.rev)

    def test_downstream_receipts_required(self):
        bad = self.copy()
        p = bad / "warehouse/orders.csv"
        lines = p.read_text().splitlines()
        lines[1] = lines[2]
        p.write_text("\n".join(lines) + "\n")
        self.alter(bad)

    def test_mes_evidence_reordered(self):
        bad = self.copy()
        p = bad / "assembly/sequence.json"
        put(p, list(reversed(read(p))))
        self.alter(bad)

    def test_recheck_tampered(self):
        bad = self.copy()
        p = bad / "maintenance/records.json"
        data = read(p)
        data["INC101"]["closure_evidence"]["observations"][1]["accepted"] = False
        put(p, data)
        self.alter(bad)

    def test_event_loss(self):
        bad = self.copy()
        p = bad / "events.ndjson"
        p.write_bytes(p.read_bytes().split(b"\n", 1)[1])
        self.alter(bad)

    def test_refuse_extra_link(self):
        bad = self.copy()
        (bad / "link").symlink_to(self.out / "report.json")
        with self.assertRaises(ValueError):
            suite.verify(bad)

    def test_signed_review_tool_boundary(self):
        token = b"x" * 42
        with self.assertRaises(ValueError):
            Snapshot(self.out, "1" * 64, token)
        snapshot = Snapshot(self.out, self.rev, token)
        self.assertEqual(set(SCHEMA["paths"]), set(snapshot.pages))
        auth = [b"Bearer " + token]
        for path in snapshot.pages:
            status, body = snapshot.respond("GET", path, auth)
            self.assertEqual(status, 200)
            value = parse(body)
            self.assertEqual(value["revision"], self.rev)
            self.assertFalse(value["physical_authorized"])
            self.assertNotIn(token, body)
            self.assertEqual(snapshot.respond("GET", path, [])[0], 401)
            self.assertEqual(snapshot.respond("GET", path, auth * 2)[0], 401)
            self.assertEqual(snapshot.respond("GET", path, [b"invalid"])[0], 401)
            self.assertEqual(snapshot.respond("POST", path, auth)[0], 405)
            self.assertEqual(snapshot.respond("GET", path + "?raw=1", auth)[0], 404)

    def test_secret_not_embedded(self):
        p = self.root / "test-credential"
        p.write_bytes(b"a" * 48 + b"\n")
        p.chmod(0o600)
        self.assertEqual(secret(p), b"a" * 48)
        p.chmod(0o644)
        with self.assertRaises(ValueError):
            secret(p)
        p.chmod(0o600)
        link = self.root / "link"
        link.symlink_to(p)
        with self.assertRaises(ValueError):
            secret(link)
        p.write_bytes(b"x" * 30)
        with self.assertRaises(ValueError):
            secret(p)

    def test_catalog_only(self):
        out = self.root / "catalog"
        checked = suite.run(out, "catalog")
        self.assertEqual(checked["status"], "CONSISTENT")
        self.assertEqual(len(read(out / "contracts.json")), 225)
        self.assertFalse((out / "kpis.json").exists())

    def test_bob_entries(self):
        package = read(suite.BASE / "manifest/package.json")
        self.assertEqual(package["version"], VERSION)
        self.assertEqual(
            set(package["commands"]),
            {p.stem for p in (suite.BASE / ".bob/commands").glob("*.md")},
        )
        self.assertEqual(
            set(package["skills"]),
            {p.parent.name for p in (suite.BASE / ".bob/skills").glob("*/SKILL.md")},
        )
        self.assertEqual(
            sorted(p["rank"] for p in profiles().values()), list(range(1, 26))
        )
        for p in profiles().values():
            self.assertEqual(
                sum(
                    x * y
                    for x, y in zip(p["ratings"], (30, 25, 20, 15, 10), strict=True)
                )
                / 5,
                p["score"],
            )
