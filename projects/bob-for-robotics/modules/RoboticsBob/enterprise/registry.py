"""Shared outcome contract for 25 business processes. A motion result never closes a case."""

from __future__ import annotations

import operator
from dataclasses import dataclass
from pathlib import Path

from rb.common import canonical, number, read, require, sha

from .core import ALIAS, Mission, Robot, allocate

ROOT = Path(__file__).resolve().parent
OPS = {"<=": operator.le, ">=": operator.ge, "==": operator.eq}


def profiles():
    rows = read(ROOT / "opportunities.json")
    require(
        len(rows) == 25
        and sorted(r["number"] for r in rows) == list(range(1, 26))
        and len({r["id"] for r in rows}) == 25,
        "invalid opportunity inventory",
    )
    return {r["id"]: r for r in rows}


def lookup(case):
    table = profiles()
    require(type(case) == str and case in table, "unknown opportunity")
    return table[case]


@dataclass(frozen=True)
class ProfileAdapter:
    """Two incompatible local telemetry shapes, normalized before eligibility checking."""

    style: str
    packets: list

    def discover(self):
        require(
            self.style in ("mobile-v1", "cell-v1") and type(self.packets) == list,
            "unregistered adapter",
        )
        robots = []
        for r in self.packets:
            if self.style == "mobile-v1":
                require(
                    set(r)
                    == {
                        "id",
                        "tasks",
                        "area",
                        "capacity_kg",
                        "charge_wh",
                        "min_wh",
                        "linked",
                        "seen_s",
                    }
                    and type(r["linked"]) == bool,
                    "mobile profile",
                )
                require(
                    type(r["tasks"]) == list
                    and len(r["tasks"]) > 0
                    and all(type(s) == str and ALIAS.fullmatch(s) for s in r["tasks"]),
                    "invalid tasks",
                )
                kg = number(r["capacity_kg"], 0, 1e5)
                unit = Robot(
                    r["id"],
                    self.style,
                    frozenset(r["tasks"]),
                    r["area"],
                    int(kg * 1000),
                    r["charge_wh"],
                    r["min_wh"],
                    "ready" if r["linked"] else "offline",
                    r["seen_s"],
                )
            elif self.style == "cell-v1":
                require(
                    set(r)
                    == {
                        "unit",
                        "program",
                        "station",
                        "rating_g",
                        "budget",
                        "health",
                        "ts",
                    }
                    and type(r["budget"]) == list
                    and len(r["budget"]) == 2
                    and type(r["health"]) == int,
                    "cell profile",
                )
                require(
                    type(r["program"]) == str and ALIAS.fullmatch(r["program"]),
                    "invalid program",
                )
                unit = Robot(
                    r["unit"],
                    self.style,
                    frozenset([r["program"]]),
                    r["station"],
                    r["rating_g"],
                    *r["budget"],
                    "ready" if r["health"] == 1 else "inhibited",
                    r["ts"],
                )
            else:
                raise ValueError("unregistered adapter")
            robots.append(unit)
        return tuple(robots)


def proposal(profile, offline=False):
    cap = profile["skill"]
    mission = Mission(
        profile["id"], cap, "test-cell", profile["fixture_payload_g"], 12, 190
    )
    mobile = ProfileAdapter(
        "mobile-v1",
        [
            {
                "id": "test-M",
                "tasks": [cap],
                "area": "test-cell",
                "capacity_kg": 100,
                "charge_wh": 50,
                "min_wh": 15,
                "linked": not offline,
                "seen_s": 100,
            }
        ],
    )
    cell = ProfileAdapter(
        "cell-v1",
        [
            {
                "unit": "test-C",
                "program": cap,
                "station": "test-cell",
                "rating_g": 100000,
                "budget": [40, 12],
                "health": 1,
                "ts": 100,
            }
        ],
    )
    return allocate(mission, [mobile, cell], 100)


