"""Exercise the real case and ensure missing, changed and contradictory evidence fails."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import run


class ReferenceReview(unittest.TestCase):
    def setUp(self):
        spec = json.loads((run.ROOT / "lab/cases.json").read_text(encoding="utf-8"))
        self.name = spec["default"]
        self.case = spec["cases"][self.name]

    def test_demonstration(self):
        run.run(self.name, self.case)

    def test_changed_or_missing_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run.verify_inputs(Path(tmp), self.case)
            path = Path(tmp) / next(iter(self.case["sha256"]))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"synthetic revision")
            with self.assertRaises(ValueError):
                run.verify_inputs(Path(tmp), self.case)

    def test_empty_output_and_runner_error(self):
        for code, output in [(0, ""), (1, " ".join(self.case["expect"]))]:
            with self.assertRaises(ValueError):
                run.check_output(subprocess.CompletedProcess([], code, output, ""), self.case)


if __name__ == "__main__":
    unittest.main()
