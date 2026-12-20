"""Offline cross-check of the URDF and one measured MuJoCo rollout in Drake."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import stat
from importlib.metadata import version
from pathlib import Path
from xml.etree import ElementTree as ET

from .common import read, require
from .sim import AXES, FINGERS, HEADER, JOINTS, urdf


def _snapshot(path: Path, limit: int) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        require(stat.S_ISREG(os.fstat(fd).st_mode), "expected a regular file")
        data = f.read(limit + 1)
    require(0 < len(data) <= limit, "input size out of bounds")
    return data


def _physical_model(spec: dict, original: bytes) -> str:
    # Native parsers must never consume user-supplied links, plugins or file paths.
    expected = urdf(spec)
    require(
        original == expected.encode(), "generated URDF differs from the pinned design"
    )
    root = ET.fromstring(expected)
    # Replace the massless virtual full-gap coordinate by two measured half-gaps.
    for query in ("ros2_control", "link[@name='gap_state']", "joint[@name='gripper']"):
        root.remove(root.find(query))
    for joint in root.findall("joint[mimic]"):
        joint.remove(joint.find("mimic"))
    return ET.tostring(root, encoding="unicode")


def verify(directory: Path) -> dict:
    """Validate limits, gravity, inertia, sampled poses and robot self-penetration."""
    import numpy as np
    from pydrake.systems.framework import DiagramBuilder
    from pydrake.multibody.plant import AddMultibodyPlantSceneGraph
    from pydrake.multibody.parsing import Parser

    require(version("drake") == "1.60.0", "expected Drake 1.60.0")
    require(
        directory.is_dir() and not directory.is_symlink(),
        "expected simulation directory",
    )
    spec = read(directory / "plan.json")["spec"]
    summary = read(directory / "result.json")
    require(
        summary["success"] is True and summary["unexpected_contacts"] == 0,
        "only completed, passing trials can be cross-checked",
    )
    original = _snapshot(directory / "picoscara.urdf", 65536)
    raw = _snapshot(directory / "telemetry.csv", 2**20)
    normalized = _physical_model(spec, original)
    builder = DiagramBuilder()
    plant, graph = AddMultibodyPlantSceneGraph(builder, time_step=0.001)
    Parser(plant).AddModelsFromString(normalized, "urdf")
    plant.Finalize()
    diagram = builder.Build()
    context = diagram.CreateDefaultContext()
    pc = plant.GetMyMutableContextFromRoot(context)
    gc = graph.GetMyContextFromRoot(context)
    axes = (*AXES[:3], *FINGERS)
    indices = [plant.GetJointByName(name).position_start() for name in axes]
    require(
        sorted(indices) == list(range(5)) and plant.num_positions() == 5,
        "joint count mismatch",
    )
    lo, hi = plant.GetPositionLowerLimits(), plant.GetPositionUpperLimits()
    for name, i in zip(axes, indices):
        require(
            (lo[i], hi[i], plant.GetVelocityUpperLimits()[i]) == JOINTS[name][:3],
            f"limit mismatch for {name}",
        )
    rows = csv.DictReader(io.StringIO(raw.decode("utf8")))
    require(tuple(rows.fieldnames or ()) == HEADER, "unexpected telemetry schema")
    count = 0
    residual = lift_force = 0.0
    min_eigenvalue = math.inf
    phases = []
    for count, row in enumerate(rows, 1):
        require(
            count <= 4000
            and None not in row
            and all(math.isfinite(float(v)) for k, v in row.items() if k != "phase"),
            "invalid sample",
        )
        require(
            abs(float(row["time_s"]) - count / 50) < 1e-6
            and int(row["unexpected_contacts"]) == 0,
            "invalid capture time or contact",
        )
        if not phases or phases[-1] != row["phase"]:
            phases.append(row["phase"])
        state = np.zeros(5)
        gap = float(row["gripper"])
        state[indices] = [*(float(row[k]) for k in AXES[:3]), gap / 2, gap / 2]
        require(
            np.all((lo <= state) & (state <= hi)), "joint position outside URDF limits"
        )
        plant.SetPositions(pc, state)
        pose = plant.GetBodyByName("carriage").EvalPoseInWorld(pc).translation()
        measured = [float(row[k]) for k in ("tcp_x", "tcp_y", "tcp_z")]
        residual = max(residual, math.dist(pose + [0, 0, 0.002], measured))
        require(residual < 2e-8, f"tool position mismatch at sample {count}")
        contacts = graph.get_query_output_port().Eval(gc).ComputePointPairPenetration()
        require(
            not any(pair.depth > 1e-7 for pair in contacts),
            f"self-penetration at sample {count}",
        )
        inertia = plant.CalcMassMatrix(pc)
        low = float(np.linalg.eigvalsh(inertia).min())
        require(math.isfinite(low) and low > 0, "mass matrix is not positive definite")
        min_eigenvalue = min(min_eigenvalue, low)
        weight = float(-plant.CalcGravityGeneralizedForces(pc)[indices[2]])
        require(0 < weight <= JOINTS["lift"][3], "lift holding load outside envelope")
        lift_force = max(lift_force, weight)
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
        ]
        and count * 20 == summary["steps"],
        "incomplete trial",
    )
    return dict(
        status="PASS",
        drake=version("drake"),
        numpy=np.__version__,
        urdf_sha256=hashlib.sha256(original).hexdigest(),
        telemetry_sha256=hashlib.sha256(raw).hexdigest(),
        samples=count,
        joint_limits_verified=5,
        max_pose_error_m=residual,
        minimum_mass_matrix_eigenvalue=min_eigenvalue,
        maximum_unloaded_lift_force_N=lift_force,
        sampled_self_penetrations=0,
        scope="URDF kinematics, unloaded inertia and sampled self-collision only",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="One completed MuJoCo trial directory"
    )
    args = parser.parse_args()
    try:
        print(
            json.dumps(
                verify(args.directory), allow_nan=False, sort_keys=True, indent=2
            )
        )
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        ImportError,
        RuntimeError,
        csv.Error,
    ) as exc:
        parser.exit(1, "HOLD: " + str(exc) + "\n")
