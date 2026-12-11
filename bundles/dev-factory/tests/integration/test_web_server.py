"""Web monitor: loopback-only, token + Origin check, read-only, real events only."""
from __future__ import annotations

import http.client
import json
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "web"))
import server  # noqa: E402


class TestWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="web-"))
        self.srv, self.tok, self.port = server.serve(self.tmp)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def req(self, method, path, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, headers=headers or {})
        r = c.getresponse()
        return r.status, r.read()

    def test_binds_loopback_only(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_token_required(self):
        self.assertEqual(self.req("GET", "/")[0], 403)
        self.assertEqual(self.req("GET", "/api/events")[0], 403)
        self.assertEqual(self.req("GET", "/api/events", {"X-Token": "wrong"})[0], 403)
        self.assertEqual(self.req("GET", f"/?t={self.tok}")[0], 200)

    def test_foreign_origin_and_host_rejected(self):
        h = {"X-Token": self.tok}
        self.assertEqual(self.req("GET", "/api/events", {**h, "Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/api/events", {**h, "Host": "evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/api/events", {**h, "Origin": f"http://127.0.0.1:{self.port}"})[0], 200)

    def test_read_only(self):
        for m in ("POST", "PUT", "DELETE", "PATCH"):
            self.assertEqual(self.req(m, f"/api/events?t={self.tok}")[0], 405, m)

    def test_no_events_means_empty_not_fake(self):
        st, body = self.req("GET", "/api/events", {"X-Token": self.tok})
        self.assertEqual((st, json.loads(body)["events"]), (200, []))

    def test_serves_real_events_only(self):
        (self.tmp / "tool-audit.jsonl").write_text(
            json.dumps({"at": "t", "tool": "Read", "target": "a.py"}) + "\nnot json\n", encoding="utf-8")
        ev = json.loads(self.req("GET", "/api/events", {"X-Token": self.tok})[1])["events"]
        self.assertEqual([e["target"] for e in ev], ["a.py"])

    def test_no_path_traversal_or_other_files(self):
        self.assertEqual(self.req("GET", f"/../../etc/passwd?t={self.tok}")[0], 404)
        self.assertEqual(self.req("GET", f"/static/index.html?t={self.tok}")[0], 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
