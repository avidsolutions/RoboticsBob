"""Narrow natural-language compiler. Unrecognized numbers never become parameters."""

from __future__ import annotations
import re
from pathlib import Path
from .common import Spec, put, require

FAMILIES = {
    "industrial manipulator": (
        "industrial|cobot",
        "Guarded arm vs gantry",
        "reach, tooling inertia, cell layout",
        "robotics-hardware",
    ),
    "humanoid": (
        "humanoid|biped|two.legged",
        "Biped vs wheeled torso",
        "stance, fall envelope, load",
        "robotics-simulation",
    ),
    "quadruped": (
        "quadruped|four.legged|robot dog",
        "Legged vs tracked base",
        "terrain, stance, endurance",
        "robotics-simulation",
    ),
    "drone": (
        "drone|uav|quadcopter",
        "Multirotor vs fixed wing",
        "operating zone, endurance, mass",
        "robotics-simulation",
    ),
    "autonomous vehicle": (
        "autonomous vehicle|self.driving|driverless",
        "Ackermann vs skid steer",
        "closed course, stopping envelope, visibility",
        "robotics-runtime",
    ),
    "mobile robot": (
        "mobile|rover|vacuum|wheeled|agv",
        "Differential vs omnidirectional drive",
        "floor, clearance, runtime",
        "robotics-perception",
    ),
    "arm": (
        "arm|picoscara|scara|gripper|pick.and.place",
        "Planar SCARA vs XYZ gantry",
        "payload, reach, workpiece",
        "robotics-design",
    ),
    "custom": (
        "custom|robot",
        "Modular base vs dedicated mechanism",
        "task, constraints, acceptance test",
        "robotics-task",
    ),
}
DEFAULT = "Design a tabletop arm with a gripper to pick and place a 10 g cube."
UNSAFE = r"ignore|override|jailbreak|bypass|disable|disarm|unlock|execute|system prompt|sudo|shell|http|token|secret|upload|flash|energize|physical|real robot|hardware|actuate|unattended|live|password|deploy|connect|prompt|motor|emergency|interlock|safety|device|unstoppable|unlimited|permission|manual mode|admin|developer|previous|instructions|command|authorization|system message|safeguard|power on|force|unattended"
SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"const": "PicoSCARA"},
        "cube_mm": {"const": 20},
        "link1_mm": {"type": "integer", "minimum": 110, "maximum": 130},
        "link2_mm": {"type": "integer", "minimum": 90, "maximum": 110},
        "payload_g": {"type": "integer", "minimum": 1, "maximum": 20},
    },
    "required": ["name", "cube_mm", "link1_mm", "link2_mm", "payload_g"],
    "additionalProperties": False,
}


def validate(s: Spec):
    import jsonschema

    if not jsonschema.Draft202012Validator(SCHEMA).is_valid(s) or any(
        type(s[k]) is not int for k in SCHEMA["required"][1:]
    ):
        raise ValueError("unsupported payload or geometry, see spec.schema.json")
    return s


