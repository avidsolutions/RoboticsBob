"""Opt-in local MCP interface. Adds pure engineering calls to the existing lab."""

from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import server
from .requirements import SCHEMA, validate
from .sim import ik, plan
from .workflow import overview
from . import sim

READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}


def tool(name, desc, props):
    return dict(
        name="roboticsbob_" + name,
        description=desc,
        annotations=READ_ONLY,
        inputSchema=dict(
            type="object",
            properties=props,
            required=list(props),
            additionalProperties=False,
        ),
    )


TOOLS = [
    tool(
        "design",
        "Plan a digital robot concept. No files, tools, or hardware.",
        {"goal": {"type": "string", "minLength": 1, "maxLength": 240}},
    ),
    tool(
        "reach",
        "Compute a planar positive-elbow target in the simulated frame, metres.",
        {"spec": SCHEMA, "x": {"type": "number"}, "y": {"type": "number"}},
    ),
    tool(
        "sequence",
        "Preview the synthetic pickup sequence. This is not a dynamics run.",
        {"spec": SCHEMA},
    ),
]


def inspect(name, args):
    item = next(t for t in TOOLS if t["name"] == name)
    if type(args) is not dict or set(args) != set(item["inputSchema"]["required"]):
        raise ValueError("invalid parameters")
    if name == "roboticsbob_design":
        return overview(args["goal"])
    s = validate(args["spec"])
    if name == "roboticsbob_reach":
        return {
            "scope": "simulation kinematics only",
            "angles_rad": list(ik(s, args["x"], args["y"])),
        }
    seq = plan(s, sim.PICK, sim.PLACE)
    return {
        "scope": "nominal reference only",
        "sequence": [
            {"phase": r["phase"], "duration_ms": r["move_ms"] + r["dwell_ms"]}
            for r in seq
        ],
    }


class EngineeringSession(server.Session):
    def reply(self, req):
        if (
            isinstance(req, dict)
            and req.get("jsonrpc") == "2.0"
            and self.state == "ready"
            and type(req.get("id")) in (str, int)
            and req.get("method") == "tools/call"
        ):
            p = req.get("params")
            if type(p) is dict and p.get("name") in [t["name"] for t in TOOLS]:
                try:
                    if set(p) != {"name", "arguments"}:
                        raise ValueError()
                    packet = inspect(p["name"], p["arguments"])
                    result = {
                        "structuredContent": packet,
                        "isError": False,
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(packet, allow_nan=False),
                            }
                        ],
                    }
                except (ValueError, TypeError, OverflowError, KeyError, RecursionError):
                    result = {
                        "isError": True,
                        "content": [
                            {
                                "type": "text",
                                "text": "Unsupported or unsafe request. Supply a bounded design objective or a valid simulation specification.",
                            }
                        ],
                    }
                return {"jsonrpc": "2.0", "id": req["id"], "result": result}
        response = super().reply(req)
        if response and "result" in response and "tools" in response["result"]:
            response["result"]["tools"].extend(TOOLS)
        return response


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", action="store_true")
    if ap.parse_args().config:
        print(
            json.dumps(
                {
                    "mcpServers": {
                        "roboticsbob": {
                            "command": sys.executable,
                            "args": [
                                "-B",
                                str(
                                    Path(__file__).resolve().parents[1] / "bob_entry.py"
                                ),
                            ],
                            "alwaysAllow": [],
                            "disabled": True,
                        }
                    }
                },
                indent=2,
            )
        )
    else:
        server.serve(EngineeringSession())
