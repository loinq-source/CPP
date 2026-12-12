"""Dispatch: model plan (cheapest enough model) and per-teammate capabilities opened by the dispatcher on the Lead's decision."""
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
sys.path.insert(0, str(ROOT / "web"))
import team_dispatch as td  # noqa: E402

HOOK = ROOT / ".claude" / "hooks" / "guard_grants.py"
GATE = ROOT / ".claude" / "hooks" / "check_deliverable.py"


class TestDispatchState(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reading_work_is_pinned_to_the_lowest_model(self):
        self.assertEqual(td.suggest("read"), "haiku")
        self.assertEqual(td.suggest("summarize"), "haiku")
        self.assertEqual(td.suggest("code"), "sonnet")
        self.assertEqual(td.suggest("architecture"), "opus")
        r = td.set_model("research-agent", "read", "t1", "scan the docs", b=self.b)
        self.assertTrue(r["ok"] and r["tier"] == "haiku", r)
        r = td.set_model("research-agent", "read", "t1", "just in case", tier="opus", b=self.b)
        self.assertFalse(r["ok"])                                                 # reading must not run on a bigger model
        self.assertIn("lowest", r["why"])
        r = td.set_model("backend-engineer", "code", "t2", "needs more reasoning", tier="opus", b=self.b)
        self.assertTrue(r["ok"] and r["note"].startswith("above"), r)           # allowed, recorded as above policy
        self.assertTrue(td.status(self.b)["models"]["backend-engineer"]["above_policy"])

    def test_bad_input_is_refused(self):
        self.assertFalse(td.set_model("nobody", "read", "t", "x", b=self.b)["ok"])
        self.assertFalse(td.set_model("qa-validator", "read", "bad task!", "x", b=self.b)["ok"])
        self.assertFalse(td.set_model("qa-validator", "read", "t", "", b=self.b)["ok"])
        self.assertFalse(td.set_model("qa-validator", "code", "t", "x", tier="gpt", b=self.b)["ok"])
        self.assertFalse(td.approve("qa-validator", "secrets", "t", "x", b=self.b)["ok"])         # only write / bash / web exist
        self.assertFalse(td.open_cap("qa-validator", "read-env", "t", b=self.b)["ok"])

    def test_nothing_opens_without_the_leads_approval_and_an_approval_is_used_once(self):
        r = td.open_cap("backend-engineer", "bash", "t1", b=self.b)
        self.assertFalse(r["ok"])
        self.assertIn("approval", r["why"])
        self.assertTrue(td.approve("backend-engineer", "bash", "t1", "run the tests", b=self.b)["ok"])
        self.assertFalse(td.open_cap("backend-engineer", "bash", "OTHER-task", b=self.b)["ok"])   # approval is for one task
        self.assertTrue(td.open_cap("backend-engineer", "bash", "t1", b=self.b)["ok"])
        self.assertTrue(td.is_open("backend-engineer", "bash", self.b))
        self.assertFalse(td.is_open("backend-engineer", "web", self.b))
        self.assertFalse(td.open_cap("backend-engineer", "bash", "t1", b=self.b)["ok"])            # used up

    def test_close_on_task_end_and_expiry(self):
        td.approve("qa-validator", "write", "t", "report", b=self.b)
        td.open_cap("qa-validator", "write", "t", ttl_min=5, b=self.b)
        td.approve("qa-validator", "web", "t", "docs", b=self.b)
        td.open_cap("qa-validator", "web", "t", b=self.b)
        self.assertEqual(sorted(td.close_cap("qa-validator", None, "task completed", self.b)), ["web", "write"])
        self.assertEqual(td.status(self.b)["grants"], {})
        td.approve("qa-validator", "write", "t2", "x", b=self.b)
        td.open_cap("qa-validator", "write", "t2", b=self.b)
        st = json.loads((self.b / "dispatch.json").read_text(encoding="utf-8"))
        st["grants"]["qa-validator"]["write"]["expires"] = 1                                      # long past
        (self.b / "dispatch.json").write_text(json.dumps(st), encoding="utf-8")
        self.assertFalse(td.is_open("qa-validator", "write", self.b))

    def test_report_lists_models_and_the_log(self):
        td.set_model("research-agent", "read", "t1", "scan", b=self.b)
        td.approve("research-agent", "web", "t1", "sources", b=self.b)
        td.open_cap("research-agent", "web", "t1", b=self.b)
        td.close_cap("research-agent", None, "task completed", self.b)
        md = td.report(self.b)
        for needle in ("| research-agent | haiku |", "approved", "opened", "closed", "task completed", "every capability is closed"):
            self.assertIn(needle, md)


class TestHooks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name) / "chat"
        self.b.mkdir()
        self.ws = Path(self.tmp.name) / "ws"
        self.ws.mkdir()
        self.env = dict(os.environ, AGENT_TEAM_CHAT_DIR=str(self.b), AGENT_TEAM_WORKSPACE=str(self.ws), CLAUDE_PROJECT_DIR=str(ROOT))

    def tearDown(self):
        self.tmp.cleanup()

    def gate(self, tool, agent=None, **ti):
        ev = {"tool_name": tool, "tool_input": ti}
        if agent:
            ev["agent_type"] = agent
        r = subprocess.run([sys.executable, "-X", "utf8", str(HOOK)], input=json.dumps(ev).encode("utf-8"), capture_output=True, env=self.env, timeout=60)
        return r.returncode, r.stderr.decode("utf-8", "replace")

    def test_closed_capabilities_block_a_teammate_but_never_the_lead(self):
        for tool, ti in (("Write", {"file_path": "results/x/notes.md"}), ("Edit", {"file_path": "results/x/a.py"}),
                         ("Bash", {"command": "python3 -m pytest"}), ("WebFetch", {"url": "https://example.com"}), ("WebSearch", {"query": "q"})):
            rc, err = self.gate(tool, "backend-engineer", **ti)
            self.assertEqual(rc, 2, (tool, err))
            self.assertIn("closed", err)
            self.assertEqual(self.gate(tool, None, **ti)[0], 0, tool)                 # the Lead is not gated here
        for tool in ("Read", "Grep", "Glob", "Skill"):
            self.assertEqual(self.gate(tool, "backend-engineer", file_path="results/a.md")[0], 0, tool)

    def test_teammates_can_always_write_their_own_report_and_memory_notes(self):
        self.assertEqual(self.gate("Write", "qa-validator", file_path="results/qa-validator.md")[0], 0)
        self.assertEqual(self.gate("Write", "qa-validator", file_path="results/memory/inbox/qa-validator-x.md")[0], 0)
        self.assertEqual(self.gate("Write", "qa-validator", file_path="results/backend-engineer.md")[0], 2)        # someone else's report
        self.assertEqual(self.gate("Write", "qa-validator", file_path="results/memory/inbox/../notes/x.md")[0], 2)

    def test_open_then_complete_closes(self):
        td.approve("backend-engineer", "bash", "t1", "tests", b=self.b)
        td.open_cap("backend-engineer", "bash", "t1", b=self.b)
        self.assertEqual(self.gate("Bash", "backend-engineer", command="python3 -m pytest")[0], 0)
        self.assertEqual(self.gate("Write", "backend-engineer", file_path="results/a.py")[0], 2)    # only bash was opened
        # the quality gate lets the finished teammate go and closes its capabilities
        ev = json.dumps({"teammate_name": "backend-engineer"}).encode()
        env = dict(self.env, CLAUDE_PROJECT_DIR=str(self.ws))
        (self.ws / "results").mkdir()
        (self.ws / "results" / "backend-engineer.md").write_text("# r\n## Evidence\nlog\n## Not done\nNone\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "utf8", str(GATE)], input=ev, capture_output=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.gate("Bash", "backend-engineer", command="python3 -m pytest")[0], 2)  # closed again

    def test_who_may_run_which_dispatch_command(self):
        approve = "python3 scripts/team_dispatch.py approve --agent qa-validator --cap web --task t --why ok"
        opn = "python3 scripts/team_dispatch.py open --agent qa-validator --cap web --task t"
        status = "python3 scripts/team_dispatch.py status"
        self.assertEqual(self.gate("Bash", "dispatcher", command=approve)[0], 2)                     # the dispatcher cannot approve
        self.assertEqual(self.gate("Bash", "qa-validator", command=approve)[0], 2)
        self.assertEqual(self.gate("Bash", None, command=approve)[0], 0)                              # the Lead can
        self.assertEqual(self.gate("Bash", "dispatcher", command=opn)[0], 0)
        self.assertEqual(self.gate("Bash", "qa-validator", command=opn)[0], 2)                       # nobody else opens
        self.assertEqual(self.gate("Bash", "qa-validator", command="python3 scripts/team_dispatch.py model --agent a --kind read --task t --why x")[0], 2)
        self.assertEqual(self.gate("Bash", "dispatcher", command="python3 scripts/team_memory.py search x")[0], 0)
        self.assertEqual(self.gate("Bash", "dispatcher", command="ls")[0], 2)                         # the dispatcher runs only the two scripts
        self.assertEqual(self.gate("Write", "dispatcher", file_path="results/dossier-j.md")[0], 0)

    def test_mcp_curator_runs_only_its_own_scripts(self):
        self.assertEqual(self.gate("Bash", "mcp-curator", command="python3 scripts/mcp_broker.py recommend --agent qa-validator")[0], 0)
        self.assertEqual(self.gate("Bash", "mcp-curator", command="python3 scripts/team_memory.py search x")[0], 0)
        self.assertEqual(self.gate("Bash", "mcp-curator", command="ls")[0], 2)
        self.assertEqual(self.gate("Bash", "mcp-curator", command="python3 scripts/team_dispatch.py open --agent a --cap bash --task t")[0], 2)

    def test_a_broken_event_never_blocks(self):
        r = subprocess.run([sys.executable, "-X", "utf8", str(HOOK)], input=b"not json", capture_output=True, env=self.env, timeout=60)
        self.assertEqual(r.returncode, 0)


class TestWiring(unittest.TestCase):
    def read(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_dispatcher_is_a_teammate_with_its_own_skills_and_no_nesting(self):
        t = self.read(".claude/agents/dispatcher.md")
        self.assertIn("skills: work-dispatch, cost-and-access", t)
        self.assertIn("Bash", t.split("---")[1])
        self.assertNotIn("Agent", [x.strip() for x in [l for l in t.splitlines() if l.startswith("tools:")][0][6:].split(",")])
        for sk in ("work-dispatch", "cost-and-access"):
            self.assertTrue((ROOT / ".claude" / "skills" / sk / "SKILL.md").is_file())
            self.assertTrue((ROOT / "tests" / "skills" / "dispatcher" / sk / "cases.json").is_file())

    def test_settings_wire_the_gate_and_keep_the_state_files_out_of_tool_writes(self):
        s = json.loads(self.read(".claude/team.settings.json"))
        cmds = json.dumps(s["hooks"]["PreToolUse"])
        self.assertIn("guard_grants.py", cmds)
        self.assertIn("Write(./.chat/**)", s["permissions"]["deny"])
        self.assertIn("Edit(./.chat/**)", s["permissions"]["deny"])
        self.assertIn("Bash(python3 scripts/team_dispatch.py *)", s["permissions"]["allow"])

    def test_policy_and_lead_instructions(self):
        p = json.loads(self.read("config/model-policy.json"))
        for k in p["strict_lowest"]:
            self.assertEqual(p["kinds"][k], "haiku", k)
        c = self.read("CLAUDE.md")
        self.assertIn("exactly nine teammates", c)
        self.assertIn("team_dispatch.py approve", c)
        self.assertIn("lowest model", c)

    def test_page_shows_the_dispatcher_and_its_state(self):
        h = self.read("web/static/index.html")
        for n in ('id:"dispatcher"', "POS.dispatcher", "/api/dispatch", "caps_open", "Quân"):
            self.assertIn(n, h, n)


if __name__ == "__main__":
    unittest.main()
