"""Offline challenger. No recalibration of the workflow or prior test observations."""

import random

from rb.common import canonical, sha

from .maintenance_replay import _report
from .maintenance_sensors import FEEDS, Detector, normalize, simulate


def scores(model, seed, n, fault=False):
    rng = random.Random(seed)
    for tick in range(n):
        raw = simulate(
            rng,
            "C102",
            FEEDS[tick % 2],
            tick,
            load=rng.uniform(0.76, 0.99),
            ambient=rng.uniform(27, 35),
            level=rng.uniform(0.34, 0.85) if fault else 0,
        )
        sample = normalize(raw, "C102", tick)
        yield model.score(sample)["score"]


def evaluate():
    model = Detector()
    # The prespecified margin uses half the alarm budget on a new calibration batch.
    n = 5000
    train = list(scores(model, 27001, n))
    cutoff = sorted(train)[n - 26]
    healthy = list(scores(model, 80001, n))
    faults = list(scores(model, 80002, n, True))
    fp = sum(s > cutoff for s in healthy)
    tp = sum(s > cutoff for s in faults)
    evidence = _report((n - fp, fp, n - tp, tp), cutoff, ">")
    return {
        "candidate": "conservative-quantile-v1",
        "seeds": {"calibration": 27001, "healthy": 80001, "faults": 80002},
        "rows_per_set": n,
        "input_scores_sha256": sha(canonical([train, healthy, faults])),
        "model": model.provenance["model"],
        "original_workflow_cutoff": model.provenance["threshold"],
        "calibration_max_false_alarms": 25,
        "calibration_false_alarms": sum(x > cutoff for x in train),
        "held_out": evidence,
        "acceptance": {"max_alarm_upper95": 0.01, "min_recall_lower95": 0.95},
        "passes_simulation": evidence["false_alarm_rate_wilson95"][1] <= 0.01
        and evidence["recall_wilson95"][0] >= 0.95,
        "promoted": False,
        "scope": "New synthetic noise under the same high-load generator. No field validation.",
    }
