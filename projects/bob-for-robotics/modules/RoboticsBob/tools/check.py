"""Run all discovered package checks; write evidence outside the source tree."""

import json, os, subprocess, sys, unittest
from pathlib import Path
from datetime import datetime, timezone

root = Path.cwd().resolve()
sys.path.insert(0, str(root))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
records = []


class Ledger(unittest.TextTestResult):
    def startTest(self, t):
        self.idx = len(records)
        records.append(
            dict(
                case=t.id(),
                expected=t.shortDescription()
                or "all assertions in " + t.id() + " hold",
                actual="pending",
                status="FAIL",
            )
        )
        super().startTest(t)

    def update(self, state, note):
        records[self.idx].update(status=state, actual=note)

    def addSuccess(self, t):
        self.update("PASS", "All assertions held")
        super().addSuccess(t)

    def addError(self, t, e):
        self.update("FAIL", str(e[1])[:512])
        super().addError(t, e)

    def addFailure(self, t, e):
        self.update("FAIL", str(e[1])[:512])
        super().addFailure(t, e)

    def addSkip(self, t, reason):
        self.update("SKIP", str(reason))
        super().addSkip(t, reason)

    def addSubTest(self, t, sub, err):
        if err:
            self.update("FAIL", str(err[1])[:512])
        super().addSubTest(t, sub, err)


def main(dest):
    if dest.resolve().is_relative_to(root):
        raise ValueError("Use a separate evidence directory")
    dest.mkdir(exist_ok=True, parents=True)
    counts = {}
    for folder, pattern in [
        (".", "test_*.py"),
        ("tests", "test_*.py"),
        ("lab", "run.py"),
        ("rb_tests", "test_*.py"),
        ("enterprise_tests", "test_*.py"),
    ]:
        if not Path(folder).is_dir():
            continue
        suite = unittest.TestLoader().discover(folder, pattern=pattern)
        result = unittest.TextTestRunner(resultclass=Ledger, verbosity=1).run(suite)
        counts[folder] = result.testsRun
    report = dict(
        time=datetime.now(timezone.utc).isoformat(),
        python=sys.version.split()[0],
        suites=counts,
        tests=records,
    )
    (dest / "tests.json").write_text(json.dumps(report, indent=2))
    for script, args, key in [
        ("evaluate.py", [], "checks"),
        ("trials.py", ["plan"], "trial-plan"),
        ("partner.py", ["compare", "examples/compare-hold.json"], "joint-limit"),
    ]:
        p = subprocess.run(
            [sys.executable, "-B", script, *args],
            capture_output=True,
            check=False,
            timeout=30,
        )
        if p.returncode != (2 if key == "joint-limit" else 0):
            raise RuntimeError(key + " failed " + p.stderr.decode()[:200])
        obj = json.loads(p.stdout)
        if key == "checks":
            assert obj["passed"] == 15 and obj["failed"] == 0
        if key == "joint-limit":
            row = obj["result"]["comparisons"][1]
            assert (
                obj["result"]["status"] == "HOLD"
                and abs(row["position"] - row["upper"] - 0.001) < 1e-12
            )
        (dest / (key + ".json")).write_bytes(p.stdout)
    print(json.dumps(counts))
    if any(x["status"] != "PASS" for x in records) or sum(counts.values()) < 50:
        sys.exit(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
