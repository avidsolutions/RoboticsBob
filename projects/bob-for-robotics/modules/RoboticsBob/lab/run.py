"""Check both local interfaces and replay behavior in an isolated copy of the lab."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 512 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(
        data, separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode()


def stage(folder, name):
    # Select the demonstration files only. Never copy user reports or private inputs.
    src = ROOT / name
    if src.resolve(strict=True) != src or not src.is_file():
        raise ValueError(f"Expected a regular packaged file at {name}")
    target = folder / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, target)
    return target


class PartnerLab(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="partner-lab-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "demo"
        for name in (
            "engine.py",
            "partner.py",
            "server.py",
            "connect.py",
            "partner.json",
            "routes.json",
        ):
            stage(self.root, name)
        self.meta = json.loads((self.root / "partner.json").read_bytes())
        for asset in self.meta.get("lab_assets", []):
            if Path(asset).is_absolute() or ".." in Path(asset).parts:
                raise ValueError("Invalid lab asset")
            stage(self.root, asset)
        if self.meta["id"].lower() == "sqlbob":
            stage(self.root, "labs/fixture.sql")
        self.routes = [
            item["id"] for item in json.loads((self.root / "routes.json").read_bytes())
        ]
        if not self.routes or len(set(self.routes)) != len(self.routes):
            raise ValueError("The package needs distinct, nonempty routes.")
        self.cases = []
        for route in self.routes:
            if not re.fullmatch(r"[a-z][a-z0-9-]*", route):
                raise ValueError("Invalid route name")
            for suffix, status, code in (("", "REVIEW", 0), ("-hold", "HOLD", 2)):
                path = f"examples/{route}{suffix}.json"
                payload = json.loads(stage(self.root, path).read_bytes())
                self.cases.append((route, path, payload, status, code))

    def launch(self, *args, code=0, stdin=b""):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", *args],
            cwd=self.root,
            input=stdin,
            capture_output=True,
            check=False,
            timeout=20,
        )
        self.assertEqual(
            result.returncode, code, f"{args} returned {result.stderr[:300]!r}"
        )
        self.assertNotIn(b"Traceback", result.stderr)
        return result

    def cli(self, *args, **options):
        return self.launch("partner.py", *args, **options)

    def test_discovery_and_permissions(self):
        defaults = json.loads(stage(self.root, ".bob/mcp.json").read_bytes())
        expected = {
            "command": "python3",
            "args": ["-B", "server.py"],
            "disabled": True,
            "alwaysAllow": [],
        }
        self.assertTrue(
            canonical(defaults)
            == canonical({"mcpServers": {self.meta["id"]: expected}}),
            "Run the packaging check on a clean copy with only the disabled local MCP entry.",
        )
        for operation in ("list", "doctor"):
            lines = self.cli(operation).stdout.decode().splitlines()
            self.assertEqual([line.split()[0] for line in lines], self.routes)
        config = json.loads(self.launch("connect.py").stdout)["mcpServers"]
        self.assertEqual(set(config), {self.meta["id"]})
        server = config[self.meta["id"]]
        self.assertEqual(server["alwaysAllow"], [])
        self.assertEqual(server["command"], sys.executable)
        self.assertEqual(server["args"], ["-B", str(self.root / "server.py")])

    def test_cli_and_mcp(self):
        # Pipe one session, including malformed frames. Each request following an
        # error must still receive the correct response. Notifications are silent.
        frames, expected = [], []

        def request(method, params=None, error=None):
            rid = len(frames) + 1
            payload = {
                "jsonrpc": "2.0",
                "id": rid,
                "method": method,
                "params": params if params is not None else {},
            }
            frames.append(canonical(payload))
            expected.append((rid, error))
            return rid

        def call(name, args, error=None):
            return request("tools/call", {"name": name, "arguments": args}, error)

        def tool(route):
            return self.meta["id"] + "_" + route.replace("-", "_")

        first, _, data, _, _ = self.cases[0]
        name = tool(first)
        for raw, code in (
            (b"{", -32700),
            (b'{"id":1,"id":2}', -32700),
            (b" " * (LIMIT + 10), -32600),
            (b"[]", -32600),
        ):
            frames.append(raw)
            expected.append((None, code))
        request("tools/list", error=-32002)
        request("initialize", error=-32602)
        init = request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "local-lab", "version": "1"},
            },
        )
        call(name, {"data": data}, -32002)
        frames.append(
            canonical({"jsonrpc": "2.0", "method": "notifications/initialized"})
        )
        request("ping")
        listing = request("tools/list")
        request("tools/write", error=-32601)
        request("tools/call", [], -32602)
        call("missing", {"data": data}, -32602)
        for args in (
            {},
            {"file": "../input.json"},
            {"data": []},
            {"data": data, "save": True},
        ):
            call(name, args, -32602)
        bad = call(name, {"data": {}})
        packets = {}
        for route, path, payload, status, code in self.cases:
            packet = json.loads(self.cli(route, path, code=code).stdout)
            self.assertEqual(packet["partner"], self.meta["id"])
            self.assertEqual(packet["version"], self.meta["version"])
            self.assertEqual(packet["route"], route)
            self.assertEqual(packet["result"]["status"], status)
            self.assertTrue(packet["result"]["summary"] and packet["result"]["next"])
            self.assertEqual(packet["input_sha256"], digest(canonical(payload)))
            self.assertEqual(
                packet["engine_sha256"], digest((self.root / "engine.py").read_bytes())
            )
            packets[call(tool(route), {"data": payload})] = packet

        proc = self.launch("server.py", stdin=b"\n".join(frames) + b"\n")
        responses = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(len(responses), len(expected))
        answers = {}
        for (rid, error), reply in zip(expected, responses):
            self.assertEqual(reply["jsonrpc"], "2.0")
            self.assertEqual(reply["id"], rid)
            if error is not None:
                self.assertEqual(reply["error"]["code"], error, reply)
                self.assertNotIn("result", reply)
            else:
                self.assertNotIn("error", reply)
                answers[rid] = reply["result"]
        self.assertEqual(answers[init]["protocolVersion"], "2025-06-18")
        self.assertEqual(answers[init]["serverInfo"]["name"], self.meta["id"])
        tools = answers[listing]["tools"]
        self.assertCountEqual(
            [row["name"] for row in tools], [tool(r) for r in self.routes]
        )
        for row in tools:
            hints, schema = row["annotations"], row["inputSchema"]
            self.assertIs(hints["readOnlyHint"], True)
            self.assertIs(hints["destructiveHint"], False)
            self.assertIs(hints["openWorldHint"], False)
            self.assertEqual(schema["required"], ["data"])
            self.assertEqual(set(schema["properties"]), {"data"})
            self.assertIs(schema["additionalProperties"], False)
        self.assertIs(answers[bad]["isError"], True)
        self.assertNotIn("structuredContent", answers[bad])
        for rid, packet in packets.items():
            self.assertIs(answers[rid]["isError"], False)
            self.assertEqual(answers[rid]["structuredContent"], packet)
            self.assertEqual(json.loads(answers[rid]["content"][0]["text"]), packet)
        self.assertFalse((self.root / "reports").exists())
        print(
            f"{self.meta['id']} passed {len(packets)} CLI and MCP comparisons over {len(tools)} routes."
        )

    def test_invalid_inputs(self):
        route, filename, data, *_ = self.cases[0]
        self.cli("unknown-route", filename, code=2)
        self.cli(route, code=2)
        self.cli(route, filename, "--save", "--verify", filename, code=2)
        self.cli("doctor", "--save", code=2)
        for name in ("missing.json", "partner.py"):
            self.cli(route, name, code=1)
        raw = canonical(data)
        # Repeated keys and oversized trailing whitespace can hide a valid example.
        key = json.dumps(next(iter(data))).encode()
        for blob in (
            b"{",
            b"{}",
            b"[]",
            b"\xff",
            b'{"x":NaN}',
            b'{"x":1e400}',
            b"[" * 40 + b"]" * 40,
            b"{" + key + b":null," + raw[1:],
            raw + b" " * LIMIT,
        ):
            (self.root / "invalid.json").write_bytes(blob)
            result = self.cli(route, "invalid.json", "--save", code=1)
            self.assertIn(b"INPUT ERROR", result.stderr)
            self.assertFalse(result.stdout)
        outside = self.root.parent / "outside.json"
        outside.write_bytes(raw)
        self.cli(route, "../outside.json", code=1)
        self.assertFalse((self.root / "reports").exists())

    def test_link_permissions(self):
        route, filename, data, *_ = self.cases[0]
        outside = self.root.parent / "redirect"
        outside.mkdir()
        (outside / "example.json").write_bytes(canonical(data))
        link = self.root / "redirect.json"
        reports = self.root / "reports"
        try:
            link.symlink_to(outside / "example.json")
            reports.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable on this host.")
        try:
            self.cli(route, link.name, code=1)
            self.cli(route, filename, "--save", code=1)
            self.assertEqual(list(outside.iterdir()), [outside / "example.json"])
        finally:
            reports.unlink()

    def test_report_replay(self):
        route, path, *_ = self.cases[0]
        changed = self.cases[1][1]
        first = self.cli(route, path, "--save")
        report = f"reports/{digest(canonical(json.loads(first.stdout)))}.json"
        self.assertEqual(first.stderr.decode().strip(), report)
        file = self.root / report
        self.assertEqual(json.loads(file.read_bytes()), json.loads(first.stdout))
        original = file.stat().st_mtime_ns
        self.assertEqual(self.cli(route, path, "--save").stderr, first.stderr)
        self.assertEqual(file.stat().st_mtime_ns, original)
        self.assertEqual(self.cli(route, path, "--verify", report).stdout, first.stdout)
        stale = self.cli(route, changed, "--verify", report, code=3)
        self.assertIn(b"STALE", stale.stderr)
        self.assertEqual(json.loads(file.read_bytes()), json.loads(first.stdout))
        held = self.cli(route, changed, "--save", code=2)
        self.cli(route, changed, "--verify", held.stderr.decode().strip(), code=2)
        file.write_bytes(b"{}")
        self.cli(route, path, "--verify", report, code=3)
        conflict = self.cli(route, path, "--save", code=1)
        self.assertIn(b"conflict", conflict.stderr)
        self.assertEqual(file.read_bytes(), b"{}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
