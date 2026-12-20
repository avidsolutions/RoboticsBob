"""Convert an offline CSV of simulated operator labels to the training schema."""

from __future__ import annotations
import csv, json, argparse
from pathlib import Path
from .common import require, read
from .learning import clean, collect, demonstration
from .requirements import validate


def ingest(spec, path: Path):
    validate(spec)
    require(
        not path.is_symlink() and path.is_file() and path.stat().st_size <= 64 * 1024,
        "use a small local recording",
    )
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f, strict=True)
        require(
            next(rows, None) == ["stage", "x_m", "y_m", "shoulder_rad", "elbow_rad"],
            "use expected columns in SI",
        )
        extra = []
        for stage, x, y, q1, q2 in rows:
            extra.append(
                demonstration(
                    spec,
                    stage,
                    [float(x), float(y)],
                    [float(q1), float(q2)],
                    "operator",
                )
            )
            require(len(extra) <= 704, "too many examples")
    require(extra, "no teaching data")
    clean(spec, collect(spec) + extra)
    return extra


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("requirements", type=Path)
    ap.add_argument("csv", type=Path)
    a = ap.parse_args()
    print(
        json.dumps(
            ingest(read(a.requirements)["spec"], a.csv), indent=2, allow_nan=False
        )
    )
