"""Score de-identified holdout telemetry locally with a frozen synthetic model."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
from dataclasses import asdict
from pathlib import Path

from rb.common import canonical, number, require, sha

from .maintenance_sensors import Profile

COLUMNS = (
    "asset_id",
    "tick_s",
    "load",
    "ambient_c",
    "vibration_mm_s",
    "temp_c",
    "label",
)
MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS = 50000

# Frozen from training seed 517 and the independent calibration sample, seed 363.
# Never construct Detector or select thresholds from the private sample.
VELOCITY = Profile(1.8091451677454258, 0.34714493318530026, 0.04809434677500618)
RISE = Profile(11.042553868775041, 4.9680855983670575, 0.4536640146312601)
RULES = (
    ("rms_threshold", 2.1737089999999997, ">"),
    ("conditioned", 2.56871, ">"),
    ("workflow", 4.0, ">="),
)


def _scalar(text, lo, hi):
    require(
        re.fullmatch(r"-?[0-9]{1,4}(?:\.[0-9]{1,12})?", text),
        "expected decimal telemetry",
    )
    return number(float(text), lo, hi)


def _wilson(k, n):
    """Descriptive 95% interval under an independent Bernoulli sampling assumption."""
    z = 1.959963984540054
    p = k / n
    center = p + z * z / (2 * n)
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    scale = 1 + z * z / n
    return [
        round(max(0.0, (center - half) / scale), 6),
        round(min(1.0, (center + half) / scale), 6),
    ]


def _report(matrix, cutoff, operator):
    tn, fp, fn, tp = matrix
    return {
        "cutoff": cutoff,
        "operator": operator,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "recall": tp / (tp + fn),
        "false_alarm_rate": fp / (fp + tn),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall_wilson95": _wilson(tp, tp + fn),
        "false_alarm_rate_wilson95": _wilson(fp, fp + tn),
        "observed_fpr_at_most_1pct": 100 * fp <= fp + tn,
    }


def _evaluate(raw: bytes) -> dict:
    rows = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(tuple(next(rows, ())) == COLUMNS, "invalid holdout header")
    last_tick = {}
    matrices = {method: [0, 0, 0, 0] for method, _, _ in RULES}
    faults = unseen = count = 0
    for count, row in enumerate(rows, 1):
        require(
            count <= MAX_ROWS and len(row) == len(COLUMNS), "invalid row count or width"
        )
        key, tick, load, ambient, vibration, temp, label = row
        require(
            re.fullmatch(r"A[0-9]{4,8}", key)
            and re.fullmatch(r"[0-9]{1,10}", tick)
            and int(tick) > last_tick.get(key, -1),
            "expected pseudonym and increasing time per asset",
        )
        last_tick[key] = int(tick)
        require(label in ("healthy", "fault"), "unsupported reference label")
        x = _scalar(load, 0.1, 1)
        a = _scalar(ambient, 0, 45)
        v = _scalar(vibration, 0, 100)
        t = _scalar(temp, -20, 150)
        score = round(max(abs(VELOCITY.z(x, v)), abs(RISE.z(x, t - a))), 5)
        unseen += int(not (0.25 <= x <= 0.75 and 15 <= a <= 25))
        fault = label == "fault"
        faults += int(fault)
        for method, limit, operator in RULES:
            value = v if method == "rms_threshold" else score
            alert = value > limit if operator == ">" else value >= limit
            matrices[method][2 * int(fault) + int(alert)] += 1
    require(0 < faults < count, "healthy and fault labels required")
    model = {
        "model": "bearing-residual-v1",
        "velocity": asdict(VELOCITY),
        "temperature_rise": asdict(RISE),
        "rules": RULES,
        "score_digits": 5,
    }
    return {
        "scope": "Local retrospective holdout. Frozen synthetic coefficients. No training or commands.",
        "dataset_sha256": sha(raw),
        "model_sha256": sha(canonical(model)),
        "model": model["model"],
        "rows": count,
        "assets": len(last_tick),
        "fault": faults,
        "healthy": count - faults,
        "outside_training_load_or_ambient": unseen,
        "fewer_than_100_healthy": count - faults < 100,
        "interval_assumption": "Independent samples. Correlated windows can understate uncertainty.",
        "methods": {
            k: _report(matrices[k], limit, operator) for k, limit, operator in RULES
        },
    }


def evaluate(path: Path) -> dict:
    """Return aggregate counts, file and model digests. Do not echo row values or paths."""
    path = Path(path)
    require(
        not path.is_symlink()
        and path.is_file()
        and 0 < path.stat().st_size <= MAX_BYTES,
        "expected a small regular CSV",
    )
    with path.open("rb") as data:
        raw = data.read(MAX_BYTES + 1)
    require(0 < len(raw) <= MAX_BYTES, "holdout file size changed")
    try:
        return _evaluate(raw)
    except (csv.Error, UnicodeError):
        raise ValueError("malformed UTF-8 CSV") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(args.csv)
    except (OSError, ValueError):
        parser.exit(
            2,
            "Holdout rejected. Check file access, size, labels, schema and ordering.\n",
        )
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
