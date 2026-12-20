"""Demonstrate correction, retention, and contact-verified assembly in two virtual cells."""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

import cv2 as cv

from rb import learning, sim, teach, vision
from rb.common import canonical, put, read, require, sha
from rb.requirements import DEFAULT, interpret

from . import assembly_socket as socket
from . import assembly_vision as eye
from .assembly_replay import comparison
from .assembly_teach import page

SPEC = interpret(DEFAULT)["spec"]
SHIELD = (0.140, 0.030)
BINS = {"reflective": (0.093, 0.130), "matte": (0.107, 0.130)}
CONNECTOR = (0.138, 0.046)
NOMINAL = (0.100, 0.130)
SOCKET = (0.102, 0.128)
H = vision.calibration()[0]
LOT = "kit-001"
STAGES = ("sort-shield", "seat-connector")
ASSUMPTIONS = {
    "active_w": 32,
    "idle_w": 6,
    "correction_s": 60,
    "electricity_usd_kwh": 0.18,
    "machine_usd_h": 9,
    "review_usd_h": 32,
    "verified_step_usd": 1.5,
}


def digest(value):
    return sha(canonical(value))


def bundle(demos, corrections):
    transform = (
        eye.align(SPEC, corrections)["transform"] if corrections else eye.IDENTITY
    )
    return {
        "policy": learning.fit(SPEC, demos),
        "maps": {"original": eye.IDENTITY, "moved": transform},
        "registration_sha256": digest(corrections),
    }


def command(model, cell, stage, observation):
    require(
        observation["route"] in BINS and cell in model["maps"],
        "unresolved observation or unknown cell",
    )
    xy = eye.apply(model["maps"][cell], observation["xy_m"])
    return learning.predict(model["policy"], SPEC, stage, xy)[1]


def observe(truth, cell="moved", save=None, **condition):
    # Scene generation is isolated from the inference path.
    image_location = eye.project(truth) if cell == "moved" else truth
    return eye.detect(
        eye.capture(image_location, sum(sim.ik(SPEC, *truth)), **condition), H, save
    )


def evaluate_case(model, cell, stage, observation, expected, truth):
    if observation["route"] == "HOLD":
        return {"pass_case": False, "refused": True, "reason": observation["reason"]}
    try:
        action = command(model, cell, stage, observation)
    except ValueError as exc:
        return {"pass_case": False, "refused": True, "reason": str(exc)}
    error = math.dist(action, truth) * 1000
    return {
        "pass_case": error <= 0.5 and expected == observation["route"],
        "refused": False,
        "error_mm": error,
        "predicted_m": list(action),
    }


def tally(cases):
    passed = sum(c["pass_case"] for c in cases)
    errors = [c["error_mm"] for c in cases if not c["refused"]]
    return {
        "passed": passed,
        "total": len(cases),
        "rate": passed / len(cases),
        "refused": len(cases) - len(errors),
        "max_error_mm": max(errors, default=None),
    }


