"""Staff profiles: persona fields only, configuration is refused, nothing is deleted."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "staff_profiles.py"


class TestStaff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = dict(os.environ, AGENT_TEAM_STAFF_DIR=self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=self.env, cwd=cwd or ROOT, timeout=30)

    def test_create_update_show_list_retire(self):
        r = self.run_cli("create", "--team", "shop", "--id", "mai", "--name", "Mai", "--gender", "female", "--lang", "vi", "--age", "28",
                         "--title", "Sales", "--voice-engine", "vieneu", "--voice-id", "Trúc Ly", "--voice-speed", "1.1")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_cli("update", "--team", "shop", "--id", "mai", "--gender", "male", "--lang", "ja", "--voice-pitch", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        p = json.loads(self.run_cli("show", "--team", "shop", "--id", "mai").stdout)
        self.assertEqual((p["gender"], p["language"], p["name"]), ("male", "ja", "Mai"))
        self.assertEqual(p["voice"], {"engine": "vieneu", "voice_id": "Trúc Ly", "speed": 1.1, "pitch": 2.0})
        self.assertEqual(len(json.loads(self.run_cli("list", "--team", "shop").stdout)), 1)
        self.assertEqual(json.loads(self.run_cli("retire", "--team", "shop", "--id", "mai").stdout)["status"], "retired")
        self.assertTrue((Path(self.tmp.name) / "shop" / "mai.json").is_file())                     # retired, never deleted
        self.assertNotEqual(self.run_cli("create", "--team", "shop", "--id", "mai", "--name", "X", "--gender", "male", "--lang", "en").returncode, 0)

    def test_configuration_is_refused(self):
        for bad in ("--skills", "--hooks", "--tools", "--permissions", "--mcp", "--model"):
            r = self.run_cli("create", "--team", "shop", "--id", "x1", "--name", "X", "--gender", "male", "--lang", "en", bad, "a")
            self.assertNotEqual(r.returncode, 0, bad)                                              # not even an option
        d = Path(self.tmp.name) / "shop"
        d.mkdir(parents=True)
        (d / "evil.json").write_text(json.dumps({"id": "evil", "team": "shop", "name": "E", "gender": "male", "language": "en", "skills": ["x"]}))
        r = self.run_cli("show", "--team", "shop", "--id", "evil")
        self.assertEqual(r.returncode, 2)
        self.assertIn("configuration", r.stderr)

    def test_bad_values_and_secrets_and_path_tricks(self):
        base = ["create", "--team", "shop", "--id", "m2", "--name", "M", "--gender", "female", "--lang", "vi"]
        self.assertNotEqual(self.run_cli(*base, "--age", "7").returncode, 0)
        self.assertNotEqual(self.run_cli(*base, "--color", "red").returncode, 0)
        self.assertNotEqual(self.run_cli(*base, "--voice-speed", "5").returncode, 0)
        self.assertNotEqual(self.run_cli(*base, "--note", "api_key=abc123").returncode, 0)
        self.assertNotEqual(self.run_cli("create", "--team", "../x", "--id", "m", "--name", "M", "--gender", "male", "--lang", "en").returncode, 0)
        self.assertNotEqual(self.run_cli("create", "--team", "shop", "--id", "a/b", "--name", "M", "--gender", "male", "--lang", "en").returncode, 0)

    def test_roster_reads_a_team_source_inside_the_workspace(self):
        with tempfile.TemporaryDirectory() as ws:
            ag = Path(ws) / "t" / ".claude" / "agents"
            ag.mkdir(parents=True)
            (ag / "dev.md").write_text("---\nname: dev\ndescription: Writes code\ntools: Read\n---\nbody")
            r = self.run_cli("roster", "--source", "t", cwd=ws)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)[0]["id"], "dev")
            self.assertEqual(self.run_cli("roster", "--source", "/", cwd=ws).returncode, 2)


if __name__ == "__main__":
    unittest.main()
