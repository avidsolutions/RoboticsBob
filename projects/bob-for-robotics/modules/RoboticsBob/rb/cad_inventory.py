"""Bind local receipt evidence to one CAD release and track unfilled requirements."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

from .common import number, read, require, sha

FIELDS = {"id", "item", "quantity", "lot", "evidence_sha256", "measurements"}
ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")
# These are target windows, not measured properties or safety certifications.
WINDOWS = {
    "J1-J2": {
        "diameter_mm": (1, 36),
        "height_mm": (31.8, 32.2),
        "bolt_pitch_mm": (19.9, 20.1),
        "travel_deg": (300, 360),
        "rated_Nm": (0.30, 10),
        "mass_g": (1, 80),
    },
    "Z": {
        "diameter_mm": (1, 36),
        "height_mm": (60.8, 61.2),
        "stroke_mm": (40, 40.2),
        "rated_N": (8, 100),
        "bolt_pitch_mm": (19.9, 20.1),
        "mass_g": (1, 100),
    },
    "G": {
        "length_mm": (1, 28),
        "width_mm": (1, 52),
        "height_mm": (15.8, 16.2),
        "opening_mm": (32, 32.2),
        "rated_N_each": (2, 50),
        "mass_g": (1, 70),
    },
    "PCB": {"x_mm": (29.8, 30.2), "y_mm": (29.8, 30.2), "thickness_mm": (1.5, 1.7)},
    "CAM": {
        "field_x_mm": (200, 2000),
        "field_y_mm": (200, 2000),
        "mm_per_pixel": (0.01, 0.5),
    },
    "DRV": {"nominal_V": (12, 12), "axis_limit_A": (0.01, 1)},
    "PS": {"nominal_V": (12, 12), "limit_A": (6, 6)},
}


def _measure(item, values, assessment):
    parts = assessment["parts"]
    windows = WINDOWS.get(item, {})
    if item == "CUBE":
        windows = {
            "x_mm": (19.8, 20.2),
            "y_mm": (19.8, 20.2),
            "z_mm": (19.8, 20.2),
            "mass_g": (assessment["payload_g"] - 0.1, assessment["payload_g"]),
        }
    if item in parts:
        windows = {
            key: (v - 0.2, v + 0.2)
            for key, v in zip(("x_mm", "y_mm", "z_mm"), parts[item]["dims_mm"])
        }
        if item in ("upper", "forearm"):
            length = parts[item]["dims_mm"][0] - 40
            windows["pitch_mm"] = (length - 0.15, length + 0.15)
            windows["effective_E_MPa"] = (10000, 500000)
            windows["density_g_cm3"] = (0.1, 1.25)
    require(
        isinstance(values, dict) and set(values) == set(windows),
        f"{item} measurement keys must be {sorted(windows)}",
    )
    for key, (low, high) in windows.items():
        number(values[key], low, high)
    return bool(windows)


def reconcile(source: Path, ledger: Path | None = None) -> dict:
    """Validate immutable local receipt files. No procurement, controller or network I/O."""
    bom = source / "bill-of-materials.csv"
    require(
        not source.is_symlink()
        and not bom.is_symlink()
        and bom.is_file()
        and bom.stat().st_size <= 65536,
        "invalid BOM path",
    )
    raw = bom.read_bytes()
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8")), strict=True))
    required = {row["item"]: int(row["quantity"]) for row in rows}
    require(
        rows
        and len(required) == len(rows)
        and all(ALIAS.fullmatch(k) and 1 <= v <= 1000 for k, v in required.items()),
        "invalid BOM",
    )
    assessment = source / "assessment.json"
    dimensions = read(assessment)
    revision = {
        "bom_sha256": sha(raw),
        "assessment_sha256": sha(assessment.read_bytes()),
    }
    if ledger is None:
        return {**revision, "receipts": []}
    report = read(ledger)
    require(
        isinstance(report, dict)
        and set(report) == set(revision) | {"receipts"}
        and all(report[key] == val for key, val in revision.items()),
        "revision mismatch",
    )
    receipts = report["receipts"]
    require(isinstance(receipts, list) and len(receipts) <= 500, "invalid receipt list")
    seen, hashes, lots = set(), set(), set()
    received = dict.fromkeys(required, 0)
    unchecked = set()
    for entry in receipts:
        require(
            isinstance(entry, dict) and set(entry) == FIELDS, "invalid receipt fields"
        )
        item, rid, lot, qty = (entry[k] for k in ("item", "id", "lot", "quantity"))
        require(
            all(
                isinstance(alias, str) and ALIAS.fullmatch(alias)
                for alias in (rid, item, lot)
            )
            and item in required
            and rid not in seen
            and (item, lot) not in lots,
            "unknown or duplicate receipt",
        )
        require(
            type(qty) is int and 1 <= qty <= required[item] - received[item],
            "invalid quantity",
        )
        path = ledger.parent / (rid + ".evidence")
        require(
            path.is_file()
            and not path.is_symlink()
            and 0 < path.stat().st_size <= 4194304,
            "missing receipt evidence",
        )
        digest = sha(path.read_bytes())
        require(
            digest == entry["evidence_sha256"] and digest not in hashes,
            "duplicate or changed evidence",
        )
        if not _measure(item, entry["measurements"], dimensions):
            unchecked.add(item)
        seen.add(rid)
        hashes.add(digest)
        lots.add((item, lot))
        received[item] += qty
    missing = {
        key: n - received[key] for key, n in required.items() if n != received[key]
    }
    return {
        **revision,
        "received": received,
        "missing": missing,
        "unmeasured_items": sorted(unchecked),
        "status": "INCOMPLETE" if missing else "COUNT_MATCHED",
        "physical_approval": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mechanical", type=Path)
    parser.add_argument("ledger", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        result = reconcile(args.mechanical, args.ledger)
        print(json.dumps(result, indent=2, sort_keys=True))
        if result.get("missing"):
            sys.exit(2)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        sys.exit(f"Inventory stopped: {exc}")
