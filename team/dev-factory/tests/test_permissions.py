"""Permission requests answered on the chat page: the bridge only ever carries the user's own click, and falls back to the terminal otherwise."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "web"))
import permissions  # noqa: E402

HOOK = ROOT / ".claude" / "hooks" / "permission_bridge.py"


def run_hook(chat_dir, event):
    env = {**os.environ, "AGENT_TEAM_CHAT_DIR": str(chat_dir)}
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True, timeout=60, env=env)


class Permissions(unittest.TestCase):
    def test_summary_is_short_and_masked_and_never_shows_file_contents(self):
        s = permissions.summary("Bash", {"command": "curl -H 'Authorization: Bearer abcdefghijklmnopqrstuvwxyz' x && deploy --token=hunter2hunter2"})
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz", s)
        self.assertNotIn("hunter2hunter2", s)
        self.assertIn("[masked]", s)
        self.assertEqual(permissions.summary("Write", {"file_path": "/w/a.py", "content": "SECRET BODY"}), "/w/a.py")
        self.assertLessEqual(len(permissions.summary("Bash", {"command": "x" * 5000})), 502)

    def test_answer_only_once_and_only_while_pending(self):
        with tempfile.TemporaryDirectory() as d:
            b = Path(d)
            rid = permissions.create(b, "Bash", {"command": "ls"}, "backend-engineer")
            self.assertEqual([r["id"] for r in permissions.pending(b)], [rid])
            self.assertFalse(permissions.answer(b, rid, "maybe"))
            self.assertFalse(permissions.answer(b, "../../etc/passwd", "allow"))
            self.assertTrue(permissions.answer(b, rid, "allow"))
            self.assertFalse(permissions.answer(b, rid, "deny"))        # the first click stands
            self.assertEqual(permissions.pending(b), [])

    def test_hook_is_silent_when_the_page_is_not_open(self):
        with tempfile.TemporaryDirectory() as d:
            r = run_hook(d, {"tool_name": "Bash", "tool_input": {"command": "ls"}})
            self.assertEqual((r.returncode, r.stdout), (0, ""))
            self.assertEqual(permissions.pending(Path(d)), [])

    def test_hook_carries_the_click_of_the_user(self):
        for click, expect in (("allow", "allow"), ("deny", "deny")):
            with tempfile.TemporaryDirectory() as d:
                b = Path(d)
                permissions.touch_seen(b)
                def user():
                    for _ in range(100):
                        permissions.touch_seen(b)
                        p = permissions.pending(b)
                        if p:
                            permissions.answer(b, p[0]["id"], click)
                            return
                        time.sleep(0.1)
                t = threading.Thread(target=user)
                t.start()
                r = run_hook(b, {"tool_name": "Bash", "tool_input": {"command": "ls"}, "agent_type": "qa-validator"})
                t.join()
                out = json.loads(r.stdout)["hookSpecificOutput"]
                self.assertEqual(out["hookEventName"], "PermissionRequest")
                self.assertEqual(out["decision"]["behavior"], expect)

    def test_hook_never_answers_by_itself(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run_hook(d, "not json").stdout, "")
            self.assertEqual(subprocess.run([sys.executable, str(HOOK)], input="{bad", capture_output=True, text=True).stdout, "")


if __name__ == "__main__":
    unittest.main()