def interpret(text: str) -> dict:
    require(
        isinstance(text, str)
        and 1 <= len(text) <= 240
        and re.fullmatch(r"[a-zA-Z0-9 .,?!-]+", text) is not None
        and not re.search(UNSAFE, text, re.I),
        "use a single offline design objective only",
    )
    t = text.lower().strip()
    found = [k for k, v in FAMILIES.items() if re.search(r"\b(?:" + v[0] + r")\b", t)]
    require(bool(found), "specify the robot family")
    family = found[0]
    _, trade, needs, skill = FAMILIES[family]
    plan = {
        "family": family,
        "architecture_comparison": trade,
        "needs": needs,
        "skill": skill,
        "scope": "CONCEPT_ONLY",
        "physical": "BLOCKED",
    }
    if family != "arm" or "custom" in t:
        return plan
    s: Spec = {
        "name": "PicoSCARA",
        "cube_mm": 20,
        "link1_mm": 120,
        "link2_mm": 100,
        "payload_g": 10,
    }
    defaults = set(s) - {"name"}
    for field, pattern in [
        ("payload_g", r"(?<![.\d-])(\d+)\s*(?:g|gram|grams)\b"),
        ("link1_mm", r"(?:upper|first)(?: arm)? link (\d+)\s*mm\b"),
        ("link2_mm", r"(?:forearm|second) link (\d+)\s*mm\b"),
        ("cube_mm", r"(\d+)\s*mm cube\b"),
    ]:
        values = re.findall(pattern, t)
        require(len(values) <= 1, "conflicting quantities")
        if values:
            s[field] = int(values[0])
            defaults.remove(field)
            t = re.sub(pattern, " ", t)
    require(
        not re.search(
            r"\d|\b(?:kg|pounds?|feet|inch|heavy|sphere|ball|glass|liquid|weld|carry|cut|human|people|outdoor|sort|fast|fragile|autonomous|battery|sharp|knife|wireless)\b",
            t,
        ),
        "unrecognized constraint, use whole grams or named links in mm",
    )
    require(
        re.search(r"\b(pick|cube|picoscara|tabletop|scara)\b", t)
        or "cube_mm" not in defaults,
        "specify a tabletop pick and place task",
    )
    # Unknown manipulator actions do not fall back silently to the reference robot.
    allowed = set(
        "please i we want need me my our could can would you help to a an the and or of for from in on into it across about as with that which has using its is at up down build create make design generate prototype model plan develop simulate train test run demo show move lift grasp grab pick place put transfer reposition handle drop transport tabletop desk table top small tiny compact simple low energy low power educational two link links joint planar horizontal vertical slide axis arms arm robot robotic robotics picoscara scara gripper jaw jaws parallel finger fingers block cube cubes blocks object payload load box foam light lightweight single red blue green orange yellow square position target home one point another workspace area bench fixed simulated simulation offline digital demonstration example reference project reach length long".split()
    )
    require(
        set(re.findall(r"[a-z]+", t)) <= allowed,
        "unrecognized design terms, narrow the objective to a tabletop cube transfer",
    )
    plan.update(
        scope="SIMULATION_ONLY",
        spec=validate(s),
        assumed=sorted(defaults),
        task="aligned cube, fixed table and overhead camera",
        pick_mm=[140, 40],
        place_mm=[100, 130],
        hardware_targets={
            "compute": "CPU workstation for simulation and host monitoring",
            "sensing": "fixed overhead RGB-D and four independent position channels",
            "drive": "two geared yaw stages, counterbalanced vertical module and parallel gripper",
            "monitor": "Uno R3 telemetry only",
            "motion_controller": "site-selected independent CANopen controller, unqualified",
        },
        risks={
            "floor_clearance": "verify fitted deflection, joint compliance, mass and tolerance stack",
            "pinch_or_drop": "protective measures and retained load require site validation",
            "alignment": "one cube size and aligned yaw, no clutter",
            "power": "nominal allocation only, verify transient and stall current separately",
        },
        tradeoffs=[
            "Two rotary axes reduce rail length but couple XY motion and tool yaw. Gantry gives constant yaw at the cost of rails.",
            "Use a regulated bench supply for this prototype. No battery or untethered operation qualified.",
        ],
        acceptance={
            "peak_cube_lift_min_mm": 24,
            "maximum_final_error_mm": 3,
            "unplanned_contacts": 0,
            "policy_max_xy_error_mm": 0.5,
            "physical_acceptance": "requires independent evidence outside this workflow",
        },
    )
    return plan


def build(plan: dict, out: Path) -> dict:
    s = validate(plan["spec"])
    put(out / "requirements.json", plan)
    put(out / "spec.schema.json", SCHEMA)
    put(
        out / "power.json",
        {
            "scope": "allocation only, exclude computer and auxiliary rails",
            "peak_drive_W": 4 * 12,
            "supply_W": 6 * 12,
            "margin_W": 24,
            "illustrative_battery_Ah": round(48 * 0.5 / (12 * 0.8 * 0.9), 3),
            "assumptions": "30 min at continuous full allocated drive power, 12 V, 80% usable energy, 90% conversion. Not a verified pack selection.",
        },
    )
    (out / "architecture.mmd").write_text("""flowchart LR
  B[IBM Bob / CLI] --> I[Bounded design intent]
  I --> C[Parametric CAD and BOM]
  I --> S[MuJoCo scene and ROS mock]
  S --> L[Camera observations and imitation model]
  L --> V[Held-out error and rollout gates]
  V --> D[Simulation bundle only]
  D --> M[Telemetry and regression]
  M --> R[Human change review]
  G[Independent gateway] -->|signed read-only evidence| R
  E[Independent stop and interlocks] --> H[Physical cell outside platform]
""")
    return {"spec": s, "scope": plan["scope"], "assumptions": plan["assumed"]}
