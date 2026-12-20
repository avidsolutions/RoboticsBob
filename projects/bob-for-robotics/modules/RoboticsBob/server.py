"""Optional local MCP server. Stdio only, with no file arguments or outbound calls."""

import json
import sys

from partner import LIMIT, META, ROUTES, evaluate, parse

VERSION = "2025-06-18"
TOOLS = {META["id"] + "_" + k.replace("-", "_"): k for k in ROUTES}


def listing(name, route):
    row = ROUTES[route]
    return dict(
        name=name,
        description=f"{row['goal']}. {row['inputs']}. See examples/{route}.json.",
        inputSchema={
            "type": "object",
            "properties": {"data": {"type": "object", "description": row["inputs"]}},
            "required": ["data"],
            "additionalProperties": False,
        },
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "openWorldHint": False,
        },
    )


class Session:
    def __init__(self):
        self.state = "new"

    def reply(self, req):
        result: dict
        valid = type(req) is dict and type(req.get("id")) in (str, int)
        base = {"jsonrpc": "2.0", "id": req["id"] if valid else None}

        def error(code, msg):
            return dict(base, error=dict(code=code, message=msg))

        if (
            type(req) is not dict
            or req.get("jsonrpc") != "2.0"
            or type(req.get("method")) is not str
        ):
            return error(-32600, "Invalid request")
        method = req["method"]
        params = req.get("params", {})
        if "id" not in req:
            if method == "notifications/initialized" and self.state == "starting":
                self.state = "ready"
            return None
        if not valid:
            return error(-32600, "Invalid request ID")
        if type(params) is not dict:
            return error(-32602, "Expected named parameters")
        if method == "ping":
            result = {}
        elif method == "initialize" and self.state == "new":
            if type(params.get("protocolVersion")) is not str:
                return error(-32602, "Missing protocol version")
            result = dict(
                protocolVersion=VERSION,
                capabilities={"tools": {"listChanged": False}},
                serverInfo=dict(name=META["id"], version=META["version"]),
            )
            self.state = "starting"
        elif self.state != "ready":
            return error(-32002, "Initialize this session first")
        elif method == "tools/list":
            result = {"tools": [listing(name, route) for name, route in TOOLS.items()]}
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments")
            if (
                type(name) is not str
                or name not in TOOLS
                or type(args) is not dict
                or set(args) != {"data"}
                or type(args["data"]) is not dict
            ):
                return error(-32602, "Choose a listed tool with one data object")
            try:
                packet = evaluate(TOOLS[name], args["data"])
                result = {
                    "content": [{"type": "text", "text": json.dumps(packet)}],
                    "structuredContent": packet,
                    "isError": False,
                }
            except (ValueError, RuntimeError, OSError, RecursionError):
                result = {
                    "content": [
                        {
                            "type": "text",
                            "text": "Invalid input. Check GUIDE.md and the route example.",
                        }
                    ],
                    "isError": True,
                }
        else:
            return error(-32601, "Method unavailable")
        return dict(base, result=result)


def serve(session=None):
    if session is None:
        session = Session()
    while raw := sys.stdin.buffer.readline(LIMIT + 1):
        if len(raw) > LIMIT:
            while raw and not raw.endswith(b"\n"):
                raw = sys.stdin.buffer.readline(LIMIT + 1)
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Request too large"},
            }
        else:
            try:
                response = session.reply(parse(raw))
            except (ValueError, RecursionError):
                response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Invalid JSON"},
                }
        if response is not None:
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    serve()