def verify_evidence(profile, packet, *, assignment):
    """Strict replay contract. Independent system receipt plus case-specific quality gate."""
    keys = {
        "case",
        "record",
        "mission",
        "completed",
        "object",
        "readback",
        "actor",
        "checker",
        "sequence",
        "inspected",
        "ack",
        "unit",
        "value",
        "defect",
        "review",
    }
    require(type(packet) == dict and set(packet) == keys, "unknown or missing evidence")
    for key in ("case", "record", "mission", "object", "readback", "actor", "checker"):
        require(
            type(packet[key]) == str and ALIAS.fullmatch(packet[key]),
            "invalid trace reference",
        )
    require(
        packet["case"] == profile["id"] and packet["unit"] == profile["gate"]["unit"],
        "wrong case or units",
    )
    for key in ("completed", "ack", "defect", "review"):
        require(type(packet[key]) == bool, "invalid status")
    require(
        all(
            type(packet[k]) == int and 0 <= packet[k] <= 10**10
            for k in ("sequence", "inspected")
        ),
        "invalid times",
    )
    g = profile["gate"]
    x = number(packet["value"], 0, 1e12)
    require(
        set(assignment) == {"case", "object", "mission", "actor", "checker", "record"},
        "incomplete assignment",
    )
    conditions = {
        "assignment mismatch": all(assignment[k] == packet[k] for k in assignment),
        "task incomplete": packet["completed"],
        "wrong asset": packet["object"] == packet["readback"],
        "stale evidence": 0 < packet["inspected"] - packet["sequence"] <= 300,
        "self verification": packet["checker"] != packet["actor"],
        "missing acknowledgment": packet["ack"],
        "review pending": packet["review"],
        "defect unresolved": not packet["defect"],
        "quality gate": OPS[g["op"]](x, g["limit"]),
    }
    issues = [k for k, v in conditions.items() if not v]
    return {
        "case": profile["id"],
        "status": "HOLD" if issues else "VERIFIED_SIMULATION",
        "record": packet["record"],
        "issues": issues,
        "route": profile["system"],
        "next": profile["recovery"] if issues else "retain evidence",
        "evidence_sha256": sha(canonical(packet)),
        "physical_authorized": False,
    }


def scenarios():
    runs = []
    traces = []
    for key, p in profiles().items():
        normal, backup = proposal(p), proposal(p, True)
        require(normal["robot"] != backup["robot"], "reassignment failed")
        g = p["gate"]
        good = {
            "case": key,
            "record": "receipt-" + key,
            "mission": "job-" + key,
            "completed": True,
            "object": "item-" + key,
            "readback": "item-" + key,
            "actor": backup["robot"],
            "checker": "qa",
            "sequence": 100,
            "inspected": 101,
            "ack": True,
            "unit": g["unit"],
            "value": g["pass"],
            "defect": False,
            "review": True,
        }
        assignment = {
            k: good[k]
            for k in ("case", "object", "mission", "actor", "checker", "record")
        }
        for variant, change in {
            "nominal": {},
            "quality": {"value": g["fail"]},
            "stale": {"inspected": 99},
            "identity": {"readback": "other"},
            "outage": {"ack": False},
            "independence": {"checker": backup["robot"]},
            "authorization": {"review": False},
            "defect": {"defect": True},
            "incomplete": {"completed": False},
        }.items():
            result = verify_evidence(p, {**good, **change}, assignment=assignment)
            expected = "VERIFIED_SIMULATION" if not change else "HOLD"
            require(result["status"] == expected, "outcome rule failure " + key)
            runs.append(
                {
                    "case": key,
                    "packet": {**good, **change},
                    "assignment": assignment,
                    "variant": variant,
                    "expected": expected,
                    "actual": result["status"],
                    "status": "PASS",
                    "evidence": result,
                }
            )
        traces.append(
            {
                "actor": "qa",
                "kind": "contract_review",
                "subject": key,
                "data": {
                    "primary": normal["robot"],
                    "replacement": backup["robot"],
                    "gate": g,
                    "checks": 9,
                },
            }
        )
    return runs, traces
