"""PicoSCARA inverse kinematics, motion planning and MuJoCo acceptance checks."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from .sim_model import AXES, FINGERS, JOINTS, dimensions, number, urdf

XY = tuple[float, float]
Pose = tuple[float, float, float, float]
PICK = (0.14, 0.04)
PLACE = (0.10, 0.13)


def _valid(name: str, value: float) -> float:
    lo, hi = JOINTS[name][:2]
    if not lo <= number(value, name) <= hi:
        raise ValueError(f"{name} outside joint limits")
    return float(value)


def fk(spec: dict, q1: float, q2: float) -> XY:
    """Table-frame gripper axis in metres at two joint positions in radians."""
    a, b, _ = dimensions(spec)
    s, e = _valid("shoulder", q1), _valid("elbow", q2)
    return a * math.cos(s) + b * math.cos(s + e), a * math.sin(s) + b * math.sin(s + e)


def ik(spec: dict, x: float, y: float) -> XY:
    """Positive-elbow analytic solution. Invalid targets are never clipped."""
    a, b, _ = dimensions(spec)
    x, y = number(x, "x"), number(y, "y")
    c = (x * x + y * y - a * a - b * b) / (2 * a * b)
    if not -1 <= c <= 1:
        raise ValueError("target outside annular reach")
    e = math.acos(c)
    s = math.remainder(
        math.atan2(y, x) - math.atan2(b * math.sin(e), a + b * c), 2 * math.pi
    )
    return _valid("shoulder", s), _valid("elbow", e)


HEADER = (
    "time_s",
    "phase",
    *AXES,
    *("target_" + name for name in AXES),
    "tcp_x",
    "tcp_y",
    "tcp_z",
    "cube_x",
    "cube_y",
    "cube_z",
    "contacts",
    "unexpected_contacts",
    "cube_yaw",
)
FAULTS = (None, "jam", "obstacle", "encoder", "stop")
HIGH, LOW, OPEN, CLOSE = 0.033, 0.001, 0.031, 0.017
START: Pose = (0.0, 1.45, HIGH, OPEN)


def _point(values, key: str) -> XY:
    if not isinstance(values, (list, tuple)) or len(values) != 2:
        raise ValueError(f"{key} must be an XY point")
    return number(values[0], key), number(values[1], key)


def _split(pose: Pose) -> tuple[float, ...]:
    return *pose[:3], pose[3] / 2, pose[3] / 2


def plan(spec: dict, pick: XY, place: XY) -> list[dict]:
    """Produce a rest-to-rest trajectory with 20% commanded speed reserve."""
    pick, place = _point(pick, "pick"), _point(place, "place")
    p, q = ik(spec, *pick), ik(spec, *place)
    # For this positive-elbow branch radial reach decreases monotonically
    # with elbow angle. Joint interpolation cannot exceed the endpoint elbow
    # maximum. Exclude the square base plus the entire hand swept envelope.
    if (
        min(math.hypot(*point) for point in (pick, place))
        <= math.sqrt(2) * 0.040 + 0.030
    ):
        raise ValueError("target crosses the base exclusion envelope")
    if math.dist(pick, place) < 0.035:
        raise ValueError("insufficient pick/place separation")
    waypoints = [
        ("approach", (*p, HIGH, OPEN)),
        ("descend", (*p, LOW, OPEN)),
        ("grip", (*p, LOW, CLOSE)),
        ("raise", (*p, HIGH, CLOSE)),
        ("transfer", (*q, HIGH, CLOSE)),
        ("lower", (*q, LOW, CLOSE)),
        ("release", (*q, LOW, OPEN)),
        ("retract", (*q, HIGH, OPEN)),
    ]
    previous = START
    segments = []
    for phase, target in waypoints:
        # Peak derivative of 10u^3 - 15u^4 + 6u^5 is 1.875.
        times = [
            1.875 * abs(_valid(j, b) - a) / (0.8 * JOINTS[j][2])
            for j, a, b in zip(AXES, previous, target)
        ]
        # Peak absolute second derivative is 10/sqrt(3). Acceleration
        # envelopes are shared with preliminary mechanical sizing.
        times.extend(
            math.sqrt(10 / math.sqrt(3) * abs(b - a) / acc)
            for a, b, acc in zip(previous, target, (2.0, 2.0, 0.5, 0.5))
        )
        # Allow additional compliance margin when centering a misaligned cube.
        minimum = 800 if phase in ("grip", "release") else 400
        duration_ms = max(minimum, math.ceil(max(times) * 50) * 20)
        segments.append(
            dict(
                phase=phase,
                start=previous,
                goal=target,
                move_ms=duration_ms,
                dwell_ms=180,
            )
        )
        previous = target
    return segments


def _target(segment: dict, ms: int) -> Pose:
    u = min(1.0, ms / segment["move_ms"])
    t = u * u * u * (10 + u * (-15 + 6 * u))
    return tuple(a + t * (b - a) for a, b in zip(segment["start"], segment["goal"]))


def _contacts(model, data, phase):
    allowed = {frozenset(("cube", "desk"))}
    if phase in ("grip", "raise", "transfer", "lower", "release"):
        allowed.update(frozenset(("cube", j + "_face")) for j in FINGERS)
    touching = set()
    problems = set()
    for c in data.contact:
        pair = frozenset((model.geom(c.geom1).name, model.geom(c.geom2).name))
        if pair not in allowed or (phase == "transfer" and "desk" in pair):
            problems.add("/".join(sorted(pair)))
        elif "cube" in pair:
            touching.update(pair - {"cube"})
    return touching, problems


def run(
    spec: dict,
    out: Path,
    pick: XY = PICK,
    place: XY = PLACE,
    cube: XY = PICK,
    *,
    fault: str | None = None,
) -> dict:
    """Execute a digital trial. Inputs are independent targets and true cube location."""
    import mujoco as mj
    import numpy as np
    from .sim_model import scene
    from .sim_replay import replay

    if fault not in FAULTS:
        raise ValueError("unknown simulation fault")
    pick, place, cube = (
        _point(pick, "pick"),
        _point(place, "place"),
        _point(cube, "cube"),
    )
    segments = plan(spec, pick, place)
    mid = _target(segments[4], segments[4]["move_ms"] // 2)
    obstacle = fk(spec, *mid[:2]) if fault == "obstacle" else None
    xml = scene(spec, _split(START), cube, sum(ik(spec, *cube)), obstacle)
    model = mj.MjModel.from_xml_string(xml)
    d = mj.MjData(model)
    mj.mj_resetDataKeyframe(model, d, 0)
    mj.mj_forward(model, d)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if out.is_symlink() or any(
        (out / p).exists() or (out / p).is_symlink()
        for p in (
            "picoscara.urdf",
            "scene.xml",
            "plan.json",
            "telemetry.csv",
            "replay.html",
            "result.json",
        )
    ):
        raise FileExistsError("use a fresh simulation output directory")
    with (out / "picoscara.urdf").open("x") as f:
        f.write(urdf(spec))
    with (out / "scene.xml").open("x") as f:
        f.write(xml)
    trajectory = dict(
        spec=spec,
        pick=pick,
        place=place,
        cube=cube,
        fault=fault,
        obstacle=obstacle,
        interpolation="quintic",
        axes=AXES,
        segments=segments,
    )
    with (out / "plan.json").open("x") as f:
        f.write(json.dumps(trajectory, indent=2, allow_nan=False) + "\n")
    limits = np.array([JOINTS[j][:3] for j in (*AXES[:3], *FINGERS)])
    effort_limits = np.array([JOINTS[j][3] for j in (*AXES[:3], *FINGERS)])
    peak_speed = np.zeros(5)
    peak_effort = np.zeros(5)
    reason = None
    contact_problems = set()
    peak_lift = 0.0
    grasp_samples = steps = last_encoder_ms = 0
    both = {j + "_face" for j in FINGERS}
    with (out / "telemetry.csv").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for segment in segments:
            phase = segment["phase"]
            count = segment["move_ms"] + segment["dwell_ms"]
            for ms in range(1, count + 1):
                steps += 1
                target = _target(segment, ms)
                d.ctrl[:] = _split(target)
                if fault == "jam":
                    d.ctrl[3:] = OPEN / 2
                mj.mj_step(model, d)
                # MuJoCo encoders/contact pairs describe the pre-integration state.
                # Refresh so each recorded frame shares the completed step's timestamp.
                mj.mj_forward(model, d)
                q, vel, force = d.sensordata[:15].reshape(5, 3).T
                tcp, block = d.sensordata[15:18], d.sensordata[18:]
                peak_speed = np.maximum(peak_speed, np.abs(vel))
                peak_effort = np.maximum(peak_effort, np.abs(force))
                peak_lift = max(peak_lift, float(block[2] - 0.01))
                contacts, problems = _contacts(model, d, phase)
                contact_problems.update(problems)
                if d.warning.number.any() or not np.isfinite(d.sensordata).all():
                    reason = "numerical fault"
                elif contact_problems:
                    reason = "unexpected contact"
                elif (q < limits[:, 0] - 1e-8).any() or (q > limits[:, 1] + 1e-8).any():
                    reason = "joint limit"
                elif (peak_speed > limits[:, 2] + 1e-6).any():
                    reason = "velocity limit"
                elif (peak_effort > effort_limits + 1e-6).any():
                    reason = "effort limit"
                elif phase == "grip" and ms == count and not both <= contacts:
                    reason = "no bilateral grip"
                elif phase in ("raise", "transfer", "lower"):
                    if not both <= contacts:
                        reason = "lost grip"
                    elif phase == "transfer" and block[2] < 0.034:
                        reason = "insufficient clearance"
                    else:
                        grasp_samples += 1
                # Simulate a stale sensor stream while retaining physics truth.
                if fault != "encoder" or steps < 200:
                    last_encoder_ms = steps
                if not reason and steps - last_encoder_ms >= 40:
                    reason = "encoder timeout"
                if not reason and fault == "stop" and steps == 200:
                    reason = "operator stop"
                if reason or steps % 20 == 0:
                    values = (*q[:3], q[3] + q[4], *target, *tcp, *block)
                    w, i, j, k = d.qpos[-4:]
                    yaw = math.atan2(2 * (w * k + i * j), 1 - 2 * (j * j + k * k))
                    writer.writerow(
                        [
                            f"{steps / 1000:.3f}",
                            phase,
                            *(f"{v:.9f}" for v in values),
                            d.ncon,
                            len(problems),
                            f"{yaw:.9f}",
                        ]
                    )
                if reason:
                    break
            if reason:
                break
    error = math.dist(place, block[:2])
    if not reason:
        if "desk" not in contacts or contacts & both or abs(block[2] - 0.010) > 0.0005:
            reason = "release failed"
        elif (
            error > 0.003
            or peak_lift < 0.024
            or np.linalg.norm(d.qvel[5:8]) > 0.001
            or np.linalg.norm(d.qvel[8:]) > 0.01
        ):
            reason = "placement tolerance"
    result = dict(
        success=reason is None,
        reason=reason,
        engine=f"MuJoCo {mj.__version__}",
        duration_s=steps / 1000,
        steps=steps,
        telemetry="telemetry.csv",
        pick_m=list(pick),
        place_m=list(place),
        final_xyz_m=block.tolist(),
        final_error_m=error,
        peak_lift_m=peak_lift,
        peak_speed=peak_speed.tolist(),
        peak_effort=peak_effort.tolist(),
        unexpected_contacts=len(contact_problems),
        contact_pairs=sorted(contact_problems),
        bilateral_transport_steps=grasp_samples,
        last_phase=phase,
        fault=fault,
        scope="headless rigid-body simulation only",
    )
    result["replay"] = "replay.html"
    replay(out, trajectory, result)
    with (out / "result.json").open("x") as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def build(spec: dict, out: Path) -> dict:
    """Require successful physics acceptance of the reference task."""
    summary = run(spec, out)
    if not summary["success"]:
        raise RuntimeError("simulation HOLD: " + summary["reason"])
    return summary
