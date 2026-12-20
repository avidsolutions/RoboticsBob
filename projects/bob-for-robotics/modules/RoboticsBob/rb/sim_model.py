"""Shared PicoSCARA dimensions for mock ROS control and MuJoCo. SI throughout."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from xml.etree import ElementTree as ET

# name: minimum, maximum, velocity, effort, joint axis
JOINTS = {
    "shoulder": (-2.6, 2.6, 1.0, 0.30, "0 0 1"),
    "elbow": (0.15, 2.75, 1.0, 0.30, "0 0 1"),
    "lift": (0.0, 0.040, 0.06, 8.0, "0 0 1"),
    "gripper": (0.0, 0.032, 0.06, 4.0, "0 1 0"),
    "jaw_left": (0.0, 0.016, 0.03, 2.0, "0 1 0"),
    "jaw_right": (0.0, 0.016, 0.03, 2.0, "0 -1 0"),
}
AXES = tuple(JOINTS)[:4]
FINGERS = ("jaw_left", "jaw_right")
BLUE = "0.09 0.34 0.61 1"
DARK = "0.09 0.17 0.24 1"
LIGHT = "0.65 0.78 0.85 1"
GOLD = "0.99 0.64 0.16 1"
ORIGIN = (0.0, 0.0, 0.0)
Point = tuple[float, float, float]


def number(x: Real, name: str) -> float:
    if isinstance(x, bool) or not isinstance(x, Real) or not math.isfinite(x):
        raise ValueError(f"{name} must be a finite number")
    return float(x)


def dimensions(spec: dict) -> tuple[float, float, float]:
    """Return link lengths and payload mass, rejecting unsupported robot variants."""
    if not isinstance(spec, dict) or spec.get("name") != "PicoSCARA":
        raise ValueError("expected a PicoSCARA specification")
    result = []
    for key, lo, hi in (
        ("link1_mm", 110, 130),
        ("link2_mm", 90, 110),
        ("payload_g", 1, 20),
        ("cube_mm", 20, 20),
    ):
        value = number(spec.get(key), key)
        if not lo <= value <= hi:
            raise ValueError(f"{key} outside simulation range [{lo}, {hi}]")
        result.append(value / 1000)
    return tuple(result[:3])


@dataclass(frozen=True)
class Shape:
    name: str
    centre: Point
    # Cuboid full sides, or cylinder radius and length.
    size: tuple[float, ...]
    mass: float
    color: str


@dataclass(frozen=True)
class Body:
    name: str
    parent: str
    joint: str
    origin: Point
    parts: tuple[Shape, ...]


def bodies(spec: dict) -> tuple[Body, ...]:
    a, b, _ = dimensions(spec)

    def link(name, length, color):
        return (
            Shape(
                name, (length / 2, 0, 0), (length, 0.040, 0.010), 0.44 * length, color
            ),
            Shape(name + "_hub", ORIGIN, (0.020, 0.010), 0.010, color),
            Shape(name + "_end", (length, 0, 0), (0.020, 0.010), 0.010, color),
        )

    base = Body(
        "base_link",
        "",
        "",
        ORIGIN,
        (
            Shape("foot", (0, 0, 0.004), (0.080, 0.080, 0.008), 0.080, DARK),
            Shape("post", (0, 0, 0.0405), (0.024, 0.065), 0.070, LIGHT),
            Shape("shoulder_case", (0, 0, 0.089), (0.018, 0.032), 0.080, DARK),
        ),
    )
    upper = Body(
        "upper",
        base.name,
        "shoulder",
        (0, 0, 0.110),
        (
            *link("first", a, BLUE),
            Shape("elbow_case", (a, 0, 0.021), (0.018, 0.032), 0.080, DARK),
        ),
    )
    fore = Body(
        "forearm",
        upper.name,
        "elbow",
        (a, 0, 0.042),
        (
            *link("second", b, LIGHT),
            Shape("lift_case", (b, 0, -0.0355), (0.018, 0.061), 0.100, DARK),
        ),
    )
    slide = Body(
        "carriage",
        fore.name,
        "lift",
        (b, 0, -0.152),
        (
            Shape("rod", (0, 0, 0.064), (0.006, 0.044), 0.012, LIGHT),
            Shape("palm", (0, 0, 0.034), (0.028, 0.052, 0.016), 0.058, BLUE),
        ),
    )
    jaws = tuple(
        Body(
            name + "_pad",
            slide.name,
            name,
            (0, side * 0.003, 0.014),
            (Shape(name + "_face", ORIGIN, (0.016, 0.006, 0.024), 0.003, GOLD),),
        )
        for name, side in zip(FINGERS, (1, -1))
    )
    return base, upper, fore, slide, *jaws


def _inertia(parts: tuple[Shape, ...]):
    """Composite diagonal plus parallel-axis products, in the link frame."""
    mass = sum(p.mass for p in parts)
    centre = [sum(p.mass * p.centre[i] for p in parts) / mass for i in range(3)]
    terms = dict.fromkeys(("ixx", "iyy", "izz", "ixy", "ixz", "iyz"), 0.0)
    for p in parts:
        if len(p.size) == 2:
            r, h = p.size
            xx = yy = (3 * r * r + h * h) / 12
            zz = r * r / 2
        else:
            a, b, c = p.size
            xx, yy, zz = (
                (b * b + c * c) / 12,
                (a * a + c * c) / 12,
                (a * a + b * b) / 12,
            )
        x, y, z = (v - c for v, c in zip(p.centre, centre))
        for key, val in zip(
            terms,
            (
                xx + y * y + z * z,
                yy + x * x + z * z,
                zz + x * x + y * y,
                -x * y,
                -x * z,
                -y * z,
            ),
        ):
            terms[key] += p.mass * val
    return mass, centre, terms


def _v(values) -> str:
    return " ".join(f"{v:.14g}" for v in values)


def _xml(root) -> str:
    ET.indent(root)
    return ET.tostring(root, encoding="unicode") + "\n"


def urdf(spec: dict) -> str:
    """Generate the ROS 2 mock assembly and symmetric jaw transmission."""
    robot = ET.Element("robot", name="PicoSCARA")
    sub = ET.SubElement
    # Root frame has no inertia. The last link is a virtual joint for the full gap.
    sub(robot, "link", name="world")
    for body in (*bodies(spec), Body("gap_state", "carriage", "gripper", ORIGIN, ())):
        link = sub(robot, "link", name=body.name)
        if body.parts:
            inertial = sub(link, "inertial")
            mass, centre, terms = _inertia(body.parts)
            sub(inertial, "origin", xyz=_v(centre))
            sub(inertial, "mass", value=str(mass))
            sub(inertial, "inertia", {k: str(v) for k, v in terms.items()})
        for p in body.parts:
            for tag in ("visual", "collision"):
                shape = sub(link, tag, name=p.name)
                sub(shape, "origin", xyz=_v(p.centre))
                geom = sub(shape, "geometry")
                if len(p.size) == 2:
                    sub(geom, "cylinder", radius=str(p.size[0]), length=str(p.size[1]))
                else:
                    sub(geom, "box", size=_v(p.size))
                if tag == "visual":
                    sub(
                        sub(shape, "material", name=p.name + "_color"),
                        "color",
                        rgba=p.color,
                    )
        name = body.joint
        kind = ("revolute" if name in AXES[:2] else "prismatic") if name else "fixed"
        joint = sub(robot, "joint", name=name or "base_fixed", type=kind)
        sub(joint, "origin", xyz=_v(body.origin))
        sub(joint, "parent", link=body.parent or "world")
        sub(joint, "child", link=body.name)
        if name:
            lo, hi, rate, force, axis = JOINTS[name]
            sub(joint, "axis", xyz=axis)
            sub(
                joint,
                "limit",
                lower=str(lo),
                upper=str(hi),
                velocity=str(rate),
                effort=str(force),
            )
            if name in FINGERS:
                sub(joint, "mimic", joint="gripper", multiplier="0.5", offset="0")
    control = sub(robot, "ros2_control", name="PicoSCARAMock", type="system")
    sub(sub(control, "hardware"), "plugin").text = "mock_components/GenericSystem"
    for name in JOINTS:
        joint = sub(control, "joint", name=name)
        if name in AXES:
            cmd = sub(joint, "command_interface", name="position")
            for key, val in zip(("min", "max"), JOINTS[name][:2]):
                sub(cmd, "param", name=key).text = str(val)
        pos = sub(joint, "state_interface", name="position")
        sub(pos, "param", name="initial_value").text = "0.5" if name == "elbow" else "0"
        sub(joint, "state_interface", name="velocity")
    return _xml(robot)


def scene(
    spec: dict,
    initial: tuple[float, ...],
    cube: tuple[float, float],
    yaw: float,
    obstacle: tuple[float, float] | None = None,
) -> str:
    """Render headless MJCF. No meshes, external files, plugins or robot drivers."""
    _, _, load = dimensions(spec)
    root = ET.Element("mujoco", model="PicoSCARA")
    sub = ET.SubElement
    sub(root, "compiler", angle="radian", autolimits="true")
    sub(
        root,
        "option",
        timestep="0.001",
        gravity="0 0 -9.81",
        integrator="implicitfast",
        cone="elliptic",
        impratio="20",
        solver="Newton",
        iterations="60",
    )
    sub(
        sub(root, "default"),
        "geom",
        friction=".95 .002 .0001",
        condim="4",
        solref=".005 1",
        solimp=".95 .99 .001",
    )
    world = sub(root, "worldbody")
    sub(world, "light", pos=".1 .1 .6", dir="0 0 -1")
    sub(
        world,
        "geom",
        name="desk",
        type="plane",
        size=".32 .32 .01",
        rgba=".25 .32 .4 1",
    )
    if obstacle is not None:
        sub(
            world,
            "geom",
            name="barrier",
            type="box",
            pos=_v((*obstacle, 0.017)),
            size=".005 .005 .017",
            rgba=".9 .1 .1 1",
        )
    actuators = sub(root, "actuator")
    sensors = sub(root, "sensor")
    node = {}
    for body in bodies(spec):
        name = body.joint
        parent = node[body.parent] if body.parent else world
        item = node[body.name] = sub(
            parent, "body", name=body.name, pos=_v(body.origin)
        )
        if name:
            lo, hi, _, effort, axis = JOINTS[name]
            if name in AXES[:2]:
                kind, kp, kd, armature = "hinge", "40", ".8", ".002"
            else:
                # Ideal counterbalanced lift. Cube weight remains on the jaws.
                item.set("gravcomp", "1")
                kind, kp, kd, armature = (
                    ("slide", "2000", "23", ".015")
                    if name == "lift"
                    else ("slide", "600", "14", ".012")
                )
            sub(
                item,
                "joint",
                name=name,
                type=kind,
                range=_v((lo, hi)),
                axis=axis,
                armature=armature,
            )
            sub(
                actuators,
                "position",
                name=name + "_servo",
                joint=name,
                kp=kp,
                kv=kd,
                ctrlrange=_v((lo, hi)),
                forcerange=_v((-effort, effort)),
            )
            sub(sensors, "jointpos", name=name + "_encoder", joint=name)
            sub(sensors, "jointvel", name=name + "_speed", joint=name)
            sub(sensors, "actuatorfrc", name=name + "_effort", actuator=name + "_servo")
            if name == "lift":
                sub(item, "site", name="tcp", pos="0 0 .002", size=".001")
        for p in body.parts:
            cyl = len(p.size) == 2
            size = (p.size[0], p.size[1] / 2) if cyl else [s / 2 for s in p.size]
            sub(
                item,
                "geom",
                name=p.name,
                type="cylinder" if cyl else "box",
                mass=str(p.mass),
                pos=_v(p.centre),
                size=_v(size),
                rgba=p.color,
            )
    sub(sub(root, "contact"), "exclude", body1="base_link", body2="upper")
    # One translational degree per pad. Equal setpoints retain compliance under load.
    rest = (*cube, 0.010)
    quat = (math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2))
    block = sub(world, "body", name="payload", pos=_v(rest), quat=_v(quat))
    sub(block, "freejoint", name="block")
    sub(
        block,
        "geom",
        type="box",
        size=".01 .01 .01",
        mass=str(load),
        name="cube",
        rgba=".10 .84 .55 1",
    )
    sub(sensors, "framepos", name="tcp_position", objtype="site", objname="tcp")
    sub(sensors, "framepos", name="block_position", objtype="body", objname="payload")
    sub(
        sub(root, "keyframe"),
        "key",
        name="ready",
        qpos=_v((*initial, *rest, *quat)),
        ctrl=_v(initial),
    )
    return _xml(root)
