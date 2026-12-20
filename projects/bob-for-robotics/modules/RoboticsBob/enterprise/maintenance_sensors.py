"""Two synthetic bearing inspection formats and a context-conditioned anomaly detector."""

from __future__ import annotations

import random
import statistics
from dataclasses import asdict, dataclass

from rb.common import canonical, number, require, sha

MODEL = "bearing-residual-v1"
FEEDS = ("patrol_A", "survey_B")
TAG_MAP = {
    ("patrol_A", "CV-01-N"): ("C101",),
    ("survey_B", "north-conveyor"): ("C101",),
    ("patrol_A", "CV-02-S"): ("C102",),
    ("survey_B", "south-conveyor"): ("C102",),
    ("survey_B", "conveyor"): ("C101", "C102"),
}
SITE = "PLANT1"
FRESH_S = 90
THRESHOLD = 4.0
RECOVERY_SCORE = 3.0
MIN_FALL = 0.6


@dataclass(frozen=True)
class Reading:
    robot: str
    asset: str
    tick: int
    load: float
    ambient_c: float
    vibration_mm_s: float
    temp_c: float
    digest: str


def normalize(raw: dict, expected: str, now: int) -> Reading:
    require(type(raw) is dict and raw.get("source") in FEEDS, "unknown source")
    robot = raw["source"]
    keys = {"source", "site", "alias", "tag", "tick", "load", "ambient_c"}
    if robot == FEEDS[0]:
        require(
            set(raw) == keys | {"velocity_mm_s", "temperature_c"},
            "feed A schema mismatch",
        )
        v = number(raw["velocity_mm_s"], 0, 100)
        t = number(raw["temperature_c"], -20, 150)
    else:
        require(
            set(raw) == keys | {"velocity_m_s", "temperature_k"},
            "feed B schema mismatch",
        )
        v = number(raw["velocity_m_s"], 0, 0.1) * 1000
        t = number(raw["temperature_k"], 253.15, 423.15) - 273.15
    require(
        type(raw["alias"]) is str
        and raw["site"] == SITE
        and raw["tag"] == expected
        and TAG_MAP.get((robot, raw["alias"])) == (expected,),
        "wrong or ambiguous asset",
    )
    require(
        type(raw["tick"]) is int
        and type(now) is int
        and 0 <= raw["tick"] <= now
        and now - raw["tick"] <= FRESH_S,
        "stale or future capture",
    )
    return Reading(
        robot,
        expected,
        raw["tick"],
        number(raw["load"], 0.1, 1),
        number(raw["ambient_c"], 0, 45),
        v,
        t,
        sha(canonical(raw)),
    )


def simulate(
    rng, asset, robot, tick, level=0.0, load=0.65, ambient=21.0, *, scripted=False
):
    """Sensors respond to a common simulated operating state. Noise is independent."""
    alias = next(k[1] for k, v in TAG_MAP.items() if k[0] == robot and v == (asset,))

    def noise(sd):
        sample = rng.gauss(0, sd)
        # Keep scripted workflow cases deterministic under different seeds.
        # Model fitting and held-out detector comparisons use unbounded noise.
        return min(max(-2 * sd, sample), 2 * sd) if scripted else sample

    v = 0.35 + 1.8 * load + noise(0.045) + level * 0.49
    t = ambient + 5.0 + 11.0 * load + noise(0.43) + level * 3.7
    raw = {
        "source": robot,
        "site": SITE,
        "alias": alias,
        "tag": asset,
        "tick": tick,
        "load": round(load, 6),
        "ambient_c": round(ambient, 6),
    }
    if robot == FEEDS[0]:
        raw.update(velocity_mm_s=round(v, 6), temperature_c=round(t, 6))
    else:
        raw.update(velocity_m_s=round(v / 1000, 9), temperature_k=round(t + 273.15, 6))
    return raw


