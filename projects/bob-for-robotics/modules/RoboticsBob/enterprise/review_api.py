"""Read-only loopback review surface for a single pinned offline simulation."""

import hmac
import json
import os
import re
import stat
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from jsonschema import Draft7Validator

from rb.common import canonical, read, require

from .core import PROFILES
from .suite import verify

SCHEMA = read(Path(__file__).with_name("orchestrate.openapi.json"))


def secret(path):
    require(not path.is_symlink(), "symlinked credential")
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        s = os.fstat(f.fileno())
        require(
            stat.S_ISREG(s.st_mode)
            and stat.S_IMODE(s.st_mode) in (0o400, 0o600)
            and s.st_uid == os.getuid()
            and s.st_nlink == 1
            and s.st_size <= 257,
            "private credential file required",
        )
        raw = f.read(258).removesuffix(b"\n")
    require(re.fullmatch(rb"[a-zA-Z0-9._~-]{32,256}", raw), "invalid review credential")
    return raw


class Snapshot:
    """Precompute immutable, minimal fields. No file or tool name is supplied over HTTP."""

    def __init__(self, out, revision, token):
        result = verify(out, revision)
        require(
            result["mode"] == "demo"
            and result["revision"] == revision
            and type(token) == bytes
            and len(token) >= 32,
            "complete pinned demo required",
        )
        report = read(out / "report.json")
        verify(out, revision)
        self._expected = b"Bearer " + token
        self.pages = {}
        for key in PROFILES:
            path = "/v1/review/" + key
            m = report["kpis"][key]
            public = dict(
                workflow=key,
                revision=revision,
                simulation=True,
                physical_authorized=False,
                issues=[
                    x["reason"]
                    for x in report["issues"]
                    if x["area"] == key
                    or (key == "warehouse" and x["area"] == "benchmark")
                ],
                **{
                    k: m[k]
                    for k in (
                        "attempted",
                        "completed",
                        "verified",
                        "interventions",
                        "failures",
                        "recovered",
                        "cost_per_verified_usd",
                    )
                },
            )
            schema = SCHEMA["paths"][path]["get"]["responses"]["200"]["content"][
                "application/json"
            ]["schema"]
            Draft7Validator(schema).validate(public)
            self.pages[path] = canonical(public)

    def respond(self, method, path, credentials):
        if method != "GET":
            return 405, b"{}"
        if len(credentials) != 1 or not hmac.compare_digest(
            credentials[0], self._expected
        ):
            return 401, b"{}"
        if path not in self.pages:
            return 404, b"{}"
        return 200, self.pages[path]


def handler(snapshot):
    class Review(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def do_GET(self):
            status, body = snapshot.respond(
                self.command,
                self.path,
                [x.encode("latin1") for x in self.headers.get_all("Authorization", [])],
            )
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            self.log_message(str(status))

        do_HEAD = do_POST = do_DELETE = do_PUT = do_PATCH = do_GET

        def log_message(self, fmt, *args):
            print(
                json.dumps(
                    {
                        "kind": "review-http",
                        "status": fmt if fmt.isdecimal() else "request",
                    }
                ),
                file=sys.stderr,
            )

    return Review


def serve(out, revision, token_file):
    require(
        not token_file.resolve().is_relative_to(out.resolve())
        and not token_file.resolve().is_relative_to(
            Path(__file__).resolve().parents[1]
        ),
        "external token file required",
    )
    snapshot = Snapshot(out, revision, secret(token_file))
    with HTTPServer(("127.0.0.1", 8765), handler(snapshot)) as httpd:
        httpd.serve_forever()
