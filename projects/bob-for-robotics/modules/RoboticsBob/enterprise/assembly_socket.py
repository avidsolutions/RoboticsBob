"""Contact-based fixture for a rectangular carrier and a keyed mechanical socket.

All geometry is generated here. The scene never accepts externally supplied XML.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from rb import sim, sim_model
from rb.common import number, put, require

PIN_MM = (9.0, 6.0)
SLACK_MM = 0.70
RIM_M = 0.0053
AXES = ("shoulder", "elbow", "lift", "jaw_left", "jaw_right")


def scene(spec, source, socket, pin_mm):
    """Reuse the 20 mm carrier grip, preserving payload mass and ROS joint limits."""
    width, height = (number(dim, 4.0, 10.0) * 0.001 for dim in pin_mm)
    raw = sim_model.scene(
        spec, sim._split(sim.START), source, sum(sim.ik(spec, *source))
    )
    root = ET.fromstring(raw)
    carrier = root.find("./worldbody/body[@name='payload']")
    mass = spec["payload_g"] * 0.001
    carrier.find("geom").attrib.update(
        size=".01 .01 .007", pos="0 0 .003", mass=str(mass * 0.90)
    )
    ET.SubElement(
        carrier,
        "geom",
        name="pin",
        type="box",
        pos="0 0 -.007",
        size=sim_model._v((width / 2, height / 2, 0.003)),
        mass=str(mass * 0.10),
    )
    body = ET.SubElement(
        root.find("worldbody"),
        "body",
        name="socket",
        pos=sim_model._v((*socket, 0)),
        euler=sim_model._v((0, 0, sum(sim.ik(spec, *socket)))),
    )
    a, b = (0.001 * (s / 2 + SLACK_MM) for s in PIN_MM)
    for side in (-1, 1):
        for axis, pos, size in [
            ("x", ((a + 0.001) * side, 0, RIM_M / 2), (0.001, b + 0.002, RIM_M / 2)),
            ("y", (0, (b + 0.001) * side, RIM_M / 2), (a, 0.001, RIM_M / 2)),
        ]:
            ET.SubElement(
                body,
                "geom",
                type="box",
                name=f"wall{axis}{side}",
                pos=sim_model._v(pos),
                size=sim_model._v(size),
            )
    return ET.tostring(root, encoding="unicode")


def pin_pose(d, pin_mm):
    """Measure all eight corners in the socket frame. Coordinates are in millimeters."""
    rot = d.body("payload").xmat.reshape(3, 3)
    axis = d.body("socket").xmat.reshape(3, 3)
    xy = (d.body("payload").xpos - d.body("socket").xpos) @ axis
    points = (
        np.array(
            [
                [x * pin_mm[0] / 2, y * pin_mm[1] / 2, z]
                for x in (-1, 1)
                for y in (-1, 1)
                for z in (-10.0, -4.0)
            ]
        )
        * 0.001
    )
    corners = (xy + points @ rot.T @ axis) * 1000
    return xy[:2] * 1000, corners


def seat(d, pin_mm):
    xy, corners = pin_pose(d, pin_mm)
    clearance = min(
        np.asarray(PIN_MM) / 2 + SLACK_MM - np.abs(corners[:, :2]).max(axis=0)
    )
    depth = RIM_M * 1000 - max(corners[::2, 2])
    return {
        "depth_mm": float(depth),
        "lateral_margin_mm": float(clearance),
        "axis_error_mm": math.hypot(*xy),
        "tip_floor_min_mm": float(corners[:, 2].min()),
    }


def insert(out: Path, spec, pick, place, source, socket, pin_mm=PIN_MM):
    """Run a free rigid body from grasp through release. No weld, attachment or teleport."""
    segments = sim.plan(spec, pick, place)
    xml = scene(spec, source, socket, pin_mm)
    model = mj.MjModel.from_xml_string(xml)
    d = mj.MjData(model)
    mj.mj_resetDataKeyframe(model, d, 0)
    mj.mj_forward(model, d)
    out.mkdir(parents=True, exist_ok=False)
    (out / "scene.xml").write_text(xml)
    put(
        out / "plan.json",
        {
            "pick": pick,
            "place": place,
            "source": source,
            "socket": socket,
            "pin_mm": pin_mm,
            "segments": segments,
        },
    )
    limits = np.array([sim.JOINTS[k][:4] for k in AXES])
    faces = {k + "_face" for k in AXES[-2:]}
    names = {i: model.geom(i).name for i in range(model.ngeom)}
    permitted = {frozenset(("desk", "pin"))}
    both_permitted = {frozenset((j, "cube")) for j in faces}
    failure = None
    peak = 0.0
    held_samples = 0
    incidents = set()
    profile = []
    steps = 0
    with (out / "telemetry.csv").open("x", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            (
                "time_s",
                "phase",
                *AXES,
                "carrier_x_m",
                "carrier_y_m",
                "carrier_z_m",
                "bilateral_contact",
                "rim_contact",
                "effort_peak_N",
            )
        )
        for segment in segments:
            phase = segment["phase"]
            duration = segment["move_ms"] + segment["dwell_ms"]
            for ms in range(1, duration + 1):
                d.ctrl[:] = sim._split(sim._target(segment, ms))
                mj.mj_step(model, d)
                mj.mj_forward(model, d)
                steps += 1
                q, rate, effort = d.sensordata[:15].reshape(5, 3).T
                block = d.body("payload").xpos
                peak = max(peak, float(block[2] - 0.010))
                pairs = {frozenset((names[c.geom1], names[c.geom2])) for c in d.contact}
                hits = pairs - permitted
                if phase in ("grip", "raise", "transfer", "lower", "release"):
                    hits = hits - both_permitted
                if phase == "transfer" and pairs & permitted:
                    hits |= pairs & permitted
                incidents.update("/".join(sorted(pair)) for pair in hits)
                grasped = both_permitted <= pairs
                if d.warning.number.any() or not np.isfinite(d.sensordata).all():
                    failure = "numerical fault"
                elif hits:
                    failure = "unexpected contact"
                elif (
                    (q < limits[:, 0] - 1e-8).any()
                    or (q > limits[:, 1] + 1e-8).any()
                    or (abs(rate) > limits[:, 2] + 1e-6).any()
                    or (abs(effort) > limits[:, 3] + 1e-6).any()
                ):
                    failure = "joint envelope"
                elif phase == "grip" and ms == duration and not grasped:
                    failure = "no bilateral grip"
                elif phase in ("raise", "transfer", "lower"):
                    if not grasped:
                        failure = "lost grip"
                    elif phase == "transfer" and block[2] < 0.034:
                        failure = "insufficient clearance"
                    else:
                        held_samples += 1
                if (
                    failure
                    or steps % 20 == 0
                    or (segment is segments[-1] and ms == duration)
                ):
                    if phase in ("lower", "release", "retract"):
                        xy_mm, corners = pin_pose(d, pin_mm)
                        profile.append(
                            {
                                "ms": steps,
                                "phase": phase,
                                "rim": bool(incidents),
                                "axis_mm": round(math.hypot(*xy_mm), 5),
                                "corners_mm": corners.round(5).tolist(),
                            }
                        )
                    writer.writerow(
                        [
                            f"{steps / 1000:.3f}",
                            phase,
                            *(f"{v:.9f}" for v in (*q, *block)),
                            int(grasped),
                            int(any("wall" in pair for pair in incidents)),
                            f"{max(abs(effort[2:])):.7f}",
                        ]
                    )
                if failure:
                    break
            if failure:
                break
    put(out / "profile.json", profile)
    measurement = seat(d, pin_mm)
    released = bool(
        pairs == permitted
        and np.linalg.norm(d.qvel[5:8]) <= 0.001
        and np.linalg.norm(d.qvel[8:]) <= 0.01
    )
    if not failure and not (
        released
        and held_samples > 0
        and peak >= 0.024
        and measurement["axis_error_mm"] <= 0.5
        and measurement["depth_mm"] >= 5.1
        and measurement["tip_floor_min_mm"] >= -0.02
        and measurement["lateral_margin_mm"] >= 0.1
    ):
        failure = "seat verification"
    result = dict(
        scope="MuJoCo free carrier and mechanical socket only",
        engine=mj.__version__,
        steps=steps,
        duration_s=steps * 0.001,
        success=failure is None,
        last_phase=phase,
        reason=failure,
        release_settled=released,
        transport_ticks=held_samples,
        peak_lift_mm=peak * 1000,
        unexpected_pairs=sorted(incidents),
        rim_contact=any("wall" in p for p in incidents),
        **measurement,
    )
    require(abs(d.time - result["duration_s"]) < 1e-6, "unexpected clock drift")
    return put(out / "result.json", result)