@dataclass(frozen=True)
class Profile:
    slope: float
    intercept: float
    sigma: float

    def z(self, load, value):
        return (value - self.intercept - self.slope * load) / self.sigma


def regress(x, y):
    slope, intercept = statistics.linear_regression(x, y)
    sd = statistics.stdev(value - intercept - slope * load for load, value in zip(x, y))
    require(sd > 1e-8, "degenerate calibration")
    return Profile(slope, intercept, sd)


class Detector:
    def __init__(self, seed=517):
        rng = random.Random(seed)
        data = [
            normalize(
                simulate(
                    rng,
                    "C101",
                    FEEDS[i % 2],
                    i,
                    load=rng.uniform(0.25, 0.75),
                    ambient=rng.uniform(15, 25),
                ),
                "C101",
                i,
            )
            for i in range(240)
        ]
        load = [r.load for r in data]
        self.v = regress(load, [r.vibration_mm_s for r in data])
        self.t = regress(load, [r.temp_c - r.ambient_c for r in data])
        self.provenance = {
            "model": MODEL,
            "training_seed": seed,
            "training_n": len(data),
            "training_sha256": sha(canonical([asdict(r) for r in data])),
            "velocity": asdict(self.v),
            "temperature_rise": asdict(self.t),
            "threshold": THRESHOLD,
            "return_limit": RECOVERY_SCORE,
            "required_improvement": MIN_FALL,
        }

    def score(self, row: Reading):
        v = self.v.z(row.load, row.vibration_mm_s)
        t = self.t.z(row.load, row.temp_c - row.ambient_c)
        return {
            "vibration_z": round(v, 5),
            "temperature_z": round(t, 5),
            "score": round(max(abs(v), abs(t)), 5),
            "model": MODEL,
        }


def compare_detectors(model: Detector):
    # Calibrate both methods on one normal-only set, then lock the cutoffs.
    def sample(seed, count, abnormal=False):
        rng = random.Random(seed)
        for i in range(count):
            robot = FEEDS[i % 2]
            load = rng.uniform(0.76, 0.99)
            row = simulate(
                rng,
                "C102",
                robot,
                i,
                level=rng.uniform(0.34, 0.85) if abnormal else 0.0,
                load=load,
                ambient=rng.uniform(27, 35),
            )
            yield normalize(row, "C102", i)

    calm = list(sample(363, 1000))
    test_good = list(sample(423, 1000))
    test_bad = list(sample(987, 1000, True))
    metrics = {}
    for k, scorer in [
        ("rms_threshold", lambda r: r.vibration_mm_s),
        ("conditioned", lambda r: model.score(r)["score"]),
    ]:
        cutoff = sorted(map(scorer, calm))[989]
        fp = sum(scorer(r) > cutoff for r in test_good)
        tp = sum(scorer(r) > cutoff for r in test_bad)
        at_budget = sorted(map(scorer, test_good))[989]
        metrics[k] = {
            "cutoff": cutoff,
            "evaluation_roc_recall_at_1pct_fpr": sum(
                scorer(r) > at_budget for r in test_bad
            )
            / len(test_bad),
            "evaluation_roc_false_alarms": sum(
                scorer(r) > at_budget for r in test_good
            ),
            "frozen_budget_met": fp <= 10,
            "calibration_false_alarms": sum(scorer(r) > cutoff for r in calm),
            "evaluation_false_alarms": fp,
            "evaluation_recall": tp / len(test_bad),
            "evaluation_false_alarm_rate": fp / len(test_good),
        }
    return {
        "scope": "synthetic high-load conveyor sensors, no field observations or machine recordings",
        "calibration_budget_pct": 1,
        "calibration_healthy": len(calm),
        "evaluation_healthy": len(test_good),
        "evaluation_abnormal": len(test_bad),
        "load_training": [0.25, 0.75],
        "load_evaluation": [0.76, 0.99],
        "methods": metrics,
    }
