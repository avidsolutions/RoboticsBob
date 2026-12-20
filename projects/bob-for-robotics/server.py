"""Serve exactly the bundled project guide on loopback. No workspace file access."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path

HOST = "127.0.0.1"


class Guide(BaseHTTPRequestHandler):
    def do_GET(self):
        port = self.server.server_port
        if self.headers.get("Host", "").lower() not in (f"{HOST}:{port}", f"localhost:{port}"):
            return self.send_error(403)
        if self.path not in ("/", "/index.html"):
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(self.server.page)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(self.server.page)

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    raw = os.environ.get("BOB_KIT_PORT", "8765")
    if not (raw.isascii() and raw.isdecimal() and len(raw) <= 5 and 1024 <= int(raw) <= 65535):
        raise SystemExit("Choose a BOB_KIT_PORT from 1024 through 65535.")
    page = Path(__file__).resolve().parent / "static" / "index.html"
    if page.is_symlink() or page.parent.is_symlink():
        raise SystemExit("Restore the bundled static/index.html before starting the server.")
    with ThreadingHTTPServer((HOST, int(raw)), Guide) as server:
        server.page = page.read_bytes()
        print(f"Open http://{HOST}:{server.server_port}/  ·  Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
