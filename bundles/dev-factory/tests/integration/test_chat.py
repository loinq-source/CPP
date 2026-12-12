"""Team chat: store, hook hand-over, MCP wait_for_message. Fake fixtures only."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "web"))
import chat  # noqa: E402

CHAT = ROOT / "web" / "chat.py"


class TestChat(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name)
        self.env = dict(os.environ, AGENT_TEAM_CHAT_DIR=str(self.b))

    def tearDown(self):
        self.tmp.cleanup()

    def run_chat(self, mode, stdin=""):
        return subprocess.run([sys.executable, str(CHAT), mode], input=stdin, capture_output=True, text=True, env=self.env, timeout=60)

    def test_store_take_once_and_reset(self):
        self.assertFalse(chat.post("   ", "user", self.b))
        self.assertFalse(chat.post("x", "root", self.b))
        chat.post("one", "user", self.b)
        chat.post("lead says", "lead", self.b)
        chat.post("two", "user", self.b)
        self.assertEqual(chat.take(self.b), ["one", "two"])
        self.assertEqual(chat.take(self.b), [])                      # read once
        self.assertTrue(all(m.get("read", True) for m in chat.history(self.b)))
        chat.reset(self.b)
        self.assertEqual(chat.history(self.b), [])

    def test_hook_hands_over_on_stop_and_posttool_but_not_for_teammates(self):
        chat.post("do X", "user", self.b)
        r = self.run_chat("hook", json.dumps({"hook_event_name": "Stop", "agent_id": "a1"}))
        self.assertEqual(r.stdout, "")                                # a teammate must not take the user's message
        r = self.run_chat("hook", json.dumps({"hook_event_name": "Stop", "last_assistant_message": "done"}))
        out = json.loads(r.stdout)
        self.assertEqual(out["decision"], "block")
        self.assertIn("do X", out["reason"])
        self.assertIn("done", [m["text"] for m in chat.history(self.b) if m["from"] == "lead"])   # lead reply shown on the page
        chat.post("and Y", "user", self.b)
        r = self.run_chat("hook", json.dumps({"hook_event_name": "PostToolUse"}))
        self.assertIn("and Y", json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.run_chat("hook", "not json").returncode, 0)

    def test_mcp_wait_for_message(self):
        p = subprocess.Popen([sys.executable, str(CHAT), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=self.env)
        try:
            def rpc(obj):
                p.stdin.write(json.dumps(obj) + "\n")
                p.stdin.flush()
                return json.loads(p.stdout.readline())
            self.assertEqual(rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})["result"]["serverInfo"]["name"], "chat")
            self.assertEqual(rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"][0]["name"], "wait_for_message")
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                      "params": {"name": "wait_for_message", "arguments": {"message": "ready"}}}) + "\n")
            p.stdin.flush()
            time.sleep(1)
            self.assertIn("ready", [m["text"] for m in chat.history(self.b) if m["from"] == "lead"])
            chat.post("hello lead", "user", self.b)
            res = json.loads(p.stdout.readline())
            self.assertIn("hello lead", res["result"]["content"][0]["text"])
        finally:
            p.kill()
            p.wait()


class TestLanguage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_comes_from_run_language_then_page_choice_wins(self):
        os.environ.pop("AGENT_TEAM_LANG", None)
        self.assertEqual(chat.get_lang(self.b), "en")
        os.environ["AGENT_TEAM_LANG"] = "vi"
        try:
            self.assertEqual(chat.get_lang(self.b), "vi")
            self.assertTrue(chat.set_lang("ja", self.b))
            self.assertEqual(chat.get_lang(self.b), "ja")
        finally:
            os.environ.pop("AGENT_TEAM_LANG", None)

    def test_switch_writes_language_file_and_tells_the_lead_once(self):
        self.assertFalse(chat.set_lang("fr", self.b))
        self.assertFalse((self.b / "lang.txt").exists())
        self.assertTrue(chat.set_lang("vi", self.b))
        self.assertIn("Vietnamese", (self.b / "language.md").read_text(encoding="utf-8"))
        got = chat.take(self.b)                                   # the Lead receives the notice like a user message
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0].startswith("[LANGUAGE]"))
        self.assertIn("Vietnamese", got[0])
        self.assertTrue(chat.set_lang("vi", self.b))              # same language again: no second notice
        self.assertEqual(chat.take(self.b), [])
        chat.set_lang("en", self.b)
        self.assertIn("English", chat.take(self.b)[0])
        notes = [m for m in chat.history(self.b) if m.get("system")]
        self.assertEqual([m["lang"] for m in notes], ["vi", "en"])   # the page shows them as notices


if __name__ == "__main__":
    unittest.main(verbosity=2)