def benchmark(before, after, seed, demos, corrections):
    """Fixed, paired test cases. Refused and misclassified positive examples score zero."""
    held = learning.collect(SPEC, 64, 173)

    # Compare physical training targets at micrometre resolution across both sources.
    def key(xy):
        return tuple(round(v * 1e6) for v in xy)

    training = {key(r["observation_m"]) for r in demos}
    training.update(key(sim.fk(SPEC, *r["corrected_rad"])) for r in corrections)
    reserved = {key(r["observation_m"]) for r in held}
    reserved.update(key(t) for t in (SHIELD, CONNECTOR, SOCKET, *BINS.values()))
    reserved.update(key(xy) for xy, _ in EXTRA)
    require(not training & reserved, "training includes reserved physical target")
    scores = {}
    trials = []
    rng = random.Random(seed)
    for i in range(64):
        stage = ("pick", "place")[i % 2]
        cx, cy, dx, dy = learning.ZONES[stage]
        truth = (
            cx + rng.uniform(-dx * 0.7, dx * 0.7),
            cy + rng.uniform(-dy * 0.7, dy * 0.7),
        )
        require(key(truth) not in training, "camera test leakage")
        condition = {
            "light": rng.uniform(0.70, 1.1),
            "glare": rng.uniform(0.33, 0.60),
            "reflective": bool(i & 2),
            "clutter": bool(i & 4),
        }
        expected = "reflective" if condition["reflective"] else "matte"
        for cell in ("original", "moved"):
            obs = observe(truth, cell, **condition)
            row = {
                "case": i,
                "cell": cell,
                "truth_m": list(truth),
                "stage": stage,
                "condition": condition,
                "observation": obs,
            }
            for label, model in (("before", before), ("after", after)):
                row[label] = evaluate_case(model, cell, stage, obs, expected, truth)
            trials.append(row)
    for label, model in (("before", before), ("after", after)):
        scores["legacy_" + label] = learning.evaluate(SPEC, model["policy"], held)
        for cell, test in (("original", "retention"), ("moved", "transfer")):
            scores[test + "_" + label] = tally(
                [r[label] for r in trials if r["cell"] == cell]
            )
    return scores, {
        "seed": seed,
        "limit_mm": 0.5,
        "legacy_targets": held,
        "trials": trials,
    }


def gate(scores):
    old = scores["legacy_before"]
    new = scores["legacy_after"]
    retention = scores["retention_after"]
    transfer = scores["transfer_after"]
    return {
        "retained_legacy": new["held_out"] == 128
        and new["pass"]
        and new["max_mm"] <= old["max_mm"] + 0.05,
        "retained_cell": retention["total"] == 64
        and retention["rate"] >= max(0.98, scores["retention_before"]["rate"]),
        "improved_transfer": transfer["total"] == 64
        and transfer["rate"] >= 0.98
        and transfer["rate"] > scores["transfer_before"]["rate"],
    }


def select(directory, version, checks):
    """Swap the virtual-cell pointer only after all checks and model integrity pass."""
    require(
        checks and all(value is True for value in checks.values()), "model gate denied"
    )
    require(
        isinstance(version, str)
        and len(version) == 64
        and set(version) <= set("0123456789abcdef"),
        "bad version",
    )
    model = read(directory / (version + ".json"))
    require(digest(model) == version, "model digest mismatch")
    temp = directory / "active.tmp"
    with temp.open("x") as handle:
        handle.write(
            json.dumps({"version": version, "scope": "simulation-only"}) + "\n"
        )
    temp.replace(directory / "active.json")
    return read(directory / "active.json")["version"] == version


def inspect_parts(out):
    """No-motion inspections. Produce evidence of negative cases independently."""
    results = {}
    for issue in ("missing", "occluded"):
        results[issue] = observe(
            SHIELD, save=out / issue, reflective=True, clutter=True, **{issue: True}
        )
    for name, dimensions in (("lookalike", (9.0, 7.0)), ("key", socket.PIN_MM)):
        silhouette = eye.underside(dimensions)
        require(
            cv.imwrite(str(out / (name + ".png")), silhouette), "gauge image failed"
        )
        results[name] = eye.gauge(silhouette)
    return put(out / "inspection.json", results)


def receipt(sequence, stage, report, verified):
    require(
        len(sequence) < len(STAGES)
        and STAGES[len(sequence)] == stage
        and report["success"]
        and verified,
        "unverified or out-of-order assembly step",
    )
    sequence.append(
        {
            "lot": LOT,
            "step": stage,
            "report_sha256": digest(report),
            "previous_sha256": digest(sequence[-1]) if sequence else None,
        }
    )


