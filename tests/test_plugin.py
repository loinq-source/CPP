"""Claude Code plugin packaging: structure, no-leader rule, and hook behaviour in plugin mode."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging"))
import build_plugin  # noqa: E402

AGENTS = ["research-agent", "skill-engineer", "team-architect", "backend-engineer", "frontend-engineer",
          "qa-validator", "release-engineer"]


class TestPlugin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="plug-"))
        cls.out = cls.tmp / "mk"
        cls.info = build_plugin.build(cls.out, "python")
        cls.plug = cls.out / "plugins" / "dev-factory"

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_structure(self):
        self.assertEqual(sorted(p.stem for p in (self.plug / "agents").glob("*.md")), sorted(AGENTS))
        self.assertEqual(len(list((self.plug / "skills").glob("*/SKILL.md"))), 12)
        self.assertTrue((self.plug / ".claude-plugin" / "plugin.json").is_file())
        self.assertTrue((self.out / ".claude-plugin" / "marketplace.json").is_file())
        self.assertFalse((self.plug / "CLAUDE.md").exists())  # not loaded by plugins; lead ships as a skill

    def test_no_leader_agent_and_lead_is_a_skill(self):
        self.assertFalse(any("leader" in p.name for p in (self.plug / "agents").iterdir()))
        lead = (self.plug / "skills" / "team-lead" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: team-lead", lead)
        self.assertIn("KHÔNG phải một teammate", lead)

    def test_manifest_and_marketplace(self):
        pj = json.loads((self.plug / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual((pj["name"], pj["version"]), ("dev-factory", "1.0.0"))
        self.assertFalse(pj["name"].startswith(("claude-", "anthropic-")))
        mk = json.loads((self.out / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(mk["plugins"][0]["source"], "./plugins/dev-factory")

    def test_agent_frontmatter_has_only_name_and_description(self):
        for a in AGENTS:
            head = (self.plug / "agents" / f"{a}.md").read_text(encoding="utf-8").split("---")[1]
            self.assertEqual({l.split(":")[0] for l in head.strip().splitlines()}, {"name", "description"}, a)

    def test_hooks_json_shape_and_plugin_mode_flag(self):
        h = json.loads((self.plug / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        cmds = [x["command"] for ev in h.values() for m in ev for x in m["hooks"]]
        self.assertEqual(len(cmds), 3)
        for c in cmds:
            self.assertIn("${CLAUDE_PLUGIN_ROOT}", c)
            self.assertTrue(c.endswith("--plugin-mode"))
            self.assertTrue((self.plug / "hooks" / c.split("/hooks/")[1].split('"')[0]).is_file())

    def test_hooks_are_noop_outside_a_factory_session(self):
        env = {k: v for k, v in os.environ.items() if k != "AGENT_TEAM_WORKSPACE"}
        for script, ev in (("guard_paths.py", {"tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}}),
                           ("guard_bash.py", {"tool_name": "Bash", "tool_input": {"command": "sudo rm -rf /"}})):
            r = subprocess.run([sys.executable, str(self.plug / "hooks" / script), "--plugin-mode"],
                               input=json.dumps(ev), capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(r.returncode, 0, script)

    def test_hooks_still_block_inside_a_factory_session(self):
        home = Path(tempfile.mkdtemp(dir=self.tmp))
        ws = home / "proj"
        ws.mkdir()
        env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "AGENT_TEAM_WORKSPACE": str(ws)}
        for script, ev in (("guard_paths.py", {"tool_name": "Read", "tool_input": {"file_path": str(home / "x.txt")}}),
                           ("guard_bash.py", {"tool_name": "Bash", "tool_input": {"command": "sudo ls"}})):
            r = subprocess.run([sys.executable, str(self.plug / "hooks" / script), "--plugin-mode"],
                               input=json.dumps(ev), capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(r.returncode, 2, script)

    def test_without_flag_missing_workspace_still_fails_closed(self):
        env = {k: v for k, v in os.environ.items() if k != "AGENT_TEAM_WORKSPACE"}
        r = subprocess.run([sys.executable, str(self.plug / "hooks" / "guard_paths.py")],
                           input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": "a"}}),
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 2)

    @unittest.skipUnless(shutil.which("claude"), "claude CLI not available")
    def test_claude_plugin_validate(self):
        for target in (self.out, self.plug):
            r = subprocess.run(["claude", "plugin", "validate", str(target)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-400:])

    def test_checked_in_plugin_is_up_to_date(self):
        regen = Path(tempfile.mkdtemp(dir=self.tmp)) / "marketplace"
        build_plugin.build(regen, "python3")
        committed = ROOT / "marketplace"
        if not committed.is_dir():
            self.skipTest("marketplace/ not generated")
        a = {p.relative_to(regen).as_posix(): p.read_bytes() for p in regen.rglob("*") if p.is_file()}
        b = {p.relative_to(committed).as_posix(): p.read_bytes() for p in committed.rglob("*") if p.is_file()}
        self.assertEqual(sorted(a), sorted(b))
        self.assertEqual([k for k in a if a[k] != b[k]], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
