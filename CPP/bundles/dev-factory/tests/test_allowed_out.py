"""The generator may build a team straight into the opened teams folder, never into the factory's own folder there or anywhere else in the home."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OpenedRoot(unittest.TestCase):
    def check(self, home, rel):
        code = ("import sys, json; sys.path.insert(0, 'scripts'); import generate_team as g; from pathlib import Path; import os; "
                f"print(json.dumps(g.in_opened_root(Path(os.path.realpath(os.path.expanduser({rel!r}))))))")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)}, timeout=60)
        return json.loads(r.stdout)

    def test_only_a_new_team_folder_inside_teams(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d).resolve()
            (home / ".claude" / "agent-team" / "teams").mkdir(parents=True)
            fid = json.loads((ROOT / "manifest.json").read_text())["id"]
            self.assertTrue(self.check(home, "~/.claude/agent-team/teams/meta-team"))
            self.assertFalse(self.check(home, f"~/.claude/agent-team/teams/{fid}"))
            self.assertFalse(self.check(home, f"~/.claude/agent-team/teams/{fid}/releases/x"))
            self.assertFalse(self.check(home, "~/.claude/agent-team/teams"))               # the folder itself is not a team
            self.assertFalse(self.check(home, "~/.claude/agent-team/manager/meta"))
            self.assertFalse(self.check(home, "~/elsewhere/meta"))


if __name__ == "__main__":
    unittest.main()
