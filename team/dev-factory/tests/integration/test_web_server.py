"""Web monitor: loopback-only, token + Origin check, read-only, real events only."""
from __future__ import annotations

import os
os.environ["AGENT_TEAM_NO_UPDATE_CHECK"] = "1"      # tests never run git fetch against the real installer folder
import http.client
import json
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "web"))
import server  # noqa: E402


class TestWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="web-"))
        self.chat_dir = self.tmp / "chat"
        self.srv, self.tok, self.port = server.serve(self.tmp, 0, self.chat_dir)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def req(self, method, path, headers=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        return r.status, r.read()

    def test_3d_assets_need_the_token_and_stay_inside_their_folders(self):
        """the bundled three.js script and the GLB people are static files behind the page token; no path can leave /vendor and /models"""
        self.assertEqual(self.req("GET", "/vendor/avatar3d.js")[0], 403)
        self.assertEqual(self.req("GET", f"/models/base-male.glb?t=wrong")[0], 403)
        st, body = self.req("GET", f"/vendor/avatar3d.js?t={self.tok}")
        self.assertEqual(st, 200)
        self.assertIn(b"Avatar3D", body)
        for bad in ("../index.html", "..%2findex.html", "a/b.js", ".env", "x.py", "nothing.glb"):
            self.assertEqual(self.req("GET", f"/models/{bad}?t={self.tok}")[0], 404, bad)
        self.assertEqual(self.req("GET", f"/vendor/..%2f..%2fserver.py?t={self.tok}")[0], 404)

    def test_every_read_endpoint_answers(self):
        """a local variable named like a module once made /api/voice crash (and the page fell back to the browser's voices): every GET endpoint must answer 200 with JSON"""
        h = {"X-Token": self.tok}
        for path in ("/api/voice", "/api/events", "/api/chat", "/api/dispatch", "/api/usage", "/api/models", "/api/roster", "/api/memory", "/api/config", "/api/mcp",
                     "/api/permissions", "/api/tasks?agent=all", "/api/export?agent=all", "/api/export?agent=lead"):
            st, body = self.req("GET", path, h)
            self.assertEqual(st, 200, path)
            json.loads(body)
        self.assertIn("engines", json.loads(self.req("GET", "/api/voice", h)[1]))

    def test_team_export_needs_the_page_and_exports_data_only_when_ticked(self):
        h = {"X-Token": self.tok, "Content-Type": "application/json"}
        with mock.patch.object(server.team_export, "export", return_value={"cancelled": True}) as ex:
            self.assertEqual(self.req("POST", "/api/team-export", h, "{}")[0], 403)          # needs the page's own origin
            h["Origin"] = f"http://127.0.0.1:{self.port}"
            for body, data in (("{}", False), ('{"data": "yes"}', False), ('{"data": true}', True)):
                self.assertEqual(self.req("POST", "/api/team-export", h, body)[0], 200)
                self.assertIs(ex.call_args.args[2], data)
            ex.side_effect = server.team_export.ExportError("an export is already open")
            self.assertEqual(self.req("POST", "/api/team-export", h, "{}")[0], 409)

    def test_permission_requests_are_answered_through_the_page(self):
        import permissions
        h = {"X-Token": self.tok, "Content-Type": "application/json"}
        self.assertEqual(json.loads(self.req("GET", "/api/permissions", h)[1])["requests"], [])
        self.assertTrue(permissions.page_is_open(self.chat_dir))                  # asking is what tells the hook that the page is open
        rid = permissions.create(self.chat_dir, "Bash", {"command": "ls"}, "qa-validator")
        (req,) = json.loads(self.req("GET", "/api/permissions", h)[1])["requests"]
        self.assertEqual((req["id"], req["agent"], req["tool"]), (rid, "qa-validator", "Bash"))
        self.assertEqual(self.req("POST", "/api/permission", {"X-Token": self.tok}, json.dumps({"id": rid, "decision": "allow"}))[0], 403)      # needs the page's own origin
        st, _ = self.req("POST", "/api/permission", {**h, "Origin": f"http://127.0.0.1:{self.port}"}, json.dumps({"id": rid, "decision": "allow"}))
        self.assertEqual(st, 200)
        self.assertEqual(self.req("POST", "/api/permission", {**h, "Origin": f"http://127.0.0.1:{self.port}"}, json.dumps({"id": rid, "decision": "deny"}))[0], 409)
        self.assertEqual(json.loads(self.req("GET", "/api/permissions", h)[1])["requests"], [])

    def test_the_delegations_need_an_explicit_confirm_and_are_saved(self):
        import permissions
        o = {"X-Token": self.tok, "Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}"}
        post = lambda body: self.req("POST", "/api/permission-policy", o, json.dumps(body))
        self.assertEqual(post({"lead_full": True, "approver": "user"})[0], 400)                          # turning one on without a confirm
        self.assertEqual(post({"lead_full": False, "approver": "user"})[0], 200)                         # the teammates always go to the Lead: nothing to confirm
        self.assertEqual(permissions.policy(self.chat_dir), {"lead_full": False, "approver": "lead"})
        st, body = post({"lead_full": True, "approver": "lead", "confirm": True})
        self.assertEqual((st, json.loads(body)), (200, {"lead_full": True, "approver": "lead"}))
        self.assertEqual(json.loads(self.req("GET", "/api/permissions", {"X-Token": self.tok})[1])["policy"], {"lead_full": True, "approver": "lead"})
        self.assertEqual(post({"lead_full": True, "approver": "lead"})[0], 200)                          # keeping what is on needs no new confirm
        self.assertEqual(post({"lead_full": False, "approver": "user"})[0], 200)                         # turning off never needs one
        self.assertEqual(self.req("POST", "/api/permission-policy", {"X-Token": self.tok}, "{}")[0], 403)   # only from the page itself

    def test_events_tell_who_is_running_a_tool_right_now(self):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        iso = lambda s: (now - timedelta(seconds=s)).isoformat(timespec="seconds")
        rows = [{"at": iso(100), "tool": "Bash", "agent_type": "qa-validator", "phase": "start", "tool_use_id": "a"},          # still running
                {"at": iso(90), "tool": "Read", "agent_type": "research-agent", "phase": "start", "tool_use_id": "b"},          # ended
                {"at": iso(80), "tool": "Read", "agent_type": "research-agent", "tool_use_id": "b"},
                {"at": iso(900), "tool": "Bash", "agent_type": "backend-engineer", "phase": "start", "tool_use_id": "c"},       # too old: a refused call never ends
                {"at": iso(5), "tool": "Agent", "phase": "start", "tool_use_id": "d"},                                         # the Lead (no agent type)
                {"at": iso(400), "tool": "Bash", "agent_type": "release-engineer", "phase": "start", "tool_use_id": "e"},      # a long test run, nothing else since: still running
                {"at": iso(400), "tool": "Bash", "agent_type": "frontend-engineer", "phase": "start", "tool_use_id": "f"},     # old, but it moved on after: refused, not running
                {"at": iso(300), "tool": "Read", "agent_type": "frontend-engineer", "tool_use_id": "g"}]
        (self.tmp / "tool-audit.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        j = json.loads(self.req("GET", "/api/events", {"X-Token": self.tok})[1])
        self.assertEqual(sorted((x["agent_type"] or "lead") for x in j["running"]), ["lead", "qa-validator", "release-engineer"])
        self.assertTrue(all(e.get("phase") != "start" for e in j["events"]))
        self.assertEqual(len(j["events"]), 2)

    def test_update_now_stops_the_team_only_when_everything_is_in_place(self):
        o = {"X-Token": self.tok, "Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}"}
        post = lambda: self.req("POST", "/api/update-now", o, "{}")
        have = {"team": {"installed": "1", "available": "2"}, "installer": None}
        with mock.patch.object(server.updates, "state", return_value={"team": None, "installer": None}):
            self.assertEqual(post()[0], 409)                                                       # nothing to update
        with mock.patch.object(server.updates, "state", return_value=have):
            st, body = post()
            self.assertEqual(st, 409)
            self.assertIn(b"older run-team.sh", body)                                              # this run cannot hand over to the updater
            self.chat_dir.mkdir(parents=True, exist_ok=True)
            (self.chat_dir / "caps").write_text("update\n", encoding="utf-8")
            with mock.patch.object(server.self_update, "feasible", return_value=(False, "not started by the Manager")):
                self.assertEqual(post()[0], 409)
            with mock.patch.object(server.self_update, "feasible", return_value=(True, "")), mock.patch.object(server, "restart_lead", return_value=(409, {"error": "no running Claude Code session found"})):
                self.assertEqual(post()[0], 409)
                self.assertFalse((self.chat_dir / "update.request").exists())                      # a failed stop leaves no request behind
            with mock.patch.object(server.self_update, "feasible", return_value=(True, "")), mock.patch.object(server, "restart_lead", return_value=(200, {"ok": True})):
                self.assertEqual(post()[0], 200)
                self.assertTrue((self.chat_dir / "update.request").is_file())
        self.assertEqual(self.req("POST", "/api/update-now", {"X-Token": self.tok}, "{}")[0], 403)   # only from the page itself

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


    def restart(self, origin=True, tok=None):
        h = {"X-Token": tok or self.tok, "Content-Type": "application/json"}
        if origin:
            h["Origin"] = f"http://127.0.0.1:{self.port}"
        return self.req("POST", "/api/restart", h, b"{}")

    def test_usage_endpoint_reads_what_the_status_line_wrote(self):
        h = {"X-Token": self.tok}
        st, b = self.req("GET", "/api/usage", h)
        self.assertEqual((st, json.loads(b)["windows"]), (200, {}))
        self.chat_dir.mkdir(parents=True, exist_ok=True)
        (self.chat_dir / "usage.json").write_text(json.dumps({"t": 5, "windows": {"five_hour": {"pct": 91.5, "resets_at": 99}, "x": {"pct": 1, "resets_at": 1}}}))
        st, b = self.req("GET", "/api/usage", h)
        self.assertEqual(json.loads(b)["windows"], {"five_hour": {"pct": 91.5, "resets_at": 99}})
        self.assertEqual(self.req("GET", "/api/usage")[0], 403)

    def test_models_endpoint_shows_the_lead_model_the_agent_file_models_and_the_task_tier(self):
        h = {"X-Token": self.tok}
        self.assertEqual(self.req("GET", "/api/models")[0], 403)
        self.chat_dir.mkdir(parents=True, exist_ok=True)
        (self.chat_dir / "model.json").write_text(json.dumps({"t": 1, "name": "Opus 5.5"}))
        (self.chat_dir / "dispatch.json").write_text(json.dumps({"models": {"qa-validator": {"tier": "haiku", "kind": "read", "task": "t", "why": "x"}}, "approvals": [], "grants": {}}))
        st, b = self.req("GET", "/api/models", h)
        d = json.loads(b)
        self.assertEqual((st, d["lead"]), (200, "Opus 5.5"))
        self.assertEqual(d["agents"]["dispatcher"], "sonnet")
        self.assertEqual(d["agents"]["qa-validator"], "inherit")
        self.assertEqual(d["task"]["qa-validator"], "haiku")
        (self.chat_dir / "model.json").write_text(json.dumps({"t": 1, "name": "<b>x</b>"}))
        self.assertEqual(json.loads(self.req("GET", "/api/models", h)[1])["lead"], "")

    def test_updates_endpoint_needs_a_token_and_has_a_fixed_shape(self):
        self.assertEqual(self.req("GET", "/api/updates")[0], 403)
        st, b = self.req("GET", "/api/updates", {"X-Token": self.tok})
        self.assertEqual(st, 200)
        self.assertEqual(set(json.loads(b)), {"team", "installer", "t"})

    def test_skill_endpoint_needs_token_and_origin_and_refuses_unknown_names(self):
        h = {"X-Token": self.tok, "Content-Type": "application/json"}
        body = json.dumps({"action": "save", "name": "role-skill-design", "text": "x"}).encode()
        self.assertEqual(self.req("POST", "/api/skill", h, body)[0], 403)                       # no Origin
        self.assertEqual(self.req("POST", "/api/skill", {**h, "X-Token": "wrong", "Origin": f"http://127.0.0.1:{self.port}"}, body)[0], 403)
        self.assertEqual(self.req("GET", "/api/skill?name=role-skill-design")[0], 403)
        self.assertEqual(self.req("GET", "/api/skill?name=../../etc/passwd", {"X-Token": self.tok})[0], 400)
        bad = json.dumps({"action": "save", "name": "role-skill-design", "text": "not a skill"}).encode()
        self.assertEqual(self.req("POST", "/api/skill", {**h, "Origin": f"http://127.0.0.1:{self.port}"}, bad)[0], 400)   # refused by the rules, nothing written

    def test_restart_needs_token_and_origin(self):
        self.assertEqual(self.restart(origin=False)[0], 403)
        self.assertEqual(self.restart(tok="wrong")[0], 403)

    def test_restart_refuses_when_not_started_by_run_team(self):
        self.assertEqual(self.restart()[0], 409)                      # no shell.pid
        self.chat_dir.mkdir(parents=True, exist_ok=True)
        (self.chat_dir / "shell.pid").write_text("1")                  # pid 1 is never accepted
        self.assertEqual(self.restart()[0], 409)
        self.assertFalse((self.chat_dir / "restart").exists())

    @unittest.skipIf(sys.platform == "win32", "needs pgrep/ps")
    def test_restart_stops_only_the_claude_child_of_the_run_team_shell(self):
        import os, subprocess, time
        self.chat_dir.mkdir(parents=True, exist_ok=True)
        fake = self.tmp / "run-team.sh"
        claude = self.tmp / "claude"
        claude.write_text("#!/bin/bash\nsleep 30\n")
        other = self.tmp / "helper.sh"
        other.write_text("#!/bin/bash\nsleep 30\n")
        fake.write_text(f"#!/bin/bash\n{other} &\n{claude}\n")
        for f in (fake, claude, other):
            f.chmod(0o755)
        shell = subprocess.Popen(["bash", str(fake)])
        try:
            (self.chat_dir / "shell.pid").write_text(str(shell.pid))
            time.sleep(1)
            st, body = self.restart()
            self.assertEqual(st, 200, body)
            self.assertEqual(json.loads(body)["restarting"], 1)
            self.assertTrue((self.chat_dir / "restart").exists())
            shell.wait(timeout=10)                                     # the claude child ended, so the shell ended
            kids = subprocess.run(["pgrep", "-f", str(other)], capture_output=True, text=True).stdout.split()
            self.assertTrue(kids, "the helper (not claude) must not be signalled")
        finally:
            subprocess.run(["pkill", "-f", str(other)])
            shell.kill() if shell.poll() is None else None

    def say(self, text, origin=True, tok=None):
        h = {"X-Token": tok or self.tok, "Content-Type": "application/json"}
        if origin:
            h["Origin"] = f"http://127.0.0.1:{self.port}"
        return self.req("POST", "/api/chat", h, json.dumps({"text": text}).encode())

    def test_chat_post_needs_token_and_matching_origin(self):
        self.assertEqual(self.say("hi", tok="wrong")[0], 403)
        self.assertEqual(self.say("hi", origin=False)[0], 403)                      # no Origin: CSRF-style call refused
        self.assertEqual(self.req("POST", "/api/chat", {"X-Token": self.tok, "Origin": "http://evil.example"}, b"{}")[0], 403)
        self.assertEqual(self.say("")[0], 400)
        self.assertEqual(self.say("x" * 10)[0], 200)
        self.assertEqual(self.req("POST", "/api/other", {"X-Token": self.tok})[0], 405)

    def test_chat_roundtrip_and_xss_is_plain_text(self):
        self.say("<script>alert(1)</script>")
        st, body = self.req("GET", "/api/chat", {"X-Token": self.tok})
        d = json.loads(body)
        self.assertEqual(st, 200)
        self.assertEqual(d["messages"][0]["text"], "<script>alert(1)</script>")   # stored as data; page uses textContent
        html = self.req("GET", f"/?t={self.tok}")[1].decode()
        self.assertNotIn("innerHTML", html)

    def test_page_csp_uses_nonce_without_unsafe_inline(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", f"/?t={self.tok}")
        r = c.getresponse()
        csp, body = r.getheader("Content-Security-Policy"), r.read().decode()
        self.assertNotIn("unsafe-inline", csp)
        nonce = csp.split("script-src 'nonce-")[1].split("'")[0]
        self.assertIn(f'nonce="{nonce}"', body)
        self.assertNotIn("{{NONCE}}", body)

    def test_oversized_chat_body_refused(self):
        self.assertEqual(self.req("POST", "/api/config", {"X-Token": self.tok, "Origin": f"http://127.0.0.1:{self.port}",
                                                           }, b"x" * 20000)[0], 413)

    def attach(self, files, text="", tok=None):
        return self.req("POST", "/api/chat", {"X-Token": tok or self.tok, "Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json"},
                        json.dumps({"text": text, "files": files}).encode())

    def test_attachments_are_stored_listed_and_served_safely(self):
        import base64
        b = lambda x: base64.b64encode(x).decode()
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
        st, _ = self.attach([{"name": "pic.png", "data": b(png)}, {"name": "../../evil.html", "data": b(b"<script>1</script>")}])   # files alone, no text
        self.assertEqual(st, 200)
        m = json.loads(self.req("GET", "/api/chat", {"X-Token": self.tok})[1])["messages"][0]
        self.assertEqual([f["img"] for f in m["files"]], [True, False])
        self.assertTrue(m["text"].startswith("📎"))
        self.assertNotIn("/", m["files"][1]["id"])
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", f"/api/file?id={m['files'][0]['id']}&t={self.tok}"); r = c.getresponse()
        self.assertEqual((r.status, r.getheader("Content-Type"), r.read()), (200, "image/png", png))
        c.request("GET", f"/api/file?id={m['files'][1]['id']}&t={self.tok}"); r = c.getresponse(); r.read()
        self.assertEqual(r.getheader("Content-Type"), "application/octet-stream")          # never rendered as a page
        self.assertIn("attachment", r.getheader("Content-Disposition"))
        self.assertEqual(self.req("GET", f"/api/file?id={m['files'][0]['id']}&t=bad")[0], 403)
        self.assertEqual(self.req("GET", f"/api/file?id=../chat.jsonl&t={self.tok}")[0], 404)
        self.assertIn("img-src 'self'", self._csp())

    def _csp(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", f"/?t={self.tok}")
        r = c.getresponse(); r.read()
        return r.getheader("Content-Security-Policy")

    def test_bad_attachments_refused_and_nothing_kept(self):
        import base64
        ok = base64.b64encode(b"hello").decode()
        self.assertEqual(self.attach([{"name": "a.txt", "data": "***"}], "x")[0], 400)                       # not base64
        self.assertEqual(self.attach([{"name": "a.txt", "data": ok}] * 6, "x")[0], 400)                      # too many
        self.assertEqual(self.attach([{"name": "big.bin", "data": base64.b64encode(b"0" * (8 * 1024 * 1024 + 1)).decode()}], "x")[0], 400)
        self.assertEqual(self.attach([{"name": "a.txt", "data": ok}], tok="wrong")[0], 403)
        self.assertEqual(list((self.chat_dir / "files").glob("*")) if (self.chat_dir / "files").exists() else [], [])
        self.assertEqual(json.loads(self.req("GET", "/api/chat", {"X-Token": self.tok})[1])["messages"], [])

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


class TestPageSource(unittest.TestCase):
    def test_wardrobe_matches_the_server_list(self):
        """The 3D catalogue (static/models/wardrobe.json) is the one list: the server accepts exactly its pieces (and the old drawn-figure names), and every piece has a GLB for both bodies."""
        import json
        sys.path.insert(0, str(ROOT / "web"))
        import agents_edit
        models = ROOT / "web" / "static" / "models"
        man = json.loads((models / "wardrobe.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(man["base"]), ["female", "male"])             # only two base bodies
        for g in man["base"].values():
            self.assertTrue((models / g).is_file(), g)
        self.assertGreaterEqual(len(man["items"]), 30)
        self.assertEqual(sorted(p.name for p in models.glob("base-*.glb")), ["base-female.glb", "base-male.glb"])
        ch = agents_edit.choices()
        for iid, it in man["items"].items():
            self.assertTrue(it["slot"] in ("hair", "beard", "glasses") or 3 <= len(it["colours"]) <= 12, iid)
            for g in ("m", "f"):
                self.assertTrue((models / f"w-{iid}-{g}.glb").is_file(), iid)
            key = agents_edit.SLOT_KEYS[it["slot"]]
            self.assertIn(iid, ch[key], iid)
        for key in agents_edit.OPTIONAL:
            self.assertIn("none", ch[key])

    def test_no_3d_message_lines_and_middle_button_pan(self):
        h = (ROOT / "web" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("function links3d", h)
        self.assertIn("e.button === 1", h)

    """The page must work under the strict CSP (no inline handlers or style attributes) and need nothing from the network."""

    def setUp(self):
        self.html = (ROOT / "web" / "static" / "index.html").read_text(encoding="utf-8")

    def test_csp_safe_and_offline(self):
        import re
        self.assertIsNone(re.search(r"<[a-z][^>]*\sstyle\s*=", self.html), "inline style attribute would be blocked by the CSP")
        self.assertIsNone(re.search(r"<[a-z][^>]*\son[a-z]+\s*=", self.html), "inline event handler would be blocked by the CSP")
        self.assertNotIn("innerHTML", self.html)                          # text only, via textContent
        self.assertIsNone(re.search(r"(src|href)\s*=\s*[\"']https?://", self.html))
        self.assertEqual(self.html.count("{{NONCE}}"), 2)

    def test_page_uses_only_local_voice_engines(self):
        self.assertNotIn("speechSynthesis", self.html)                    # never the browser's own voices

    def test_features_present_in_the_page(self):
        for needle in ('id="cv"', 'id="vw"', 'id="lg"', 'id="cfgbtn"', 'id="vc"', "function voiceTick", "function keyPoints", "Sếp tổng", "社長", "/api/roster", "function applyRoster", "/api/memory", "id=\"p4\"", "openMsgs", "className = \"more\"", 'id="tg"', "function draw2d", "function drawView", "function drawLang", "function drawCfg",
                       '"/api/chat"', '"/api/config"', '"/api/translate"', '"/api/mcp"', '"/api/events"', 'id="tlr"', 'id="tll"', "function drawTl", 'id="att"', "function addFiles", "/api/file",
                       'id="atb"', 'id="agbtn"', "function drawStudio", "function renderPreview", "function typingNames", "function roundSet", "function arcWall", "const SEENL = new Set(), DELIV", "function planWalk", "const REST = [", "st_idle:", "function importSkill", '"/api/agent"'):
            self.assertIn(needle, self.html, needle)
        import re
        keys = [set(re.findall(r"(\w+):\"", line)) for line in self.html.splitlines() if re.match(r"  (en|vi|ja): \{", line)]
        self.assertEqual(len(keys), 3)                                      # every language has every string the page uses
        self.assertEqual(keys[0], keys[1])
        self.assertEqual(keys[0], keys[2])

    def test_bell_texts_exist_in_every_language(self):
        import re
        blk = self.html[self.html.index("const NT = {"):self.html.index("let upd =")]
        parts = re.split(r"^    (en|vi|ja): \{", blk, flags=re.M)[1:]
        langs = dict(zip(parts[::2], parts[1::2]))
        self.assertEqual(sorted(langs), ["en", "ja", "vi"])
        keys = {l: set(re.findall(r"(\w+): \"", t)) for l, t in langs.items()}
        self.assertEqual(keys["en"], keys["vi"])
        self.assertEqual(keys["en"], keys["ja"])
        for l, t in langs.items():
            self.assertIn("{a}", t, l)
            self.assertIn("{n}", t, l)

    def test_skill_editor_texts_exist_in_every_language(self):
        import re
        blk = self.html[self.html.index("const SK = {"):self.html.index("const K = () =>")]
        parts = re.split(r"^    (en|vi|ja): \{", blk, flags=re.M)[1:]
        langs = dict(zip(parts[::2], parts[1::2]))
        self.assertEqual(sorted(langs), ["en", "ja", "vi"])
        keys = {l: set(re.findall(r"(\w+): [\"\[]", txt)) for l, txt in langs.items()}
        self.assertEqual(keys["en"], keys["vi"])
        self.assertEqual(keys["en"], keys["ja"])
        for l, txt in langs.items():
            self.assertEqual(txt.count('["'), 7, l)                          # the 7 standard sections


class TestLanguageApi(unittest.TestCase):
    setUp = TestWeb.setUp
    tearDown = TestWeb.tearDown
    req = TestWeb.req

    def post(self, body, origin=True):
        h = {"X-Token": self.tok, "Content-Type": "application/json"}
        if origin:
            h["Origin"] = f"http://127.0.0.1:{self.port}"
        return self.req("POST", "/api/lang", h, json.dumps(body))

    def test_switch_changes_page_language_without_a_chat_message(self):
        self.assertEqual(self.post({"lang": "ja"})[0], 200)
        d = json.loads(self.req("GET", "/api/chat", {"X-Token": self.tok})[1])
        self.assertEqual(d["lang"], "ja")
        self.assertEqual(d["messages"], [])                      # no message of its own: nothing wakes the Lead
        self.assertEqual(self.post({"lang": "vi"})[0], 200)
        self.assertEqual(json.loads(self.req("GET", "/api/chat", {"X-Token": self.tok})[1])["lang"], "vi")

    def test_bad_language_origin_and_token_refused(self):
        for body in ({"lang": "fr"}, {"lang": 5}, {}, {"lang": None}):
            self.assertEqual(self.post(body)[0], 400, body)
        self.assertEqual(self.post({"lang": "vi"}, origin=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/lang", {"Content-Type": "application/json"}, json.dumps({"lang": "vi"}))[0], 403)


class TestAgentDialog(unittest.TestCase):
    setUp = TestWeb.setUp
    tearDown = TestWeb.tearDown
    req = TestWeb.req

    def post(self, path, body, origin=True, raw=None):
        h = {"X-Token": self.tok, "Content-Type": "application/json"}
        if origin:
            h["Origin"] = f"http://127.0.0.1:{self.port}"
        return self.req("POST", path, h, raw if raw is not None else json.dumps(body))

    def cast(self):
        return {e["id"]: e for e in json.loads(self.req("GET", "/api/roster", {"X-Token": self.tok})[1])["cast"]}

    def test_edit_is_validated_merged_into_roster_and_reset(self):
        aid = next(i for i in self.cast() if i not in ("lead", "user"))
        ok = {"id": aid, "lang": "en", "name": "Zed", "age": 41, "gender": "female", "outfit": "#336699", "height": 190, "build": 1.2}
        self.assertEqual(self.post("/api/agent", ok)[0], 200)
        e = self.cast()[aid]
        self.assertEqual((e["outfit"], e["height"], e["build"]), ("#336699", 190, 1.2))
        self.assertEqual(e["names"]["en"], "Zed")
        for bad in ({"name": "a@b"}, {"name": "x" * 40}, {"age": 5}, {"age": "x"}, {"gender": "robot"}, {"outfit": "red"}, {"height": 300}, {"build": 9}):
            self.assertEqual(self.post("/api/agent", {"id": aid, "lang": "en", **bad})[0], 400, bad)
        self.assertEqual(self.post("/api/agent", {"id": "nobody", "lang": "en", "name": "X"})[0], 400)
        self.assertEqual(self.post("/api/agent", {"id": "user", "lang": "en", "age": 41})[0], 200)       # the page calls the Boss "user"
        look = {"hair_style": "bun", "hair": "#112233", "skin": "#c68b62", "beard": "full", "glasses": "round", "hat": "cap", "hat_colour": "#aa0000", "top": "suit", "bottom": "shorts", "pants": "#222222", "shoes": "#ffffff", "shoulders": 1.1, "legs": 1.05, "head": 1.0}
        self.assertEqual(self.post("/api/agent", {"id": aid, "lang": "en", "look": look})[0], 200)
        self.assertEqual(self.cast()[aid]["look"], look)
        wear = {"hair_style": "wavy", "top": "blouse", "outer": "blazer", "outer_colour": "#334155", "dress": "none", "bottom": "midi", "socks": "tights", "socks_colour": "#111111", "shoe": "heel", "acc": "scarf", "acc_colour": "#b91c1c",
                "eye_colour": "#5b8aa8", "lip_colour": "#c4636d", "bust": 1.2, "waist": .9, "hips": 1.1, "thighs": 1.1, "calves": 1.0, "arms": 1.0, "neck": 1.0, "feet": 1.0, "face": 1.0, "jaw": 1.1, "eyes": 1.1, "lips": 1.1, "nose": 1.0, "brows": 1.0}
        self.assertEqual(self.post("/api/agent", {"id": aid, "lang": "en", "look": wear})[0], 200)
        self.assertEqual({k: self.cast()[aid]["look"][k] for k in wear}, wear)
        for bad in ({"hair_style": "nonsense"}, {"top": "cape"}, {"bust": 3}, {"eye_colour": "blue"}, {"skin": "brown"}, {"legs": 3}, {"beard": 1}, {"zzz": 1}, "x"):
            self.assertEqual(self.post("/api/agent", {"id": aid, "lang": "en", "look": bad})[0], 400, bad)
        self.assertEqual(self.post("/api/agent", {"id": aid, "lang": "en", "reset": True})[0], 200)
        self.assertNotEqual(self.cast()[aid].get("outfit"), "#336699")

    def test_needs_token_and_origin(self):
        self.assertEqual(self.post("/api/agent", {"id": "lead", "lang": "en", "age": 30}, origin=False)[0], 403)
        self.assertEqual(self.req("POST", "/api/agent", {"Content-Type": "application/json"}, "{}")[0], 403)

    def test_skill_body_above_16kb_is_accepted_up_to_the_new_cap(self):
        big = json.dumps({"agent": "lead", "name": "x-none", "text": "a" * 40000})
        self.assertNotEqual(self.post("/api/skill", None, raw=big)[0], 413)


class TestAgentSettings(unittest.TestCase):
    setUp = TestWeb.setUp
    tearDown = TestWeb.tearDown
    req = TestWeb.req

    def post(self, body, origin=True):
        h = {"X-Token": self.tok, "Content-Type": "application/json"}
        if origin:
            h["Origin"] = f"http://127.0.0.1:{self.port}"
        return self.req("POST", "/api/config", h, json.dumps(body))

    def inv(self):
        return json.loads(self.req("GET", "/api/config", {"X-Token": self.tok})[1])

    def test_inventory_lists_lead_and_nine_teammates_with_own_skills_and_mcp(self):
        inv = self.inv()
        ids = [a["id"] for a in inv["agents"]]
        self.assertEqual(ids[0], "lead")
        self.assertEqual(len(ids), 11)
        lead = inv["agents"][0]
        self.assertGreaterEqual(len(lead["skills"]), 12)                       # the Lead may use every Skill
        rs = next(a for a in inv["agents"] if a["id"] == "research-agent")
        self.assertEqual(sorted(s["name"] for s in rs["skills"]), ["agent-authoring", "role-research"])   # a teammate: only its role
        self.assertEqual([m["server"] for m in rs["mcp"]], ["chat"])
        self.assertTrue(all(s["enabled"] for s in rs["skills"]))

    def test_toggle_skill_and_mcp_persist_in_workspace_not_in_release(self):
        r = json.loads(self.post({"kind": "skill", "agent": "research-agent", "skill": "role-research", "enabled": False})[1])
        rs = next(a for a in r["agents"] if a["id"] == "research-agent")
        self.assertFalse(next(s for s in rs["skills"] if s["name"] == "role-research")["enabled"])
        self.assertTrue(next(s for s in rs["skills"] if s["name"] == "agent-authoring")["enabled"])
        cfg = json.loads((self.chat_dir / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["skills"], {"research-agent": ["role-research"]})
        self.post({"kind": "skill", "agent": "research-agent", "skill": "role-research", "enabled": True})
        self.assertEqual(json.loads((self.chat_dir / "config.json").read_text(encoding="utf-8"))["skills"], {})
        self.assertEqual(self.post({"kind": "mcp", "agent": "qa-validator", "server": "chat", "enabled": False})[0], 200)
        qa = next(a for a in self.inv()["agents"] if a["id"] == "qa-validator")
        self.assertFalse(qa["mcp"][0]["enabled"])

    def test_refusals_unknown_locked_outside_role_and_bad_input(self):
        for body in ({"kind": "skill", "agent": "research-agent", "skill": "team-packaging", "enabled": True},   # not its role: cannot be added
                     {"kind": "skill", "agent": "nobody", "skill": "x", "enabled": False},
                     {"kind": "skill", "agent": "lead", "skill": "run-team", "enabled": False},                  # locked
                     {"kind": "mcp", "agent": "lead", "server": "chat", "enabled": False},                       # locked
                     {"kind": "mcp_global", "server": "chat", "enabled": False},
                     {"kind": "mcp_global", "server": "unknown", "enabled": False},
                     {"kind": "skill", "agent": "lead", "skill": "team-brief", "enabled": "no"},
                     {"kind": "other"}):
            self.assertEqual(self.post(body)[0], 400, body)
        self.assertFalse((self.chat_dir / "config.json").exists())

    def test_dispatch_state_is_read_only_and_needs_the_token(self):
        self.assertEqual(self.req("GET", "/api/dispatch", {})[0], 403)
        st, body = self.req("GET", "/api/dispatch", {"X-Token": self.tok})
        self.assertEqual(st, 200)
        self.assertEqual(sorted(json.loads(body)), ["grants", "models", "tasks", "waiting_approvals"])
        self.assertEqual(self.req("POST", "/api/dispatch", {"X-Token": self.tok, "Content-Type": "application/json"}, "{}")[0], 405)   # capabilities are never opened from the page

    def test_memory_summary_needs_token_and_never_returns_note_text(self):
        self.assertEqual(self.req("GET", "/api/memory", {})[0], 403)
        st, body = self.req("GET", "/api/memory", {"X-Token": self.tok})
        self.assertEqual(st, 200)
        d = json.loads(body)
        self.assertEqual(sorted(d), ["count", "notes", "rejected", "waiting"])
        for n in d["notes"]:
            self.assertNotIn("text", n)
        self.assertEqual(self.req("POST", "/api/memory", {"X-Token": self.tok, "Content-Type": "application/json"}, "{}")[0], 405)  # read-only

    def test_config_write_needs_token_and_matching_origin(self):
        body = {"kind": "skill", "agent": "lead", "skill": "team-brief", "enabled": False}
        self.assertEqual(self.req("POST", "/api/config", {"Content-Type": "application/json"}, json.dumps(body))[0], 403)
        self.assertEqual(self.post(body, origin=False)[0], 403)                      # a write needs a matching Origin (CSRF), same as chat
        self.assertEqual(self.post(body)[0], 200)
        h = {"X-Token": self.tok, "Origin": "http://evil.example", "Content-Type": "application/json"}
        self.assertEqual(self.req("POST", "/api/config", h, json.dumps(body))[0], 403)
        self.assertEqual(self.req("GET", "/api/config")[0], 403)


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestBusyMembers(unittest.TestCase):
    def test_names_map_to_role_ids_and_idle_ends_the_work(self):
        import server
        roles = ["backend-engineer", "qa-validator"]
        self.assertEqual(server.canon_member("qa-validator-live", roles), "qa-validator")
        self.assertEqual(server.canon_member("backend-engineer-2", roles), "backend-engineer")
        self.assertEqual(server.canon_member("team-lead", roles), "lead")
        self.assertEqual(server.canon_member("someone", roles), "someone")
        at = lambda s: f"2026-12-23T02:00:{s:02d}+00:00"
        now = server.datetime.fromisoformat(at(30)).timestamp()
        ev = [{"at": at(0), "tool": "Agent", "peer": "qa-validator"}, {"at": at(1), "tool": "Bash", "agent_type": "backend-engineer"},
              {"at": at(2), "event": "idle", "agent_type": "backend-engineer"}]
        self.assertEqual(sorted(server.busy_members(ev, now)), ["lead", "qa-validator"])      # the Lead dispatched and has not stopped
        self.assertEqual(server.busy_members(ev[:2], now), {})                                # no idle line at all: the old 60 s rule
        self.assertEqual(server.busy_members(ev, now + 3600), {})                             # capped
