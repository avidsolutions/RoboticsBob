"""Exercise HTTP parsing and response generation on a private local socket pair."""

import argparse
import http.client
import io
import json
import secrets
import socket
import sys
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from enterprise.review_api import Snapshot, handler
from rb.common import require


def probe(out, revision):
    token = secrets.token_urlsafe(32)
    service = Snapshot(out, revision, token.encode())
    auth = "Authorization: Bearer " + token + "\r\n"
    result = []
    for route in service.pages:
        for method, header, code in [
            ("GET", auth, 200),
            ("GET", "", 401),
            ("GET", auth * 2, 401),
            ("POST", auth, 405),
        ]:
            with io.StringIO() as log:
                left, right = socket.socketpair()
                with left, right, redirect_stderr(log):
                    left.settimeout(4)
                    left.sendall(
                        f"{method} {route} HTTP/1.0\r\nHost: localhost\r\n{header}\r\n".encode()
                    )
                    handler(service)(right, ("127.0.0.1", 0), None)
                    response = http.client.HTTPResponse(left)
                    response.begin()
                    payload = response.read()
                    require(
                        response.status == code
                        and response.getheader("Cache-Control") == "no-store",
                        "unexpected HTTP response",
                    )
                    require(
                        token not in log.getvalue() and token.encode() not in payload,
                        "sensitive output",
                    )
                    require(
                        payload == (service.pages[route] if code == 200 else b"{}"),
                        "unexpected response body",
                    )
                    result.append(
                        {
                            "operation": method,
                            "path": route,
                            "expected": code,
                            "actual": response.status,
                        }
                    )
    return {
        "scope": "socket pair only, no listener or tenant",
        "checks": result,
        "revision": revision,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    print(json.dumps(probe(args.directory, args.revision), indent=2))
