"""PicoSCARA reference mechanism. Millimetres and radians except labelled SI outputs."""

from __future__ import annotations

import csv
import json
import math
import re
import struct
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from .cad_sheets import drawing, fabrication, openscad

TARGETS = {"pick": (140, 40), "place": (100, 130)}
MOUNT = [(x, y) for x in (-10, 10) for y in (-10, 10)]


@dataclass(frozen=True)
class Design:
    l1: float
    l2: float
    payload_g: float

    @classmethod
    def parse(cls, spec: dict) -> Design:
        if not isinstance(spec, dict) or set(spec) != {
            "name",
            "cube_mm",
            "link1_mm",
            "link2_mm",
            "payload_g",
        }:
            raise ValueError("Expected the five PicoSCARA fields")

        def scalar(key, low, high):
            n = spec.get(key)
            if type(n) not in (float, int) or not low <= n <= high:
                raise ValueError(f"{key} must be between {low} and {high}")
            return float(n)

        if spec.get("name") != "PicoSCARA":
            raise ValueError("Unknown mechanism")
        scalar("cube_mm", 20, 20)
        return cls(
            scalar("link1_mm", 110, 130),
            scalar("link2_mm", 90, 110),
            scalar("payload_g", 1, 20),
        )

    def inverse(self, x, y):
        """Positive elbow branch of 2R planar IK with independent reach check."""
        a, b = self.l1, self.l2
        c = (x * x + y * y - a * a - b * b) / (2 * a * b)
        if abs(c) > 1:
            raise ValueError("Unreachable XY target")
        q2 = math.acos(c)
        q1 = math.atan2(y, x) - math.atan2(b * math.sin(q2), a + b * c)
        if not (-2.60 <= q1 <= 2.60 and 0.15 <= q2 <= 2.75):
            raise ValueError("Rotary limit exceeded")
        return q1, q2

    def clearance(self, elbow):
        """Conservative radial separation of descending tool from fixed structures."""
        # Wrist to finite upper-arm capsule in link-1 coordinates.
        x = self.l1 + self.l2 * math.cos(elbow)
        y = self.l2 * math.sin(elbow)
        link = math.hypot(x - max(0, min(x, self.l1)), y) - 20 - 18
        # Whole tool bounded by 30 mm disc. Foot corners within sqrt(2) * 40.
        foot = math.hypot(x, y) - math.sqrt(2) * 40 - 30
        return min(link, foot)


def loads(d: Design, mass_g: dict) -> dict:
    """First-order component sizing. All masses include their local hardware allowance."""
    a, b = d.l1 / 1000, d.l2 / 1000
    m1, m2 = (mass_g[p] / 1000 + 0.010 for p in ("upper", "forearm"))
    rotary = 0.080
    hand = (2 * mass_g["finger"] + d.payload_g) / 1000 + 0.070
    wrist = hand + 0.100
    # Straight reach with point masses placed at the far ends, yaw acceleration 2 rad/s².
    # For shoulder inertia include elbow acceleration and vice versa (both axes accelerate).
    # Bounded speed 1 rad/s per joint. Add velocity cross-coupling and 0.015 Nm drag.
    distal = m2 + wrist
    i11 = (m1 + rotary) * a * a + distal * (a + b) ** 2
    i12, i22 = distal * b * (a + b), distal * b * b
    yaw = [
        2 * (i11 + i12) + 3 * distal * a * b + 0.015,
        2 * (i12 + i22) + distal * a * b + 0.015,
    ]
    moments = [9.81 * ((m1 + rotary) * a + distal * (a + b)), 9.81 * distal * b]
    # Flexure of the two links, replacing both with one narrow beam, no joint compliance.
    # Use 24 mm effective width below the net section and 9.8 mm minimum thickness.
    inertia = 24 * 9.8**3 / 12
    sigma = 1000 * moments[0] * 4.9 / inertia
    stiffness = 1000 * moments[0] * (d.l1 + d.l2) ** 2 / (3 * inertia)
    flex = stiffness / 10000
    lift = 2 * hand * (9.81 + 0.5)
    pinch = 2 * (d.payload_g / 1000) * (9.81 + 0.5) / (2 * 0.30)
    gates = {
        "yaw_Nm": max(yaw) <= 0.30,
        "lift_N": lift <= 8,
        "pinch_per_finger_N": pinch <= 2,
        "bending_MPa": sigma <= 5,
        "tip_proxy_mm": flex <= 1,
    }
    if not all(gates.values()):
        raise ValueError(f"Preliminary concept screen failed {gates}")
    return {
        "screen_only": gates,
        "gravity_moments_Nm": [round(v, 5) for v in moments],
        "yaw_required_Nm": [round(v, 5) for v in yaw],
        "lift_required_N": round(lift, 4),
        "pinch_per_finger_N": round(pinch, 4),
        "bending_MPa": round(sigma, 4),
        "tip_proxy_mm": round(flex, 4),
        "frame_power_budget_W": 48,
        "floor_margin_after_proxy_mm": round(2 - flex, 4),
        "required_effective_E_MPa": 10000,
        "fit_print_proxy_at_1800_MPa_mm": round(stiffness / 1800, 4),
        "physical_fit": "HOLD until stiffness, deflection, friction, stop behaviour and tolerances are measured",
    }


