"""Optional cross-engine regression. Run as a module in the separate Drake environment."""

from __future__ import annotations

import argparse
import csv
import json
import tempfile
from pathlib import Path

from rb.sim_drake import _snapshot, verify


def qualify(root: Path) -> list[dict]:
    records = []

    def check(directory: Path, expected: str, expected_fragment: str = ""):
        try:
            evidence = verify(directory)
            status = "PASS"
        except ValueError as exc:
            evidence = str(exc)
            status = "HOLD"
        if status != expected or expected_fragment not in str(evidence):
            raise AssertionError((directory.name, expected, status, evidence))
        records.append(
            dict(
                name=directory.name,
                expected=expected,
                actual=status,
                evidence=evidence,
                test="PASS",
            )
        )

    for name in (
        "simulation",
        "operation",
        "qualification/generalization-1",
        "qualification/generalization-2",
    ):
        check(root / name, "PASS")
    check(root / "qualification/obstacle", "HOLD", "only completed")
    with tempfile.TemporaryDirectory() as temp:
        for variant, issue in (
            ("xml", "URDF differs"),
            ("row", "tool position mismatch"),
            ("bound", "outside URDF limits"),
            ("truncated", "incomplete trial"),
        ):
            out = Path(temp) / variant
            out.mkdir()
            for file in ("picoscara.urdf", "plan.json", "result.json", "telemetry.csv"):
                (out / file).write_bytes(_snapshot(root / "simulation" / file, 2**20))
            if variant == "xml":
                (out / "picoscara.urdf").write_text("<robot name='wrong'/>")
            else:
                path = out / "telemetry.csv"
                with path.open() as handle:
                    rows = list(csv.reader(handle))
                if variant == "row":
                    rows[5][rows[0].index("tcp_x")] = "2.0"
                if variant == "bound":
                    rows[2][rows[0].index("shoulder")] = "4.2"
                if variant == "truncated":
                    rows.pop()
                with path.open("w", newline="") as handle:
                    csv.writer(handle).writerows(rows)
            check(out, "HOLD", issue)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root",
        type=Path,
        help="Completed example project with simulation and operation",
    )
    print(json.dumps(qualify(parser.parse_args().root), indent=2, allow_nan=False))
