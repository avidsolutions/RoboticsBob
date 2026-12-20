"""Run reviewed synthetic cases from an extracted project, never in the source module."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify_inputs(root, case):
    for name, digest in case["sha256"].items():
        path = root / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(
                f"Changed or missing fixture {name}. Restore a clean copy for the reference run."
            )


def check_output(result, case):
    if result.returncode != 0:
        raise ValueError(
            f"Runner exited {result.returncode}. Check LAB.md and the module prerequisites. "
            + result.stderr.strip()[-450:]
        )
    output = result.stdout or result.stderr
    for marker in case["expect"]:
        if marker not in output:
            raise ValueError(
                f"Missing reference result {marker!r}. Hold the handoff and check the revision."
            )
    if "packet" in case and json.loads(output) != case["packet"]:
        raise ValueError(
            "The computed packet differs from the worked packet. Compare the inputs and rules."
        )


def run(name, case, verbose=False):
    folder = ROOT / "modules" / name
    verify_inputs(folder, case)
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp).resolve()
        target = scratch / name
        shutil.copytree(folder, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        env = dict(
            os.environ,
            TMPDIR=str(scratch),
            BOB_OPS_STATE=str(scratch / "ops-state"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
        )
        result = subprocess.run(
            [sys.executable, *case["entry"][1:]],
            cwd=target,
            check=False,
            env=env,
            text=True,
            capture_output=True,
            timeout=150,
        )
        check_output(result, case)
        if verbose:
            print(result.stdout or result.stderr)
        print(f"PASS  {name}  ·  " + "  ·  ".join(case["expect"]))


def main():
    spec = json.loads((ROOT / "lab/cases.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--case", choices=list(spec["cases"]))
    group.add_argument("--all", action="store_true")
    group.add_argument("--list", action="store_true")
    parser.add_argument("--show", action="store_true", help="Show the complete local output")
    args = parser.parse_args()
    if args.list:
        for name, case in spec["cases"].items():
            print(name, "·", case["title"])
        return 0
    names = list(spec["cases"]) if args.all else [args.case or spec["default"]]
    if not names:
        parser.error("No cases in this distribution")
    for name in names:
        try:
            run(name, spec["cases"][name], args.show)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            print(f"HOLD  {name}  ·  {exc}", file=sys.stderr)
            return 2
    print("Synthetic rehearsal only. No external action has been approved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
