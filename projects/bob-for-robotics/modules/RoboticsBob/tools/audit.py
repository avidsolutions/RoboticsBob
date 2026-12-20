"""Inventory the catalog by actual adapter boundary, independently of its marketing label."""

from collections import Counter
import csv, json, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
# scope, status, evidence, limitation
overrides = {
    "onnx": (
        "local inference",
        "tested",
        "rb/portable.py",
        "Generated CPU heads only. No arbitrary model loading",
    ),
    "lerobot": (
        "local dataset adapter",
        "partial",
        "rb/episodes.py",
        "Single v3 feature profile on a synthetic Parquet fixture. No SDK, training service or Hub access",
    ),
    "cadquery": (
        "local CAD",
        "tested",
        "rb/mechanical.py",
        "STEP/STL and fit checks only; no material qualification",
    ),
    "tripo": (
        "API",
        "fixture only",
        "providers.py",
        "Read balance or existing job, live credentials untested",
    ),
    "onshape": (
        "API",
        "fixture only",
        "providers.py",
        "Document ID equality only, no CAD edits or live read",
    ),
    "openscad": (
        "local CAD",
        "unverified adapter",
        "rb/cad_tools.py",
        "Script generated. Native render unobserved",
    ),
    "freecad": (
        "local CAD",
        "unverified adapter",
        "rb/cad_tools.py",
        "Read-only STEP check, native execution pending",
    ),
    "blender": (
        "local CAD",
        "tested",
        "rb/cad_tools.py",
        "STL to GLB exchange and extents only",
    ),
    "kicad": (
        "local generation",
        "partial",
        "rb/controls.py",
        "PCB passthrough fixture tested. Editor IPC mocked and DRC pending",
    ),
    "ros2": (
        "ROS package generation",
        "partial",
        "rb/controls_assets/ros_ws",
        "Mock package generated, no ROS graph tested",
    ),
    "description": (
        "simulation",
        "tested",
        "rb/sim_model.py",
        "URDF export, no Xacro evaluation",
    ),
    "tf2": (
        "offline export",
        "partial",
        "engine.py",
        "Timestamp windows only, no live lookup",
    ),
    "ros2control": (
        "simulation",
        "partial",
        "rb/controls.py",
        "Mock interfaces generated. No controller manager process or drive",
    ),
    "mujoco": (
        "simulation",
        "tested",
        "rb/sim.py",
        "Tabletop rigid-body model and fault injection only",
    ),
    "opencv": (
        "local perception",
        "tested",
        "rb/vision.py",
        "Single colored object on calibrated synthetic plane",
    ),
    "torch": (
        "local training",
        "tested",
        "rb/learning.py",
        "CPU behavior cloning of joint waypoints only",
    ),
    "sqlite": (
        "local evidence",
        "tested",
        "robotics.py",
        "Evidence age journal, no external database",
    ),
    "prometheus": (
        "local export",
        "partial",
        "rb/monitor.py",
        "Text exposition generated, no collector or query",
    ),
    "rebot": (
        "model parser",
        "partial",
        "task_routes.py",
        "Digest-checked URDF inspection, no vendor SDK or robot",
    ),
}


def rows():
    catalog = json.loads((root / "integrations/catalog.json").read_text())
    assert len(catalog) == len({c["id"] for c in catalog}) == 76
    assert set(overrides) <= {c["id"] for c in catalog}
    for r in catalog:
        k = r["id"]
        domain = r["family"]
        scope = (
            "physical hardware"
            if domain in ("hardware", "fabrication")
            or k in ("realsense", "depthai", "ouster", "digit", "micro-ros")
            else "simulation"
            if domain == "simulation"
            else "external tool"
        )
        default = (
            scope,
            "guided",
            "integrations/catalog.json",
            "Requires upstream client, no tested integration",
        )
        if "task" in r:
            default = (
                scope,
                "guided + pinned reference",
                "task_routes.py",
                "Offline procedure routing only. Reference loader does not exercise the SDK",
            )
        if k in ("openapi", "vda5050"):
            default = (
                "schema or standard",
                "documentation only",
                "integrations/catalog.json",
                "No protocol implementation or validator",
            )
        category, status, file, note = overrides.get(k, default)
        assert (root / file).exists()
        yield dict(
            id=k,
            name=r["name"],
            family=domain,
            baseline=r["implementation"],
            boundary=category,
            status=status,
            evidence=file,
            limits=note,
            external_acceptance="NONE",
            prerequisite=r["access"],
            reference=r["docs"],
        )


if __name__ == "__main__":
    items = list(rows())
    with (root / "integrations/audit.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(items[0]))
        w.writeheader()
        w.writerows(items)
    print(Counter(r["status"] for r in items))
