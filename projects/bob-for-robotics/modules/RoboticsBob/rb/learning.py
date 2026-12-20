"""Behavior cloning of two rotary joint setpoints. Data-only model, no pickle."""

from __future__ import annotations
import math, random
from pathlib import Path
from . import sim
from .common import require, put, read, canonical, sha, number
from .requirements import validate

ZONES = {"pick": (0.14, 0.04, 0.010, 0.015), "place": (0.10, 0.13, 0.010, 0.010)}
MODEL = "picoscara.bc.cubic.v1"


def features(kind: str, xy):
    x, y, dx, dy = ZONES[kind]
    require(len(xy) == 2, "two coordinates required")
    u = (number(xy[0], x - dx, x + dx) - x) / dx
    v = (number(xy[1], y - dy, y + dy) - y) / dy
    return [1.0, u, v, u * u, u * v, v * v, u**3, u * u * v, u * v * v, v**3]


def demonstration(spec, kind, xy, action, source):
    require(
        kind in ZONES and source in ("analytic-expert", "operator"),
        "unknown demonstration",
    )
    features(kind, xy)
    require(
        len(action) == 2 and math.dist(sim.fk(spec, *action), xy) < 0.0005,
        "inconsistent teaching label",
    )
    return {
        "stage": kind,
        "observation_m": list(xy),
        "action_rad": list(action),
        "source": source,
    }


def collect(spec, count=160, seed=537):
    rng = random.Random(seed)
    demos = []
    for stage, (cx, cy, dx, dy) in ZONES.items():
        for _ in range(count):
            xy = cx + rng.uniform(-dx, dx), cy + rng.uniform(-dy, dy)
            demos.append(
                demonstration(spec, stage, xy, sim.ik(spec, *xy), "analytic-expert")
            )
    return demos


def clean(spec, rows):
    require(
        isinstance(rows, list) and 24 <= len(rows) <= 1024,
        "need 12 or more demonstrations per target region",
    )
    seen = set()
    for row in rows:
        require(
            isinstance(row, dict)
            and set(row) == {"stage", "observation_m", "action_rad", "source"},
            "unsupported dataset schema",
        )
        key = tuple(row["observation_m"])
        require(key not in seen, "duplicate demonstration")
        seen.add(key)
        demonstration(spec, row["stage"], key, row["action_rad"], row["source"])
    return rows


def fit(spec, rows):
    import torch

    torch.set_num_threads(1)
    clean(spec, rows)
    model = {
        "format": MODEL,
        "spec": validate(spec),
        "training_sha256": sha(canonical(rows)),
        "weights": {},
    }
    for kind in ZONES:
        group = [r for r in rows if r["stage"] == kind]
        require(len(group) >= 12, "underrepresented stage")
        x = torch.tensor(
            [features(kind, r["observation_m"]) for r in group], dtype=torch.float64
        )
        y = torch.tensor([r["action_rad"] for r in group], dtype=torch.float64)
        require(torch.linalg.cond(x).item() < 100, "insufficient spatial coverage")
        w = torch.linalg.lstsq(x, y, driver="gelsd").solution
        model["weights"][kind] = [[round(v, 12) for v in row] for row in w.tolist()]
    return model


def predict(model, spec, kind, xy):
    require(
        set(model) == {"format", "spec", "training_sha256", "weights"}
        and model["format"] == MODEL
        and model["spec"] == spec
        and kind in ZONES,
        "wrong model or robot revision",
    )
    w = model["weights"][kind]
    require(len(w) == 10 and all(len(r) == 2 for r in w), "bad weights")
    f = features(kind, xy)
    q = tuple(sum(v * number(row[j], -4, 4) for v, row in zip(f, w)) for j in range(2))
    xy_hat = sim.fk(spec, *q)
    require(math.dist(xy, xy_hat) <= 0.0005, "policy residual exceeds 0.5 mm")
    return q, xy_hat


def evaluate(spec, model, held):
    clean(spec, held)
    errors = []
    for r in held:
        xy = r["observation_m"]
        q, estimated = predict(model, spec, r["stage"], xy)
        errors.append(math.dist(xy, estimated) * 1000)
    return {
        "held_out": len(held),
        "mean_mm": sum(errors) / len(errors),
        "max_mm": max(errors),
        "limit_mm": 0.5,
        "pass": max(errors) <= 0.5,
    }


def train(spec, out: Path, extra=None):
    from torch import __version__ as torch_version

    rows = collect(spec)
    if extra is not None:
        require(
            isinstance(extra, list)
            and all(r.get("source") == "operator" for r in extra),
            "operator labels required",
        )
        rows += extra
    held = collect(spec, 64, seed=173)
    require(
        not {tuple(r["observation_m"]) for r in rows}.intersection(
            tuple(r["observation_m"]) for r in held
        ),
        "test leakage",
    )
    put(out / "demonstrations.json", rows)
    put(out / "held-out.json", held)
    model = put(out / "policy.json", fit(spec, rows))
    score = evaluate(spec, read(out / "policy.json"), held)
    score.update(
        training=len(rows),
        human_labels=len(extra or []),
        torch=str(torch_version),
        training_sha256=model["training_sha256"],
        policy_sha256=sha(canonical(model)),
        scope="Joint waypoint imitation only. Grip timing and trajectory remain analytic.",
    )
    return put(out / "evaluation.json", score)


def exercise(spec, model, out: Path, pick, place, cube):
    qs, xy = predict(model, spec, "pick", pick)
    qe, end = predict(model, spec, "place", place)
    result = sim.run(spec, out, pick=xy, place=end, cube=cube)
    error = math.dist(result["final_xyz_m"][:2], place)
    result.update(goal_error_mm=error * 1000, predicted_rad=[qs, qe], target_m=place)
    result["success"] = bool(result["success"] and error <= 0.003)
    put(out / "policy-result.json", result)
    require(
        result["success"],
        "learned rollout failed: " + str(result["reason"] or "goal deviation"),
    )
    return result