def mesh_check(path: Path, dims: list, volume: float) -> int:
    """Check binary STL bounds, winding, edge pairing and volume against independent data."""
    data = path.read_bytes()
    n = int.from_bytes(data[80:84], "little")
    if not n or len(data) != 84 + 50 * n:
        raise ValueError("Invalid binary STL")
    edges, xyz = Counter(), set()
    vol6 = 0.0
    for tri in struct.iter_unpack("<12fH", data[84:]):
        if not all(map(math.isfinite, tri[:12])):
            raise ValueError("Nonfinite mesh")
        a, b, c = tri[3:6], tri[6:9], tri[9:12]
        if len({a, b, c}) < 3:
            raise ValueError("Degenerate triangle")
        edges.update(((a, b), (b, c), (c, a)))
        xyz.update((a, b, c))
        vol6 += sum(
            a[i] * (b[j % 3] * c[k % 3] - c[j % 3] * b[k % 3])
            for i, j, k in ((0, 1, 2), (1, 2, 3), (2, 3, 4))
        )
    if any(count != 1 or edges[v, u] != 1 for (u, v), count in edges.items()):
        raise ValueError("Mesh edge pairing failed")
    extents = [max(axis) - min(axis) for axis in zip(*xyz)]
    if any(abs(v - w) > 0.06 for v, w in zip(extents, dims)) or not math.isclose(
        vol6 / 6, volume, rel_tol=0.005
    ):
        raise ValueError("STL dimensions or signed volume mismatch")
    return n


def _geometry(cq, d):
    def block(x, y, z):
        return cq.Workplane("XY").box(x, y, z, centered=(True, True, False))

    def cylinder(r, z):
        return cq.Workplane("XY").circle(r).extrude(z)

    def bores(wp, points, diameter=3.6):
        return (
            wp.faces(">Z")
            .workplane(centerOption="ProjectedOrigin")
            .pushPoints(points)
            .hole(diameter)
        )

    def arm(length):
        # Tangent semicircles at the two joint datums. All hole centres in local XY.
        w = (
            cq.Workplane("XY")
            .moveTo(0, -20)
            .lineTo(length, -20)
            .threePointArc((length + 20, 0), (length, 20))
            .lineTo(0, 20)
            .threePointArc((-20, 0), (0, -20))
            .close()
            .extrude(10)
        )
        return bores(w, MOUNT + [(x + length, y) for x, y in MOUNT])

    anchored = bores(
        block(80, 80, 8), [(x, y) for x in (-32, 32) for y in (-32, 32)], 5.6
    )
    # Keep the same exact profiles in cad_sheets.openscad.
    parts = {
        "foot": (bores(anchored, MOUNT), [80, 80, 8]),
        "column": (bores(cylinder(24, 65), MOUNT), [48, 48, 65]),
        "upper": (arm(d.l1), [d.l1 + 40, 40, 10]),
        "forearm": (arm(d.l2), [d.l2 + 40, 40, 10]),
        "finger": (bores(block(16, 6, 24), [(-4, 0), (4, 0)], 2.4), [16, 6, 24]),
    }
    # Purchased/component interface envelopes only. Never send these solids to a slicer.
    modules = {
        "rotary": cylinder(18, 32),
        "lift": cylinder(18, 61),
        "extension": cylinder(6, 44),
        "gripper": block(28, 52, 16),
    }
    return {key: wp.val() for key, (wp, _) in parts.items()} | {
        key: wp.val() for key, wp in modules.items()
    }, {key: dims for key, (_, dims) in parts.items()}