def verify_sequence(out):
    """Verify the ordered kit against the persisted simulator reports and measured outcomes."""
    observed = read(out / "sequence.json")
    shield = read(out / "recovered-grasp" / "result.json")
    seated = read(out / "connector" / "result.json")
    independent = []
    receipt(
        independent,
        STAGES[0],
        shield,
        shield["unexpected_contacts"] == 0
        and shield["bilateral_transport_steps"] > 0
        and math.dist(shield["final_xyz_m"][:2], BINS["reflective"]) <= 0.003,
    )
    receipt(
        independent,
        STAGES[1],
        seated,
        seated["release_settled"]
        and not seated["unexpected_pairs"]
        and seated["transport_ticks"] > 0
        and seated["depth_mm"] >= 5.1
        and seated["lateral_margin_mm"] >= 0.1
        and seated["axis_error_mm"] <= 0.5,
    )
    require(independent == observed, "report or receipt discrepancy")
    return len(independent)


def attempt(model, truth, reflective, out):
    observed = observe(
        truth,
        save=out / "before",
        reflective=reflective,
        light=0.76,
        glare=0.48,
        clutter=True,
    )
    pick = command(model, "moved", "pick", observed)
    target = BINS[observed["route"]]
    # Fixed bin waypoint, stale camera pose. This deliberately exercises the stale policy only in simulation.
    place = learning.predict(model["policy"], SPEC, "place", target)[1]
    miss = sim.run(SPEC, out / "failed-grasp", pick=pick, place=place, cube=truth)
    return miss


def retryable(miss, truth):
    return (
        miss["reason"] == "no bilateral grip"
        and not miss["success"]
        and miss["unexpected_contacts"] == 0
        and miss["peak_lift_m"] < 0.0005
        and math.dist(miss["final_xyz_m"][:2], truth) <= 0.0001
    )


def recover(model, miss, truth, reflective, out):
    require(retryable(miss, truth), "unsafe or ineligible reset")
    # Reset the simulated arm only after verifying that the failed grip left the part in place.
    part = miss["final_xyz_m"][:2]
    observed = observe(
        part,
        save=out / "rescan",
        reflective=reflective,
        light=1.03,
        glare=0.57,
        clutter=True,
    )
    pick = command(model, "moved", "pick", observed)
    route = observed["route"]
    target = BINS[route]
    marker = observe(target, reflective=False)
    place = command(model, "moved", "place", marker)
    transfer = sim.run(SPEC, out / "recovered-grasp", pick=pick, place=place, cube=part)
    error = 1000 * math.dist(
        transfer["final_xyz_m"][:2], BINS["reflective" if reflective else "matte"]
    )
    verified = (
        transfer["success"]
        and error <= 3.0
        and route == ("reflective" if reflective else "matte")
    )
    evidence = {
        "verified": verified,
        "route": route,
        "observed": observed,
        "marker": marker,
        "bin_error_mm": error,
        "retry_duration_s": transfer["duration_s"],
        "miss_duration_s": miss["duration_s"],
    }
    return transfer, put(out / "sort.json", evidence)


def connect(out, sequence, inspection, candidate):
    require(
        [s["step"] for s in sequence] == [STAGES[0]]
        and inspection["key"]["route"] == "insert",
        "kit or connector not ready",
    )
    carrier = observe(
        CONNECTOR, save=out / "carrier", reflective=False, light=0.72, clutter=True
    )
    marker = observe(SOCKET, save=out / "fixture-marker", reflective=False, light=1.08)
    pick = command(candidate, "moved", "pick", carrier)
    target = command(candidate, "moved", "place", marker)
    # Identical carrier grasp and true socket, with either the stale fixture coordinate or the learned one.
    fixed = socket.insert(
        out / "fixed-connector", SPEC, pick, NOMINAL, CONNECTOR, SOCKET
    )
    updated = socket.insert(out / "connector", SPEC, pick, target, CONNECTOR, SOCKET)
    return fixed, updated


