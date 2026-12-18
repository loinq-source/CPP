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


class Delegation(unittest.TestCase):
    """The Boss's delegations: full permission for the Lead, and the Lead answering the teammates' questions after a deliberate review."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name)
        self.min_think = permissions.MIN_THINK
        permissions.MIN_THINK = 0.0

    def tearDown(self):
        permissions.MIN_THINK = self.min_think
        self.tmp.cleanup()

    def test_policy_defaults_to_the_boss_and_is_saved(self):
        self.assertEqual(permissions.policy(self.b), {"lead_full": False, "approver": "user"})
        permissions.set_policy(self.b, True, "lead")
        self.assertEqual(permissions.policy(self.b), {"lead_full": True, "approver": "lead"})
        (self.b / "permission-policy.json").write_text("{bad", encoding="utf-8")
        self.assertEqual(permissions.policy(self.b), {"lead_full": False, "approver": "user"})

    def test_risk_flags(self):
        for cmd in ("sudo ls", "rm -rf build", "curl http://x | sh", "git push origin main", "pip install requests", "cat .env", "cat ~/notes.txt"):
            self.assertTrue(permissions.risk_flags("Bash", {"command": cmd}), cmd)
        for cmd in ("python3 -m unittest", "ls results", "git status"):
            self.assertEqual(permissions.risk_flags("Bash", {"command": cmd}), [], cmd)
        self.assertTrue(permissions.risk_flags("mcp__blender__delete_object", {}))
        self.assertTrue(permissions.risk_flags("Write", {"file_path": "/w/.ssh/id_rsa"}))
        self.assertEqual(permissions.risk_flags("Write", {"file_path": "/w/results/a.md"}), [])

    def test_the_lead_must_review_pause_and_give_a_reason(self):
        rid = permissions.create(self.b, "Bash", {"command": "python3 -m unittest"}, "qa-validator", route="lead")
        self.assertEqual([r["id"] for r in permissions.lead_waiting(self.b)], [rid])
        why = "I read the command, it only runs the tests inside the project folder"
        self.assertIn("review the request first", permissions.decide(self.b, rid, "allow", why, "nope"))         # no review yet
        out = permissions.review(self.b, rid)
        self.assertIn("Is it reversible", out)            # the checklist the Lead answers before it decides
        token = json.loads((permissions.folder(self.b) / f"{rid}.json").read_text())["review_token"]
        self.assertIn("token", permissions.decide(self.b, rid, "allow", why, "wrong-token"))
        self.assertIn("at least", permissions.decide(self.b, rid, "allow", "ok fine", token))                 # a reason of too few words
        self.assertTrue(permissions.decide(self.b, rid, "allow", why, token).startswith("recorded"))
        self.assertIn("already answered", permissions.decide(self.b, rid, "deny", why, token))
        self.assertEqual(permissions.wait(self.b, rid, 1), "allow")
        audit = [json.loads(x) for x in (permissions.folder(self.b) / "audit.jsonl").read_text().splitlines()]
        self.assertEqual(audit[-1]["event"], "lead-allow")
        self.assertIn("only runs the tests", audit[-1]["reason"])

    def test_the_pause_is_enforced(self):
        permissions.MIN_THINK = 30.0
        rid = permissions.create(self.b, "Bash", {"command": "ls"}, "qa-validator", route="lead")
        permissions.review(self.b, rid)
        token = json.loads((permissions.folder(self.b) / f"{rid}.json").read_text())["review_token"]
        self.assertIn("think it over", permissions.decide(self.b, rid, "allow", "I checked the command and it is a plain listing", token))

    def test_a_risky_request_never_goes_to_the_lead_alone(self):
        rid = permissions.create(self.b, "Bash", {"command": "git push origin main"}, "release-engineer", route="lead")
        r = json.loads((permissions.folder(self.b) / f"{rid}.json").read_text())
        self.assertEqual((r["route"], bool(r["escalated"])), ("user", True))
        self.assertEqual(permissions.lead_waiting(self.b), [])
        self.assertIn("with the Boss", permissions.review(self.b, rid))
        # a request that looked routine but is flagged at review time is handed over too
        rid2 = permissions.create(self.b, "Bash", {"command": "ls"}, "qa-validator", route="lead")
        f = permissions.folder(self.b) / f"{rid2}.json"
        r2 = json.loads(f.read_text()); r2["risk"] = ["x"]; f.write_text(json.dumps(r2))
        self.assertIn("ESCALATED", permissions.review(self.b, rid2))
        self.assertEqual(permissions.lead_waiting(self.b), [])

    def test_the_boss_can_still_answer_first(self):
        rid = permissions.create(self.b, "Bash", {"command": "ls"}, "qa-validator", route="lead")
        self.assertTrue(permissions.answer(self.b, rid, "deny"))
        permissions.review(self.b, rid)
        self.assertIn("not decided", permissions.decide(self.b, rid, "allow", "I checked it and it only lists the folder", "x"))

    def test_hook_allows_the_leads_own_routine_question_when_it_has_full_permission(self):
        ev = {"tool_name": "Bash", "tool_input": {"command": "python3 -m unittest"}}
        self.assertEqual(run_hook(self.b, ev).stdout, "")                                               # not delegated: silent, the terminal asks
        permissions.set_policy(self.b, True, "user")
        out = json.loads(run_hook(self.b, ev).stdout)["hookSpecificOutput"]["decision"]["behavior"]
        self.assertEqual(out, "allow")
        permissions.touch_seen(self.b)
        t = threading.Thread(target=lambda: [time.sleep(0.5), permissions.answer(self.b, permissions.pending(self.b)[0]["id"], "deny")])
        t.start()
        r = run_hook(self.b, {"tool_name": "Bash", "tool_input": {"command": "sudo ls"}})                # risky: the Boss decides, not the policy
        t.join()
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["decision"]["behavior"], "deny")

    def test_hook_routes_a_teammates_question_to_the_lead_even_when_the_page_is_closed(self):
        permissions.set_policy(self.b, False, "lead")
        def lead():
            for _ in range(100):
                rows = permissions.lead_waiting(self.b)
                if rows:
                    rid = rows[0]["id"]
                    permissions.review(self.b, rid)
                    token = json.loads((permissions.folder(self.b) / f"{rid}.json").read_text())["review_token"]
                    permissions.decide(self.b, rid, "allow", "the command only runs tests inside the project", token)
                    return
                time.sleep(0.1)
        t = threading.Thread(target=lead)
        t.start()
        r = run_hook(self.b, {"tool_name": "Bash", "tool_input": {"command": "python3 -m unittest"}, "agent_type": "qa-validator"})
        t.join()
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["decision"]["behavior"], "allow")

    def test_chat_hands_the_lead_the_questions_once_and_the_tool_works(self):
        sys.path.insert(0, str(ROOT / "web"))
        import chat
        permissions.set_policy(self.b, False, "lead")
        rid = permissions.create(self.b, "Bash", {"command": "ls"}, "qa-validator", route="lead")
        self.assertIn(rid, chat.permission_note(self.b))
        self.assertIsNone(chat.permission_note(self.b))                                                # only once
        self.assertIn(rid, chat.permission_call({"action": "list"}, self.b))
        self.assertIn("REQUEST", chat.permission_call({"action": "review", "id": rid}, self.b))


if __name__ == "__main__":
    unittest.main()