def _arrange(solids, d, pose):
    q1, q2 = pose
    h = q1 + q2
    ex, ey = d.l1 * math.cos(q1), d.l1 * math.sin(q1)
    x, y = ex + d.l2 * math.cos(h), ey + d.l2 * math.sin(h)
    objects = {}

    def add(key, part, angle, point):
        objects[key] = (
            solids[part]
            .rotate((0, 0, 0), (0, 0, 1), math.degrees(angle))
            .translate(point)
        )

    add("foot", "foot", 0, (0, 0, 0))
    add("column", "column", 0, (0, 0, 8))
    add("shoulder", "rotary", 0, (0, 0, 73))
    add("upper", "upper", q1, (0, 0, 105))
    add("elbow", "rotary", q1, (ex, ey, 115))
    add("forearm", "forearm", h, (ex, ey, 147))
    add("lift", "lift", h, (x, y, 86))
    add("extension", "extension", h, (x, y, 42))
    add("gripper", "gripper", h, (x, y, 26))
    for s, name in ((-1, "left"), (1, "right")):
        add(name, "finger", h, (x - s * 19 * math.sin(h), y + s * 19 * math.cos(h), 2))
    return objects


def _clashes(objects):
    bounds = {key: s.BoundingBox() for key, s in objects.items()}
    for a, b in combinations(objects, 2):
        pa, pb = bounds[a], bounds[b]
        if (
            all(
                min(getattr(pa, k + "max"), getattr(pb, k + "max"))
                - max(getattr(pa, k + "min"), getattr(pb, k + "min"))
                > 1e-5
                for k in "xyz"
            )
            and objects[a].intersect(objects[b]).Volume() > 1e-5
        ):
            raise ValueError(f"Solid interference between {a} and {b}")


def _exchange(cq, shape, path, count):
    if not shape.isValid() or len(shape.Solids()) != count:
        raise ValueError("Invalid or missing B-rep solid")
    step = path.with_suffix(".step")
    shape.exportStep(str(step))
    # Normalise OpenCascade export timestamp to keep rebuilds comparable.
    text = re.sub(
        rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", b"2000-01-01T00:00:00", step.read_bytes()
    )
    step.write_bytes(text)
    check = cq.importers.importStep(str(step)).solids().vals()
    if (
        len(check) != count
        or not all(x.isValid() for x in check)
        or not math.isclose(
            sum(x.Volume() for x in check), shape.Volume(), rel_tol=1e-6
        )
    ):
        raise ValueError("STEP solid count, validity or volume mismatch")
    if not shape.exportStl(
        str(path.with_suffix(".stl")),
        tolerance=0.025,
        angularTolerance=0.08,
        relative=False,
        parallel=False,
    ):
        raise ValueError("STL export failed")


