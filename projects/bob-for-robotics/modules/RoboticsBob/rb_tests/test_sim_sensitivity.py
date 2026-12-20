"""Opt-in 20-run sensitivity sweep. Print the machine-readable results to stdout."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from rb.sim import run

CASES = (
    (120, 100, 10, 0.14, 0.04),
    (110, 90, 1, 0.15, 0.055),
    (130, 110, 20, 0.13, 0.025),
    (130, 90, 10, 0.15, 0.025),
)
OFFSETS = ((0.0, 0.0), (0.0005, 0.0), (-0.0005, 0.0), (0.0, 0.0005), (0.0, -0.0005))


def sweep() -> list[dict]:
    checks = []
    for upper, forearm, payload, x, y in CASES:
        spec = {
            "name": "PicoSCARA",
            "link1_mm": upper,
            "link2_mm": forearm,
            "payload_g": payload,
            "cube_mm": 20,
        }
        for dx, dy in OFFSETS:
            pick = (x + dx, y + dy)
            cube = (x, y)
            with TemporaryDirectory() as temp:
                out = Path(temp)
                trial = run(spec, out, pick=pick, cube=cube)
                passed = (
                    trial["success"]
                    and trial["peak_lift_m"] >= 0.024
                    and trial["final_error_m"] <= 0.003
                    and not trial["unexpected_contacts"]
                )
                checks.append(
                    {
                        "spec": spec,
                        "cube_m": cube,
                        "pick_m": pick,
                        "expected": "successful grasp, simulated lift at least 24 mm, final XY error at most 3 mm, zero unexpected contacts",
                        "actual": trial,
                        "telemetry_sha256": hashlib.sha256(
                            (out / "telemetry.csv").read_bytes()
                        ).hexdigest(),
                        "status": "PASS" if passed else "FAIL",
                    }
                )
    return checks


if __name__ == "__main__":
    records = sweep()
    print(json.dumps(records, indent=2, allow_nan=False))
    raise SystemExit(0 if all(c["status"] == "PASS" for c in records) else 1)
