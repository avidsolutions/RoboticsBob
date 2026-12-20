"""Build a portable HTML report from the measured scenario records."""

import json
from pathlib import Path

from rb.common import read

from .registry import profiles


def render(out, report, package=False):
    data = {
        "report": report,
        "profiles": list(profiles().values()),
        "scenario": {
            name: read(out / name / "summary.json") for name in report["workflows"]
        },
        "events": read(out / "maintenance/events.json"),
        "candidate": read(out / "maintenance/candidate.json"),
        "sensor": read(out / "maintenance/detector-comparison.json"),
        "trials": read(out / "maintenance/benchmark.json")["categories"],
        "paired": read(out / "benchmark/summary.json") if report["paired"] else None,
        "compare": (out / "assembly/comparison.html").is_file(),
        "bundle": package,
    }
    s = Path(__file__).with_name("console.html").read_text()
    s = s.replace(
        "__RESULTS__",
        json.dumps(data, allow_nan=False, separators=(",", ":")).replace(
            "<", "\\u003c"
        ),
    )
    s = s.replace("__ROOT__", "demonstrations/" if package else "")
    (out.parent / "Start.html" if package else out / "index.html").write_text(
        s, encoding="utf-8"
    )
