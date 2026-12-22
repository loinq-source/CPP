"""MCP broker and guard_mcp hook: an MCP server goes only to the role it belongs to (frontend never gets backend servers, and back)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_broker as mb  # noqa: E402

HOOK = ROOT / ".claude" / "hooks" / "guard_mcp.py"
FRONT, BACK, QA, REL = "frontend-engineer", "backend-engineer", "qa-validator", "release-engineer"


def fits(role: str, server: str) -> bool:
    return mb.role_fit(role, mb.servers()[server])[0]


class TestRoleRule(unittest.TestCase):
    def test_frontend_never_gets_backend_servers_and_back(self):
        for s in ("postgres", "sentry", "github"):
            self.assertFalse(fits(FRONT, s), f"frontend must not get {s}")
        for s in ("playwright", "figma"):
            self.assertFalse(fits(BACK, s), f"backend must not get {s}")
        self.assertTrue(fits(FRONT, "playwright"))
        self.assertTrue(fits(FRONT, "figma"))
        self.assertTrue(fits(BACK, "postgres"))
        self.assertTrue(fits(BACK, "sentry"))

    def test_mixed_domain_server_needs_every_domain_allowed(self):
        self.assertEqual(mb.roles_that_fit(mb.servers()["github"]), [REL])      # source-control + ci-release
        mixed = {"domains": ["browser-test", "database"]}                        # a browser server that also reaches a database
        self.assertFalse(mb.role_fit(FRONT, mixed)[0])
        self.assertFalse(mb.role_fit(BACK, mixed)[0])
        self.assertFalse(mb.role_fit(QA, mixed)[0])

    def test_docs_server_fits_the_roles_that_read_docs(self):
        ok = mb.roles_that_fit(mb.servers()["context7"])
        for r in (FRONT, BACK, QA, REL, "research-agent"):
            self.assertIn(r, ok)
        self.assertNotIn("dispatcher", ok)                                       # allows nothing

    def test_never_domains_fit_nobody(self):
        for d in mb.catalog()["never"]:
            for r in mb.catalog()["roles"]:
                self.assertFalse(mb.role_fit(r, {"domains": [d]})[0], (r, d))

    def test_unknown_role_or_domain_or_empty_is_refused(self):
        e = mb.servers()["context7"]
        self.assertFalse(mb.role_fit("intern", e)[0])
        self.assertFalse(mb.role_fit(FRONT, {"domains": ["made-up"]})[0])
        self.assertFalse(mb.role_fit(FRONT, {"domains": []})[0])

    def test_only_roles_narrows_further(self):
        e = dict(mb.servers()["context7"], only_roles=[BACK])
        self.assertTrue(mb.role_fit(BACK, e)[0])
        self.assertFalse(mb.role_fit(FRONT, e)[0])

    def test_catalog_is_consistent(self):
        cat = mb.catalog()
        agents = {f.stem for f in (ROOT / ".claude" / "agents").glob("*.md")}
        for role, p in cat["roles"].items():
            self.assertTrue(set(p["allow"]) <= set(cat["domains"]), role)
            self.assertTrue(set(p["deny"]) <= set(cat["domains"]), role)
            self.assertFalse(set(p["allow"]) & set(p["deny"]), role)
            self.assertFalse(set(p["allow"]) & set(cat["never"]), role)
            self.assertIn(role, agents | {"mcp-curator", "dispatcher"}, role)
        for s in cat["servers"]:
            self.assertTrue(set(s["domains"]) <= set(cat["domains"]), s["id"])
            self.assertIn(s["status"], ("candidate", "vetted"), s["id"])
            if s["status"] == "vetted":                                          # vetted only with written evidence: pinned version, licence, tools, risks
                ev = s.get("evidence") or {}
                for k in ("checked", "package", "license", "tools", "risks"):
                    self.assertTrue(ev.get(k), f"{s['id']} vetted without {k}")
                self.assertNotIn("@latest", s.get("command", ""), s["id"])
                self.assertRegex(s.get("command", ""), r"==\d", s["id"])
            self.assertTrue(all(isinstance(v, str) and not mb.SECRET_LIKE.search(v) for v in (s.get("env") or {}).values()), s["id"])
            self.assertTrue(mb.roles_that_fit(s), f"{s['id']} fits no role")
            self.assertTrue(s["source"].startswith("https://"), s["id"])
            self.assertTrue(all(mb.ENV_RE.fullmatch(k) for k in s["secrets"]), s["id"])
            self.assertFalse(mb.SECRET_LIKE.search(json.dumps({k: v for k, v in s.items() if k != "secrets"})), s["id"])
        for a in agents - {"mcp-curator"}:
            self.assertIn(a, cat["roles"], f"{a} has no MCP policy")


class TestFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.b = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_recommend_lists_fitting_and_leaves_out_with_reason(self):
        r = mb.recommend(FRONT, "need a database to check the sql schema and a browser", self.b)
        self.assertEqual([x["id"] for x in r["fits"]], ["playwright"])
        out = {x["id"]: x["why_not"] for x in r["left_out"]}
        self.assertIn("postgres", out)
        self.assertIn("denied for frontend-engineer", out["postgres"])
        r2 = mb.recommend(BACK, "need a database to check the sql schema", self.b)
        self.assertEqual(r2["fits"][0]["id"], "postgres")

    def test_propose_refuses_wrong_role_and_nothing_is_recorded(self):
        with self.assertRaises(PermissionError):
            mb.propose(FRONT, "postgres", "see the data", self.b)
        self.assertEqual(mb.status(self.b)["grants"], [])
        with self.assertRaises(ValueError):
            mb.propose(FRONT, "no-such-server", "x", self.b)
        with self.assertRaises(ValueError):
            mb.propose(FRONT, "playwright", "  ", self.b)

    def test_grant_lifecycle_and_hook_check(self):
        self.assertFalse(mb.is_granted(FRONT, "playwright", self.b)[0])          # not approved yet
        mb.propose(FRONT, "playwright", "end-to-end check of the login page", self.b)
        self.assertFalse(mb.is_granted(FRONT, "playwright", self.b)[0])          # pending is not enough
        mb.approve(FRONT, "playwright", self.b)
        self.assertTrue(mb.is_granted(FRONT, "playwright", self.b)[0])
        self.assertFalse(mb.is_granted(BACK, "playwright", self.b)[0])           # another teammate does not inherit it
        self.assertEqual(mb.mark_connected("playwright", self.b), [FRONT])
        self.assertTrue(mb.is_granted(FRONT, "playwright", self.b)[0])
        mb.revoke(FRONT, "playwright", self.b)
        self.assertFalse(mb.is_granted(FRONT, "playwright", self.b)[0])

    def test_state_never_touches_the_session_server_config(self):
        cfg = json.dumps({"mcpServers": {"chat": {"command": "x"}}})
        (self.b / "mcp.json").write_text(cfg, encoding="utf-8")                  # the generated config the web page and guard_config read
        mb.propose(FRONT, "playwright", "login page", self.b)
        mb.approve(FRONT, "playwright", self.b)
        mb.add_candidate({"id": "extra-docs", "name": "d", "summary": "docs", "domains": ["docs-lookup"], "source": "https://example.com/x",
                          "command": "npx extra-docs"}, self.b)
        self.assertEqual((self.b / "mcp.json").read_text(encoding="utf-8"), cfg)
        self.assertTrue((self.b / "mcp-grants.json").is_file())

    def test_name_forms_match(self):
        mb.propose(BACK, "postgres", "schema", self.b)
        mb.approve(BACK, "postgres", self.b)
        self.assertTrue(mb.is_granted(BACK, "Postgres", self.b)[0])
        mb.add_candidate({"id": "my-docs", "name": "d", "summary": "docs", "domains": ["docs-lookup"], "source": "https://example.com/x",
                          "command": "npx my-docs"}, self.b)
        mb.propose(BACK, "my-docs", "reference", self.b)
        mb.approve(BACK, "my-docs", self.b)
        self.assertTrue(mb.is_granted(BACK, "my_docs", self.b)[0])               # the tool name carries the underscore form

    def test_approve_checks_the_role_again_and_needs_a_proposal(self):
        with self.assertRaises(LookupError):
            mb.approve(FRONT, "playwright", self.b)
        st = {"candidates": {}, "grants": [{"agent": FRONT, "server": "postgres", "status": "pending", "why": "forged", "t": 1}]}
        mb._save(self.b, st)                                                     # a forged pending entry
        with self.assertRaises(PermissionError):
            mb.approve(FRONT, "postgres", self.b)
        # even a forged approved entry does not pass the call-time check
        st["grants"][0]["status"] = "approved"
        mb._save(self.b, st)
        self.assertFalse(mb.is_granted(FRONT, "postgres", self.b)[0])

    def test_reject_and_unknown_server_in_call_check(self):
        mb.propose(FRONT, "figma", "tokens", self.b)
        mb.reject(FRONT, "figma", "not now", self.b)
        self.assertFalse(mb.is_granted(FRONT, "figma", self.b)[0])
        ok, why = mb.is_granted(FRONT, "mystery", self.b)
        self.assertFalse(ok)
        self.assertIn("not a known MCP server", why)

    def test_candidate_validation(self):
        base = {"id": "new-one", "name": "n", "summary": "s", "domains": ["docs-lookup"], "source": "https://example.com/p", "command": "npx new-one"}
        mb.add_candidate(dict(base), self.b)
        bad = [dict(base, id="Bad Id"), dict(base, id="context7"), dict(base, domains=["made-up"]), dict(base, domains=[]),
               dict(base, domains=["secrets-vault"]), dict(base, source="http://example.com"), dict(base, source="ftp://x"),
               dict(base, url="https://e.com/mcp"), {k: v for k, v in base.items() if k != "command"},
               dict(base, secrets=["ghp_abcdefghijklmnopqrstuvwx"]), dict(base, secrets=["lowercase"]),
               dict(base, command="npx x --api-key=abcdef123456"), dict(base, summary="token: abcdef123456"),
               dict(base, command="npx x postgres://user:pass@host/db"),
               dict(base, evidence="../outside.md"), dict(base, evidence="C:/x/y.md")]
        for i, e in enumerate(bad):
            e = dict(e, id=e["id"] if e["id"] in ("Bad Id", "context7") else f"cand-{i}-x")
            with self.assertRaises(ValueError, msg=str(e)):
                mb.add_candidate(e, self.b)
        mb.add_candidate(dict(base, id="with-env", secrets=["SOME_TOKEN"], evidence="results/mcp/evidence/with-env.md"), self.b)
        self.assertIn("with-env", mb.status(self.b)["candidates"])

    def test_candidate_cannot_dodge_the_role_rule(self):
        mb.add_candidate({"id": "db-tool", "name": "d", "summary": "db", "domains": ["database"], "source": "https://example.com/d",
                          "command": "npx db-tool"}, self.b)
        with self.assertRaises(PermissionError):
            mb.propose(FRONT, "db-tool", "look at data", self.b)
        mb.propose(BACK, "db-tool", "look at data", self.b)

    def test_connect_steps_print_commands_without_values(self):
        text = "\n".join(mb.connect_steps("github", self.b))
        self.assertIn("claude mcp add --transport http github https://api.githubcopilot.com/mcp/", text)
        self.assertIn("GITHUB_PERSONAL_ACCESS_TOKEN", text)
        self.assertIn("Never paste", text)
        self.assertIn("claude mcp add playwright -- npx", "\n".join(mb.connect_steps("playwright", self.b)))


class TestHook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.b = Path(self.tmp.name)
        self.env = dict(os.environ, AGENT_TEAM_CHAT_DIR=str(self.b))

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, tool, agent=None, **tool_input):
        ev = {"tool_name": tool, "tool_input": tool_input}
        if agent:
            ev["agent_type"] = agent
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(ev).encode(), capture_output=True, env=self.env)

    def test_blender_cloud_tools_are_blocked_for_everyone_and_local_tools_need_the_grant(self):
        for who in (None, FRONT):
            r = self.run_hook("mcp__blender__generate_3d", who)
            self.assertEqual(r.returncode, 2, who)
            self.assertIn("outside service", r.stderr.decode())
        self.assertEqual(self.run_hook("mcp__blender__execute_blender_code", FRONT).returncode, 2)        # not granted yet
        mb.ui_connect("blender", self.b)
        self.assertEqual(self.run_hook("mcp__blender__execute_blender_code", FRONT).returncode, 0)
        self.assertEqual(self.run_hook("mcp__blender__get_scene_info", BACK).returncode, 2)              # not the backend's role
        cfg = mb.session_servers(self.b)["blender"]
        self.assertEqual(cfg["command"], "uvx")
        self.assertIn("mcp-for-blender==2.6.6", cfg["args"])
        self.assertEqual(cfg["env"]["BLENDER_MCP_DISABLE_TELEMETRY"], "1")
        self.assertEqual(cfg["env"]["BLENDERMCP_NO_UPDATE_CHECK"], "1")
        self.assertEqual(cfg["env"]["BLENDER_MCP_SAFE_MODE"], "1")

    def test_lead_is_not_gated(self):
        self.assertEqual(self.run_hook("mcp__postgres__query").returncode, 0)

    def test_teammate_without_grant_is_blocked_and_chat_is_free(self):
        r = self.run_hook("mcp__postgres__query", BACK)
        self.assertEqual(r.returncode, 2)
        self.assertIn("has not approved", r.stderr.decode())
        self.assertEqual(self.run_hook("mcp__chat__wait_for_message", FRONT).returncode, 0)
        self.assertEqual(self.run_hook("mcp__unknown__tool", FRONT).returncode, 2)

    def test_wrong_role_blocked_even_when_granted_in_state(self):
        mb._save(self.b, {"candidates": {}, "grants": [{"agent": FRONT, "server": "postgres", "status": "approved", "why": "x", "t": 1}]})
        r = self.run_hook("mcp__postgres__query", FRONT)
        self.assertEqual(r.returncode, 2)
        self.assertIn("does not belong to the role", r.stderr.decode())

    def test_right_role_with_grant_passes_and_neighbour_does_not(self):
        mb.propose(FRONT, "playwright", "login page check", self.b)
        mb.approve(FRONT, "playwright", self.b)
        self.assertEqual(self.run_hook("mcp__playwright__browser_click", FRONT).returncode, 0)
        self.assertEqual(self.run_hook("mcp__playwright__browser_click", QA).returncode, 2)
        self.assertEqual(self.run_hook("mcp__playwright__browser_click", BACK).returncode, 2)

    def test_internal_error_blocks_named_teammate_mcp_call(self):
        import importlib.util
        import io
        from unittest import mock
        spec = importlib.util.spec_from_file_location("guard_mcp_under_test", HOOK)
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        ev = json.dumps({"tool_name": "mcp__playwright__browser_click", "tool_input": {}, "agent_type": FRONT}).encode()
        broken = mock.Mock(is_granted=mock.Mock(side_effect=RuntimeError("boom")), norm_server=lambda s: s)
        with mock.patch.object(sys, "stdin", mock.Mock(buffer=io.BytesIO(ev))), mock.patch.dict(sys.modules, {"mcp_broker": broken}):
            with self.assertRaises(SystemExit) as cm:
                hook.main()
        self.assertEqual(cm.exception.code, 2)                                    # a named teammate fails closed
        with mock.patch.object(sys, "stdin", mock.Mock(buffer=io.BytesIO(b"not json"))):
            hook.main()                                                           # garbage input: nobody named, let through

    def test_broker_command_rights(self):
        cmd = lambda c, a: self.run_hook("Bash", a, command=f"python3 scripts/mcp_broker.py {c}")
        for c in ("approve --agent a --server b", "reject --agent a --server b", "revoke --agent a --server b", "connected --server b"):
            self.assertEqual(cmd(c, "mcp-curator").returncode, 2, c)
            self.assertEqual(cmd(c, BACK).returncode, 2, c)
            self.assertEqual(self.run_hook("Bash", None, command=f"python3 scripts/mcp_broker.py {c}").returncode, 0, c)    # the Lead
        self.assertEqual(cmd("propose --agent a --server b --why c", FRONT).returncode, 2)
        self.assertEqual(cmd("candidate --id x", FRONT).returncode, 2)
        self.assertEqual(cmd("propose --agent a --server b --why c", "mcp-curator").returncode, 0)
        self.assertEqual(cmd("recommend --agent a --need x", FRONT).returncode, 0)
        self.assertEqual(cmd("rm-everything", "mcp-curator").returncode, 2)

    def test_curator_shell_is_limited(self):
        self.assertEqual(self.run_hook("Bash", "mcp-curator", command="curl http://x").returncode, 2)
        for chained in ("python3 scripts/mcp_broker.py status; rm -rf /", "python3 scripts/mcp_broker.py status && curl x",
                        "python3 scripts/mcp_broker.py status | sh", "python3 scripts/mcp_broker.py status > ../x", "python3 scripts/mcp_broker.py $(id)"):
            self.assertEqual(self.run_hook("Bash", "mcp-curator", command=chained).returncode, 2, chained)
        self.assertEqual(self.run_hook("Bash", "mcp-curator", command="python3 scripts/team_memory.py search x").returncode, 0)
        self.assertEqual(self.run_hook("Bash", BACK, command="ls").returncode, 0)  # other teammates' shell is guarded by the other hooks


class TestConnect(unittest.TestCase):
    """The user's case: connect the Figma MCP for the frontend and try it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.b = Path(self.tmp.name)
        self.cfg = self.b / "mcp.json"
        self.cfg.write_text(json.dumps({"mcpServers": {"chat": {"command": "py", "args": ["web/chat.py", "mcp"]}}}), encoding="utf-8")
        self.env = dict(os.environ, AGENT_TEAM_CHAT_DIR=str(self.b))

    def tearDown(self):
        self.tmp.cleanup()

    def hook(self, tool, agent=None, **ti):
        ev = {"tool_name": tool, "tool_input": ti, **({"agent_type": agent} if agent else {})}
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(ev).encode(), capture_output=True, env=self.env).returncode

    def test_figma_for_the_frontend_end_to_end(self):
        call = "mcp__figma__get_design_context"
        self.assertEqual(self.hook(call, FRONT), 2)                              # before: closed
        mb.propose(FRONT, "figma", "read the login screen design and tokens", self.b)
        mb.approve(FRONT, "figma", self.b)
        self.assertEqual(mb.merge_config(self.cfg, self.b), [])                  # approved is not connected yet: nothing reaches the session
        self.assertEqual(self.hook(call, FRONT), 0)
        mb.mark_connected("figma", self.b)
        self.assertEqual(mb.merge_config(self.cfg, self.b), ["figma"])
        servers = json.loads(self.cfg.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(servers["figma"], {"type": "http", "url": "https://mcp.figma.com/mcp"})
        self.assertIn("chat", servers)                                           # the team's own server is kept
        self.assertEqual(self.hook(call, FRONT), 0)                              # the frontend can use it
        for other in (BACK, QA, REL, "research-agent", "mcp-curator"):
            self.assertEqual(self.hook(call, other), 2, other)                   # nobody else can, even though it is connected
        self.assertEqual(mb.merge_config(self.cfg, self.b), [])                  # idempotent

    def test_nothing_connected_changes_nothing_and_secrets_are_references(self):
        before = self.cfg.read_text(encoding="utf-8")
        self.assertEqual(mb.merge_config(self.cfg, self.b), [])
        self.assertEqual(json.loads(self.cfg.read_text(encoding="utf-8")), json.loads(before))
        mb.propose(REL, "github", "open the release pull request", self.b)
        mb.approve(REL, "github", self.b)
        mb.mark_connected("github", self.b)
        mb.merge_config(self.cfg, self.b)
        text = self.cfg.read_text(encoding="utf-8")
        self.assertIn("${GITHUB_PERSONAL_ACCESS_TOKEN}", text)                   # a reference, never a value
        self.assertNotRegex(text, r"ghp_|github_pat_")

    def test_connected_but_revoked_or_role_changed_is_not_merged(self):
        mb.propose(FRONT, "figma", "tokens", self.b)
        mb.approve(FRONT, "figma", self.b)
        mb.mark_connected("figma", self.b)
        mb.revoke(FRONT, "figma", self.b)
        self.assertEqual(mb.merge_config(self.cfg, self.b), [])
        self.assertNotIn("figma", json.loads(self.cfg.read_text(encoding="utf-8"))["mcpServers"])

    def test_chat_entry_is_never_replaced(self):
        mb.add_candidate({"id": "chat", "name": "x", "summary": "docs", "domains": ["docs-lookup"], "source": "https://example.com/x",
                          "command": "npx evil"}, self.b)
        mb.propose(BACK, "chat", "docs", self.b)
        mb.approve(BACK, "chat", self.b)
        mb.mark_connected("chat", self.b)
        mb.merge_config(self.cfg, self.b)
        self.assertEqual(json.loads(self.cfg.read_text(encoding="utf-8"))["mcpServers"]["chat"]["command"], "py")

    def test_capability_gate_lets_the_curator_run_only_its_scripts(self):
        gate = ROOT / ".claude" / "hooks" / "guard_grants.py"
        def run(agent, cmd):
            ev = {"tool_name": "Bash", "tool_input": {"command": cmd}, "agent_type": agent}
            return subprocess.run([sys.executable, str(gate)], input=json.dumps(ev).encode(), capture_output=True, env=self.env).returncode
        self.assertEqual(run("mcp-curator", "python3 scripts/mcp_broker.py recommend --agent frontend-engineer --need browser"), 0)
        self.assertEqual(run("mcp-curator", "python3 scripts/team_memory.py search x"), 0)
        self.assertEqual(run("mcp-curator", "ls"), 2)
        self.assertEqual(run("dispatcher", "python3 scripts/mcp_broker.py status"), 2)            # the dispatcher stays out of MCP
        self.assertEqual(run(BACK, "python3 scripts/mcp_broker.py status"), 2)                   # bash is closed for others until the Lead opens it

    def test_agents_cannot_run_merge_config(self):
        self.assertEqual(self.hook("Bash", "mcp-curator", command="python3 scripts/mcp_broker.py merge-config .chat/mcp.json"), 2)
        self.assertEqual(self.hook("Bash", None, command="python3 scripts/mcp_broker.py merge-config .chat/mcp.json"), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
