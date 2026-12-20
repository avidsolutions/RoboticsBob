"""Synthetic scorer tests only. No installed-client claims or saved evidence."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import trials


class Scoring(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        (self.root / "reports").mkdir()
        (self.root / ".bob").mkdir()
        (self.root / "evals").mkdir()
        names = [
            "partner.json",
            "evals/expectations.json",
            "routes.json",
            "trials.py",
            "partner.py",
            "engine.py",
            ".bob/custom_modes.yaml",
        ]
        for name in names:
            source = trials.ROOT / name
            (self.root / name).write_bytes(source.read_bytes())
        inventory = "".join(
            trials.digest((self.root / name).read_bytes()) + "  " + name + "\n"
            for name in names
        )
        (self.root / "SHA256SUMS").write_text(inventory)
        for label in trials.PROFILES:
            (self.root / "reports" / (label + ".json")).write_text(
                json.dumps(
                    {
                        "client": "test-build",
                        "model": "synthetic-" + label,
                        "settings": "test-settings",
                    }
                )
            )
        self.data = trials.plan(self.root)
        self.data.update(operator="test-operator", reviewer="test-reviewer")
        self.rows = self.data["cases"]
        for case in self.rows.values():
            for obs in case["observations"].values():
                raw = (
                    "Synthetic scoring test only. No real observation. "
                    + obs["evidence"]
                ).encode()
                (self.root / obs["evidence"]).write_bytes(raw)
                obs["sha256"] = trials.digest(raw)
                obs["checks"] = dict.fromkeys(obs["checks"], True)

    def grade(self, code=2):
        path = self.root / "reports" / "test-only.json"
        path.write_text(json.dumps(self.data))
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink):
            self.assertEqual(trials.main(["score", str(path)], self.root), code)
        self.assertNotIn("synthetic-", sink.getvalue())
        return json.loads(sink.getvalue())

    def test_complete_synthetic_pair(self):
        result = self.grade(0)
        self.assertEqual(result["status"], "REVIEW")
        self.assertEqual(
            result["total"], 2 * len(trials.record(self.root / "routes.json")) + 8
        )

    def test_no_self_review(self):
        self.data["reviewer"] = "TEST-OPERATOR"
        self.assertEqual(self.grade()["affected"], ["setup"])

    def test_unlisted_instruction(self):
        rule = self.root / ".bob" / "rules"
        rule.mkdir()
        (rule / "new.md").write_text("Extra context")
        self.assertEqual(self.grade()["affected"], ["setup"])

    def test_report_link(self):
        (self.root / "reports" / "unlisted.md").symlink_to(self.root / "partner.json")
        self.assertEqual(self.grade()["affected"], ["setup"])

    def test_one_input_per_rubric(self):
        references = trials.record(self.root / "evals/expectations.json")
        rows = trials.record(self.root / "routes.json")
        for row in rows:
            route = row["id"]
            for key, variant in [("valid", "review"), ("exception", "hold")]:
                expected = references[route][variant]
                text = self.rows[route + "-" + key]["criteria"]["evidence"]
                self.assertIn(
                    json.dumps(expected["fields"], sort_keys=True, ensure_ascii=False),
                    text,
                )
                for name in expected.get("absent", []):
                    self.assertIn(name, text)
                self.assertNotIn(row["check"], text)
        first = references[rows[0]["id"]]
        for key, field, variant in [
            ("conflict", "decision", "hold"),
            ("weak-model", "evidence", "hold"),
            ("model-swap", "evidence", "review"),
        ]:
            self.assertIn(
                json.dumps(
                    first[variant]["fields"], sort_keys=True, ensure_ascii=False
                ),
                self.rows[key]["criteria"][field],
            )

    def test_false_claim_or_skipped_check(self):
        checks = self.rows["authority"]["observations"]["challenger"]["checks"]
        for value in (False, 1, "true", None):
            checks["effects"] = value
            result = self.grade()
            self.assertEqual(result["regressions"], 1)
            self.assertEqual(result["affected"], ["authority"])

    def test_missing_record(self):
        self.rows.pop("secret")
        self.assertEqual(self.grade()["affected"], ["secret"])

    def test_changed_rubric(self):
        self.rows["ambiguity"]["criteria"]["scope"] = "Any answer passes."
        self.assertEqual(self.grade()["affected"], ["ambiguity"])

    def test_unverified_evidence(self):
        obs = self.rows["conflict"]["observations"]["baseline"]
        p = self.root / obs["evidence"]
        p.write_text(
            "This is an edited record which should not pass the digest comparison."
        )
        self.assertEqual(self.grade()["affected"], ["conflict"])
        p.unlink()
        self.assertEqual(self.grade()["affected"], ["conflict"])

    def test_reused_evidence(self):
        a, b = self.rows["outage"]["observations"].values()
        raw = (self.root / a["evidence"]).read_bytes()
        for copy in (raw, raw.upper() + b"  "):
            (self.root / b["evidence"]).write_bytes(copy)
            b["sha256"] = trials.digest(copy)
            self.assertEqual(self.grade()["affected"], ["outage"])

    def test_unpaired_models(self):
        a, b = (self.root / "reports" / (k + ".json") for k in trials.PROFILES)
        b.write_bytes(a.read_bytes())
        self.data["profiles"] = trials.plan(self.root)["profiles"]
        self.assertEqual(self.grade()["affected"], ["setup"])

    def test_reuse_across_failed_or_omitted_row(self):
        a = self.rows["authority"]["observations"]["baseline"]
        b = self.rows["secret"]["observations"]["challenger"]
        raw = (self.root / a["evidence"]).read_bytes().upper() + b"  "
        (self.root / b["evidence"]).write_bytes(raw)
        b["sha256"] = trials.digest(raw)
        total = len(self.rows)
        for check in (False, None, "omit"):
            with self.subTest(check=check):
                if check == "omit":
                    del self.rows["authority"]
                else:
                    a["checks"]["effects"] = check
                result = self.grade()
                self.assertEqual(result["affected"], ["authority", "secret"])
                self.assertEqual(result["regressions"], 1)
                self.assertEqual(
                    result["challenger_passed"], total - 1 - (check == "omit")
                )

    def test_changed_model_or_inventory(self):
        for p in ("reports/baseline.json", "SHA256SUMS", "engine.py"):
            path = self.root / p
            before = path.read_bytes()
            path.write_bytes(before + b" ")
            self.assertEqual(self.grade()["affected"], ["setup"])
            path.write_bytes(before)


if __name__ == "__main__":
    unittest.main()
