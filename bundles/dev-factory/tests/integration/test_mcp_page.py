"""MCP panel of the web page: ready-made servers, Connect, then Switch on/off and Disconnect (/api/mcp)."""
from __future__ import annotations

import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "scripts"))
import server  # noqa: E402

FRONT, BACK = "frontend-engineer", "backend-engineer"


class Base(unittest.TestCase):
    PRE = None                                  # servers already in mcp.json when the "session" starts

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mcp-page-"))
        self.chat_dir = self.tmp / "chat"
        self.chat_dir.mkdir()
        servers = {"chat": {"command": "py", "args": ["web/chat.py", "mcp"]}, **(self.PRE or {})}
        (self.chat_dir / "mcp.json").write_text(json.dumps({"mcpServers": servers}), encoding="utf-8")
        self.srv, self.tok, self.port = server.serve(self.tmp, 0, self.chat_dir)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.env = dict(os.environ, AGENT_TEAM_CHAT_DIR=str(self.chat_dir))

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def req(self, method, path, headers=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        return r.status, r.read()

    def get(self):
        st, body = self.req("GET", "/api/mcp", {"X-Token": self.tok})
        self.assertEqual(st, 200)
        return {s["id"]: s for s in json.loads(body)["servers"]}

    def post(self, body, origin=True, tok=None):
        h = {"X-Token": tok or self.tok, "Content-Type": "application/json"}
        if origin:
            h["Origin"] = f"http://127.0.0.1:{self.port}"
        st, raw = self.req("POST", "/api/mcp", h, json.dumps(body).encode())
        return st, (json.loads(raw) if st == 200 else raw)

    def hook(self, script, tool, agent):
        ev = {"tool_name": tool, "tool_input": {}, "agent_type": agent}
        return subprocess.run([sys.executable, str(ROOT / ".claude" / "hooks" / script)], input=json.dumps(ev).encode(),
                              capture_output=True, env=self.env).returncode

    def mcp_json(self):
        return json.loads((self.chat_dir / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]


class TestPanel(Base):
    def test_list_needs_the_token_and_shows_only_servers_that_fit_a_role(self):
        self.assertEqual(self.req("GET", "/api/mcp")[0], 403)
        servers = self.get()
        self.assertIn("figma", servers)
        self.assertEqual(servers["figma"]["status"], "available")
        self.assertEqual(servers["figma"]["roles"], [FRONT])                     # a design server is for the frontend only
        self.assertEqual(servers["postgres"]["roles"], [BACK])
        self.assertTrue(all(s["roles"] for s in servers.values()))
        self.assertNotIn("chat", servers)                                        # the team's own server is not on the list
        self.assertEqual(servers["postgres"]["secrets"], ["DATABASE_URL"])       # only the NAME of the variable ever reaches the page

    def test_post_needs_origin_and_token(self):
        self.assertEqual(self.post({"action": "connect", "server": "figma"}, origin=False)[0], 403)
        self.assertEqual(self.post({"action": "connect", "server": "figma"}, tok="wrong")[0], 403)
        self.assertEqual(self.get()["figma"]["status"], "available")

    def test_connect_then_switch_then_disconnect(self):
        st, data = self.post({"action": "connect", "server": "figma"})
        self.assertEqual(st, 200)
        f = {s["id"]: s for s in data["servers"]}["figma"]
        self.assertEqual((f["status"], f["enabled"], f["loaded"]), ("connected", True, False))   # loaded at the next team start
        self.assertEqual(self.mcp_json()["figma"], {"type": "http", "url": "https://mcp.figma.com/mcp"})
        self.assertIn("chat", self.mcp_json())
        call = "mcp__figma__get_design_context"
        self.assertEqual(self.hook("guard_mcp.py", call, FRONT), 0)             # the frontend may use it
        for other in (BACK, "qa-validator", "release-engineer", "research-agent"):
            self.assertEqual(self.hook("guard_mcp.py", call, other), 2, other)  # nobody else
        # switch off: blocked at once for everybody, still connected
        st, data = self.post({"action": "toggle", "server": "figma", "enabled": False})
        f = {s["id"]: s for s in data["servers"]}["figma"]
        self.assertEqual((f["status"], f["enabled"]), ("connected", False))
        self.assertEqual(self.hook("guard_config.py", call, FRONT), 2)
        st, data = self.post({"action": "toggle", "server": "figma", "enabled": True})
        self.assertEqual(self.hook("guard_config.py", call, FRONT), 0)
        # disconnect: gone from the config, calls blocked, back to "available"
        self.post({"action": "toggle", "server": "figma", "enabled": False})
        st, data = self.post({"action": "disconnect", "server": "figma"})
        f = {s["id"]: s for s in data["servers"]}["figma"]
        self.assertEqual((f["status"], f["enabled"]), ("available", True))      # the stale switch is cleared too
        self.assertNotIn("figma", self.mcp_json())
        self.assertIn("chat", self.mcp_json())
        self.assertEqual(self.hook("guard_mcp.py", call, FRONT), 2)
        self.assertEqual(self.post({"action": "connect", "server": "figma"})[0], 200)          # and it can be connected again
        self.assertIn("figma", self.mcp_json())

    def test_bad_requests_are_refused(self):
        for body in ({"action": "connect", "server": "nope"}, {"action": "connect", "server": "chat"}, {"action": "explode", "server": "figma"},
                     {"action": "toggle", "server": "figma", "enabled": False},     # not connected yet
                     {"action": "connect"}, {"action": "connect", "server": ["figma"]}, {"server": "figma"}):
            self.assertEqual(self.post(body)[0], 400, body)
        self.assertEqual(self.post({"action": "disconnect", "server": "chat"})[0], 400)
        self.assertIn("chat", self.mcp_json())
        self.assertEqual(self.get()["figma"]["status"], "available")

    def test_connect_gives_the_server_only_to_the_roles_it_fits(self):
        self.post({"action": "connect", "server": "postgres"})
        self.assertEqual(self.hook("guard_mcp.py", "mcp__postgres__query", BACK), 0)
        self.assertEqual(self.hook("guard_mcp.py", "mcp__postgres__query", FRONT), 2)
        grants = json.loads((self.chat_dir / "mcp-grants.json").read_text(encoding="utf-8"))["grants"]
        self.assertEqual({g["agent"] for g in grants if g["status"] == "connected"}, {BACK})
        self.assertNotIn("DATABASE_URL=", (self.chat_dir / "mcp.json").read_text(encoding="utf-8"))   # a reference, never a value
        self.assertIn("${DATABASE_URL}", (self.chat_dir / "mcp.json").read_text(encoding="utf-8"))


class TestPerAgent(Base):
    """Agent settings: a connected server shows up only for the roles it fits, and each one can be switched on/off alone."""

    def inv(self):
        st, body = self.req("GET", "/api/config", {"X-Token": self.tok})
        self.assertEqual(st, 200)
        return {a["id"]: {m["server"]: m["enabled"] for m in a["mcp"]} for a in json.loads(body)["agents"]}

    def cfg(self, body):
        h = {"X-Token": self.tok, "Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}"}
        return self.req("POST", "/api/config", h, json.dumps(body).encode())[0]

    def test_connected_server_is_listed_only_for_its_roles_and_switches_per_agent(self):
        self.post({"action": "connect", "server": "figma"})
        inv = self.inv()
        self.assertEqual(inv[FRONT].get("figma"), True)
        for other in (BACK, "qa-validator", "release-engineer", "research-agent", "mcp-curator", "dispatcher"):
            self.assertNotIn("figma", inv[other], other)           # not even offered
        self.assertIn("figma", inv["lead"])
        call = "mcp__figma__get_design_context"
        self.assertEqual(self.cfg({"kind": "mcp", "agent": FRONT, "server": "figma", "enabled": False}), 200)
        self.assertFalse(self.inv()[FRONT]["figma"])
        self.assertEqual(self.hook("guard_config.py", call, FRONT), 2)             # off for the frontend only
        self.assertEqual(self.cfg({"kind": "mcp", "agent": FRONT, "server": "figma", "enabled": True}), 200)
        self.assertEqual(self.hook("guard_config.py", call, FRONT), 0)
        self.assertEqual(self.cfg({"kind": "mcp", "agent": BACK, "server": "figma", "enabled": True}), 400)   # cannot be added to a wrong role

    def test_disconnect_removes_it_from_every_agent(self):
        self.post({"action": "connect", "server": "figma"})
        self.post({"action": "disconnect", "server": "figma"})
        self.assertNotIn("figma", self.inv()[FRONT])


class TestAlreadyLoaded(Base):
    PRE = {"figma": {"type": "http", "url": "https://mcp.figma.com/mcp"}}

    def test_a_server_present_when_the_session_started_is_marked_loaded(self):
        f = self.get()["figma"]
        self.assertEqual((f["status"], f["loaded"]), ("available", True))         # the session loaded it at its start, the page did not connect it
        self.post({"action": "connect", "server": "figma"})
        self.assertEqual(self.get()["figma"]["status"], "connected")
        self.assertTrue(self.get()["figma"]["loaded"])


class TestPageSource(unittest.TestCase):
    def test_page_has_the_panel(self):
        html = (ROOT / "web" / "static" / "index.html").read_text(encoding="utf-8")
        for needle in ('id="mcpbtn"', 'id="mcpd"', '"/api/mcp"', "function drawMcp", "actMcp", 'action: "connect"', 'action: "toggle"', 'action: "disconnect"', "mcp_st_signin", "mcp_st_restart"):
            self.assertIn(needle, html, needle)
        self.assertNotIn("innerHTML", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