def metrics(miss, sorted_part, inserted, verified):
    costs = ASSUMPTIONS
    busy = sum(r["duration_s"] for r in (miss, sorted_part, inserted))
    idle = costs["correction_s"]
    elapsed = busy + idle
    energy = (busy * costs["active_w"] + idle * costs["idle_w"]) / 3.6e6
    cost = (
        energy * costs["electricity_usd_kwh"]
        + (elapsed * costs["machine_usd_h"] + idle * costs["review_usd_h"]) / 3600
    )
    completed = sum(r["success"] for r in (miss, sorted_part, inserted))
    return {
        "attempted": 3,
        "completed": completed,
        "verified": verified,
        "interventions": 1,
        "failures": 3 - completed,
        "recovered": int(not miss["success"] and sorted_part["success"]),
        "defects": sum(bool(r["unexpected_contacts"]) for r in (miss, sorted_part))
        + int(bool(inserted["unexpected_pairs"])),
        "downtime_s": idle,
        "busy_s": busy,
        "available_s": elapsed,
        "elapsed_s": elapsed,
        "energy_kwh": energy,
        "cost_usd": cost,
        "value_usd": verified * costs["verified_step_usd"],
    }


EXTRA = [((0.143, 0.0285), False), ((0.135, 0.031), True)]