def build(spec: dict, out: Path) -> dict:
    """Build from validated fields into an empty mechanical directory."""
    d = Design.parse(spec)
    joints = {label: d.inverse(*xy) for label, xy in TARGETS.items()}
    qs = [pose[1] for pose in joints.values()]
    floor = min(d.clearance(min(qs) + i * (max(qs) - min(qs)) / 40) for i in range(41))
    if floor < 2:
        raise ValueError("Tool projection too close to pedestal or upper link")
    out = Path(out)
    if out.is_symlink() or (out.exists() and any(out.iterdir())):
        raise ValueError("Use an empty, non-linked output directory")
    import cadquery as cq

    full, dims = _geometry(cq, d)
    (out / "parts").mkdir(parents=True)
    designs = {}
    for key, extents in dims.items():
        shape, prefix = full[key], out / "parts" / key
        _exchange(cq, shape, prefix, 1)
        if max(extents[:2]) > 180 or extents[2] > 100:
            raise ValueError("Part exceeds available print volume")
        n = mesh_check(prefix.with_suffix(".stl"), extents, shape.Volume())
        designs[key] = {
            "dims_mm": extents,
            "triangles": n,
            "volume_mm3": round(shape.Volume(), 3),
            "mass_g": round(shape.Volume() * 0.00125, 3),
            "units": 2 if key == "finger" else 1,
        }
    for name, angles in joints.items():
        objects = _arrange(full, d, angles)
        _clashes(objects)
        if name == "pick":
            _exchange(
                cq,
                cq.Compound.makeCompound(list(objects.values())),
                out / "assembly",
                len(objects),
            )

    # Independent nominal edge-ligament checks, with 0.2 mm profile uncertainty.
    wall = min(20 - math.sqrt(200) - 1.8, 3 - 1.2, 40 - 32 - 2.8) - 0.2
    if wall < 1.2:
        raise ValueError("Less than three assumed 0.4 mm extrusion tracks remain")
    summary = {
        "cadquery": cq.__version__,
        "scope": "digital mechanism and purchased envelopes",
        "parts": designs,
        "assembly_solids": len(objects),
        "exact_interference_poses": list(joints),
        "mounting_ligament_mm": round(wall, 3),
        "sampled_clearance_lower_bound_mm": round(floor, 3),
        "xy_targets_mm": TARGETS,
        "angles_rad": joints,
        "payload_g": d.payload_g,
        "loads": loads(d, {key: p["mass_g"] for key, p in designs.items()}),
        "estimated_usd": _bom(out, designs, d),
        "fabrication_authorized": False,
    }
    (out / "drawing.svg").write_text(drawing(d), encoding="utf-8")
    (out / "FABRICATION.md").write_text(fabrication(d, summary), encoding="utf-8")
    (out / "PicoSCARA.scad").write_text(openscad(d), encoding="utf-8")
    (out / "assessment.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return json.loads((out / "assessment.json").read_text(encoding="utf-8"))


def _bom(out, designs, d):
    rows = [
        (
            part,
            data["units"],
            round(data["mass_g"] * 0.035, 2),
            f"{part}.step • dense material target 1.25 g/cm³",
            "make",
        )
        for part, data in designs.items()
    ]
    rows.extend(
        [
            (
                "J1-J2",
                2,
                95,
                "Geared yaw + load bearing, Ø36 × 32, 4× M3 square pitch 20 both faces, ≥300° and ≥0.30 Nm",
                "qualify",
            ),
            (
                "Z",
                1,
                105,
                "Guided 40 mm travel, Ø36 × 61, 4× M3 pitch 20, captive brake, 8 N, keyed Ø12 rod",
                "qualify",
            ),
            (
                "G",
                1,
                85,
                "Parallel 32 mm aperture, 28 × 52 × 16, 2 N per finger, keyed Ø12 interface",
                "qualify",
            ),
            (
                "DRV",
                4,
                46,
                "Closed-loop CANopen drive matched to axis, 12 V ≤1 A per axis including brake",
                "qualify",
            ),
            (
                "CAM",
                1,
                160,
                "Overhead registered RGB-D camera, fixture, target and calibrated 200 × 200 mm field",
                "qualify",
            ),
            (
                "PCB",
                1,
                12,
                "30 × 30 × 1.6 mm monitor board with two 8-way headers and matching harness",
                "qualify",
            ),
            (
                "CUBE",
                1,
                4,
                f"20 mm block, mass {d.payload_g:g} g and matte orange upper face for tabletop test",
                "qualify",
            ),
            (
                "FB",
                4,
                18,
                "Independent 0–5 V displacement transducer with 10–90% mapped range",
                "qualify",
            ),
            ("CTRL", 1, 28, "Arduino Uno R3 passive monitor", "buy"),
            ("USB", 1, 35, "Isolated 5 V monitor supply and USB interface", "qualify"),
            (
                "CAN",
                1,
                80,
                "Isolated USB to CAN gateway and terminated harness",
                "qualify",
            ),
            (
                "PS",
                1,
                55,
                "Protected 12 V DC, 6 A limited supply for motion system",
                "qualify",
            ),
            (
                "BOLT",
                16,
                0.18,
                "M3 clearance fasteners for four 4-hole interfaces above shoulder",
                "qualify",
            ),
            (
                "POST",
                4,
                0.75,
                "M3 through studs from fixture through foot and column to shoulder",
                "qualify",
            ),
            ("FIX", 4, 0.65, "M5 deck anchors at 64 square pitch", "qualify"),
            (
                "PIN",
                4,
                0.45,
                "Ø2 locating pins and qualified finger retention kit",
                "qualify",
            ),
            (
                "CELL",
                1,
                0,
                "Site guarding, safety controller, stop chain, protected switching, approved fixture and host",
                "site quote required",
            ),
        ]
    )
    with (out / "bill-of-materials.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "item",
                "quantity",
                "planning_unit_USD",
                "subtotal_USD",
                "requirement",
                "source",
                "received",
                "lot_reference",
            ]
        )
        for part, qty, price, requirement, source in rows:
            writer.writerow(
                [
                    part,
                    qty,
                    f"{price:.2f}",
                    f"{price * qty:.2f}",
                    requirement,
                    source,
                    0,
                    "",
                ]
            )
    return round(sum(q * p for _, q, p, _, _ in rows), 2)
