#!/usr/bin/env python3
"""Read-only monitor for a running Factory session. Stdlib only.
Security: binds 127.0.0.1 only, per-run random token (header or ?t=), Origin/Host check, GET only,
reads only $AGENT_TEAM_LOG_DIR/tool-audit.jsonl (already redacted: no content, no arguments).
Shows REAL events only; with no events it shows none. It never executes anything."""
from __future__ import annotations

import json
import os
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

STATIC = Path(__file__).resolve().parent / "static"
MAX_EVENTS = 500


def make_handler(token: str, log_dir: Path, port_ref: list):
    class H(BaseHTTPRequestHandler):
        server_version = "factory-monitor"

        def log_message(self, *a):  # no access log with tokens
            pass

        def _deny(self, code=403, msg="forbidden"):
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg.encode())

        def _authorized(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"):
                return False
            origin = self.headers.get("Origin")
            if origin and origin not in (f"http://127.0.0.1:{port_ref[0]}", f"http://localhost:{port_ref[0]}"):
                return False
            q = parse_qs(urlparse(self.path).query)
            got = self.headers.get("X-Token") or (q.get("t") or [""])[0]
            return secrets.compare_digest(got, token)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                if not self._authorized():
                    return self._deny()
                body = (STATIC / "index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; frame-ancestors 'none'")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/events":
                if not self._authorized():
                    return self._deny()
                events = []
                f = log_dir / "tool-audit.jsonl"
                if f.is_file():
                    for line in f.read_text(encoding="utf-8").splitlines()[-MAX_EVENTS:]:
                        try:
                            events.append(json.loads(line))
                        except ValueError:
                            continue
                body = json.dumps({"source": "tool-audit.jsonl", "events": events}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                self._deny(404, "not found")

        def do_POST(self):
            self._deny(405, "read-only")

        do_PUT = do_DELETE = do_PATCH = do_POST

    return H


def serve(log_dir: Path, port: int = 0):
    token = secrets.token_urlsafe(24)
    port_ref = [0]
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(token, log_dir, port_ref))
    port_ref[0] = srv.server_address[1]
    return srv, token, port_ref[0]


if __name__ == "__main__":
    d = os.environ.get("AGENT_TEAM_LOG_DIR")
    if not d:
        sys.exit("AGENT_TEAM_LOG_DIR is not set")
    srv, tok, port = serve(Path(d))
    print(f"Open: http://127.0.0.1:{port}/?t={tok}  (token valid for this run only)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