def run(
    out: Path,
    seed: int = 42,
    *,
    operator_csv: Path | None = None,
    corrections_path: Path | None = None,
) -> dict:
    """Local only. Supply an empty directory. Optional labels enter the candidate only."""
    out = Path(out)
    require(
        out.is_dir() and not out.is_symlink() and not any(out.iterdir()),
        "use an empty output directory",
    )
    (out / "teach.html").write_text(page(SPEC, H), encoding="utf-8")
    history = []

    def emit(actor, kind, subject, **data):
        history.append({"actor": actor, "kind": kind, "subject": subject, "data": data})
        put(out / "events.json", history)

    demos = learning.collect(SPEC)
    manual = teach.ingest(SPEC, operator_csv) if operator_csv else []
    corrections = (
        read(corrections_path) if corrections_path else eye.corrections(SPEC, H)
    )
    if corrections_path:
        require(
            isinstance(corrections, list)
            and all(
                isinstance(r, dict) and r.get("source") == "operator"
                for r in corrections
            ),
            "label local corrections as operator",
        )
    versions = out / "versions"
    versions.mkdir()
    prior = bundle(demos, [])
    original = digest(prior)
    put(versions / (original + ".json"), prior)
    legacy = learning.evaluate(SPEC, prior["policy"], learning.collect(SPEC, 64, 173))
    select(versions, original, {"legacy": legacy["pass"]})
    emit(
        "learner",
        "baseline",
        "original-cell",
        version=original,
        analytic_labels=len(demos),
    )
    inspection = inspect_parts(out)
    negatives = ("missing", "occluded", "lookalike")
    for issue in negatives:
        emit("vision", "inspection", issue, **inspection[issue])
    require(
        all(inspection[i]["route"] == "HOLD" for i in negatives),
        "negative inspection failed",
    )
    miss = attempt(prior, SHIELD, True, out)
    emit(
        "gripper",
        "stop",
        LOT,
        reason=miss["reason"],
        evidence="failed-grasp/result.json",
    )
    require(retryable(miss, SHIELD), "stale grasp did not trigger expected recovery")
    corrected = demos + manual
    put(out / "demonstrations.json", corrected)
    put(out / "corrections.json", corrections)
    candidate = bundle(corrected, corrections)
    revision = digest(candidate)
    put(versions / (revision + ".json"), candidate)
    candidate = read(versions / (revision + ".json"))
    training = {
        "analytic_waypoints": len(demos),
        "operator_waypoints": len(manual),
        "synthetic_corrections": len(corrections) if not corrections_path else 0,
        "operator_corrections": len(corrections) if corrections_path else 0,
        "max_registration_error_mm": eye.align(SPEC, corrections)[
            "max_calibration_error_mm"
        ],
    }
    emit("learner", "candidate", "moved-cell", version=revision, **training)
    scores, detail = benchmark(prior, candidate, seed, corrected, corrections)
    put(out / "benchmark.json", {"scores": scores, **detail})
    checks = gate(scores)
    emit("evaluator", "waypoint-tests", "moved-cell", **checks)
    require(all(checks.values()), "retention or transfer gate denied, prior kept")
    sequence = []
    shield, first = recover(candidate, miss, SHIELD, True, out)
    receipt(sequence, STAGES[0], shield, first["verified"])
    emit("gripper", "recovery", LOT, **first)
    control, seated = connect(out, sequence, inspection, candidate)
    emit(
        "evaluator",
        "fixed-fixture",
        "connector",
        success=control["success"],
        rim_contact=control["rim_contact"],
    )
    receipt(
        sequence,
        STAGES[1],
        seated,
        seated["release_settled"] and not seated["rim_contact"],
    )
    emit(
        "gripper",
        "insertion",
        LOT,
        depth_mm=seated["depth_mm"],
        axis_error_mm=seated["axis_error_mm"],
    )
    put(out / "sequence.json", sequence)
    comparison(out)
    verified_steps = verify_sequence(out)
    recovery = [first]
    for i, (truth, reflective) in enumerate(EXTRA, 2):
        test = out / f"retry-{i}"
        stopped = attempt(prior, truth, reflective, test)
        _, result = recover(candidate, stopped, truth, reflective, test)
        recovery.append(result)
    passed = sum(r["verified"] for r in recovery)
    recovered = {
        "passed": passed,
        "total": len(recovery),
        "rate": passed / len(recovery),
        "trials": recovery,
    }
    checks.update(
        all_retries=passed == len(recovery),
        fixture_control_stopped=control["rim_contact"] and not control["success"],
        ordered_kit=verified_steps == len(STAGES),
        key_seated=seated["success"],
    )
    emit("evaluator", "physics-tests", "moved-cell", **checks)
    select(versions, revision, checks)
    emit("model-store", "simulation-selected", "moved-cell", version=revision)
    # Roll back to the previous model and re-run legacy acceptance from disk before restoring.
    select(versions, original, {"legacy": legacy["pass"]})
    restored = read(versions / "active.json")["version"]
    verified = (
        restored == original
        and learning.evaluate(
            SPEC,
            read(versions / (restored + ".json"))["policy"],
            detail["legacy_targets"],
        )
        == legacy
    )
    emit(
        "model-store",
        "rollback-drill",
        "original-cell",
        verified=verified,
        version=restored,
    )
    select(versions, revision, {**checks, "restored": verified})
    emit("model-store", "simulation-restored", "moved-cell", version=revision)
    release = {
        "baseline_sha256": original,
        "candidate_sha256": revision,
        "rollback_verified": verified,
        "physical_authorized": False,
        "checks": checks,
    }
    challenge = {
        "missing_held": inspection["missing"]["route"] == "HOLD",
        "occluded_held": inspection["occluded"]["route"] == "HOLD",
        "lookalike_held": inspection["lookalike"]["route"] == "HOLD",
        "negative_cases": len(negatives),
        "correct_refusals": sum(inspection[i]["route"] == "HOLD" for i in negatives),
        "sequence_verified": checks["ordered_kit"],
        "grasp_recovered": first["verified"],
        "connector_seated": seated["success"],
        "connector_depth_mm": seated["depth_mm"],
        "fixed_alignment": control,
        "learned_alignment": seated,
    }
    counters = metrics(miss, shield, seated, verified_steps)
    quality = {
        "first_pass_yield": (int(miss["success"]) + int(seated["success"])) / 2,
        "autonomous_completions": int(seated["success"]),
        "autonomous_per_attempt": int(seated["success"]) / counters["attempted"],
        "kit_completed": checks["ordered_kit"],
        "autonomous_kit": False,
        "damage_proxy": "Unexpected contact per attempted operation. Fixed alignment control excluded.",
    }
    return put(
        out / "summary.json",
        {
            "scope": "PicoSCARA synthetic RGB-D and MuJoCo only",
            "seed": seed,
            "training": training,
            "benchmark": scores,
            "recovery": recovered,
            "challenge": challenge,
            "release": release,
            "quality": quality,
            "metrics": counters,
            "assumptions": ASSUMPTIONS,
        },
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, help="empty local output directory")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--operator-csv", type=Path)
    ap.add_argument("--corrections-path", type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    print(json.dumps(run(**vars(args)), indent=2, allow_nan=False))
