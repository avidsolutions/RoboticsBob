"""Reconcile actual simulation channels with the legacy position reviewer."""

from __future__ import annotations
import csv, math
from pathlib import Path
from .common import put, read, require
from .sim import AXES, HEADER, JOINTS
import engine

REMEDIES = {
    "no bilateral grip": "Inspect aperture, alignment and both finger contacts before repeating.",
    "lost grip": "Compare contact loss with motion phase, payload and friction assumptions.",
    "unexpected contact": "Review the reported body pair, clearance and obstacle pose before replanning.",
    "operator stop": "Preserve the stop record. No automatic restart.",
    "encoder timeout": "Recover timestamped feedback and verify the clock before a new trial.",
    "joint limit": "Review joint names, units, pose and mechanical revision. Reject the candidate.",
    "placement tolerance": "Check position residuals, contact slip and actuator settling.",
}


def diagnose(result):
    reason = result.get("reason")
    return {
        "scope": "simulation",
        "status": "HOLD" if not result["success"] else "REVIEW",
        "observed": reason
        or ("task passed" if result["success"] else "unclassified failure"),
        "phase": result["last_phase"],
        "pairs": result["contact_pairs"],
        "next": REMEDIES.get(
            reason,
            "Inspect residuals against the previous revision. Verify real clearances and stiffness separately.",
        ),
        "restart": False,
    }


def inspect(trace: Path, summary: dict):
    model = {
        "model": "PicoSCARA",
        "movable_joints": [
            dict(
                name=k,
                type="revolute" if i < 2 else "prismatic",
                limits=dict(lower=JOINTS[k][0], upper=JOINTS[k][1]),
            )
            for i, k in enumerate(AXES)
        ],
    }
    phases = []
    peak = {k: 0.0 for k in AXES}
    n = 0
    with trace.open(newline="") as f:
        table = csv.DictReader(f)
        require(tuple(table.fieldnames or ()) == HEADER, "telemetry channel mismatch")
        for row in table:
            n += 1
            require(
                n <= 4000
                and None not in row
                and all(
                    math.isfinite(float(v)) for k, v in row.items() if k != "phase"
                ),
                "corrupt sample",
            )
            require(
                abs(float(row["time_s"]) - n * 0.020) < 0.0001,
                "stale or missing sample",
            )
            require(
                float(row["unexpected_contacts"]) == 0,
                "unexpected contact in telemetry",
            )
            if not phases or row["phase"] != phases[-1]:
                phases.append(row["phase"])
            position = [float(row[k]) for k in AXES]
            state = dict(
                header=dict(
                    stamp=dict(sec=n // 50, nanosec=(n % 50) * 20000000),
                    frame_id="base_link",
                ),
                name=list(AXES),
                position=position,
            )
            report = engine.run("compare", dict(model=model, state=state))
            require(
                report["status"] == "REVIEW", "legacy reviewer detected joint limit"
            )
            for k, val in zip(AXES, position):
                peak[k] = max(peak[k], abs(val - float(row["target_" + k])))
    require(
        phases
        == [
            "approach",
            "descend",
            "grip",
            "raise",
            "transfer",
            "lower",
            "release",
            "retract",
        ],
        "incomplete phase history",
    )
    require(
        n == summary["steps"] // 20
        and summary["success"]
        and summary["unexpected_contacts"] == 0
        and summary["peak_lift_m"] >= 0.024
        and summary["final_error_m"] <= 0.003,
        "failed telemetry gate",
    )
    require(
        max(peak[k] for k in AXES[:2]) < 0.08
        and peak["lift"] < 0.005
        and peak["gripper"] < 0.008,
        "tracking error",
    )
    return {
        "samples": n,
        "legacy_compare_passes": n,
        "phase_history": phases,
        "max_tracking_error_SI": peak,
        "diagnosis": diagnose(summary),
    }


def build(scene: Path, out: Path):
    report = inspect(scene / "telemetry.csv", read(scene / "result.json"))
    put(out / "monitor.json", report)
    (out / "metrics.prom").write_text(
        "# Measured in simulation only\n"
        + "".join(
            f'roboticsbob_max_tracking_error{{axis="{k}"}} {v:.10f}\n'
            for k, v in report["max_tracking_error_SI"].items()
        )
    )
    return report
