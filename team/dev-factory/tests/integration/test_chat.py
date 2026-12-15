"""Team chat: store, hook hand-over, MCP wait_for_message. Fake fixtures only."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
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

    def test_member_files_only_from_results_and_lead_gets_paths(self):
        root = Path(tempfile.mkdtemp()); (root / "results").mkdir(); (root / "results" / "chart.png").write_bytes(b"\x89PNG1234")
        (root / "results" / ".env").write_text("K=1"); (root / "secret.txt").write_text("x")
        old = chat.ROOT
        try:
            chat.ROOT = root                                  # only while resolving paths: the roster needs the real folder
            ok = chat.save_paths(["results/chart.png"], self.b)
            self.assertEqual((ok[0]["name"], ok[0]["img"]), ("chart.png", True))
            for bad in (["secret.txt"], ["results/.env"], ["../secret.txt"], ["results/../secret.txt"], ["results/none.png"]):
                self.assertIsNone(chat.save_paths(bad, self.b), bad)
            chat.ROOT = old
            self.assertTrue(chat.post("", "member", self.b, member="research-agent", files=ok))     # a picture alone is a message
            self.assertEqual(chat.history(self.b)[-1]["files"][0]["id"], ok[0]["id"])
            f = chat.save_uploads([{"name": "n.txt", "data": "aGk="}], self.b)
            chat.post("see file", "user", self.b, files=f)
            got = chat.take(self.b)[0]
            self.assertIn("see file", got); self.assertIn(str(self.b / "files" / f[0]["id"]), got)
            chat.reset(self.b)
            self.assertFalse((self.b / "files").exists())
        finally:
            chat.ROOT = old
            shutil_rm = __import__("shutil").rmtree; shutil_rm(root, ignore_errors=True)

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

    def test_group_chat_members_speak_and_user_can_address_one(self):
        self.assertTrue(chat.post("em có câu hỏi", "member", self.b, member="research-agent"))
        self.assertFalse(chat.post("x", "member", self.b, member="nobody"))        # only real teammates speak
        self.assertFalse(chat.post("x", "member", self.b, member="lead"))          # the Lead has its own voice
        self.assertFalse(chat.post("x", "member", self.b))
        chat.post("làm bản nháp đi", "user", self.b)                               # no @: for the Lead
        chat.post("@Hà tìm nguồn giúp", "user", self.b)                            # @name: for that teammate
        chat.post("@ha và @Khoa", "user", self.b)
        hist = chat.history(self.b)
        self.assertEqual([(m["from"], m.get("who"), m.get("to")) for m in hist],
                         [("member", "research-agent", None), ("user", None, None), ("user", None, "research-agent"), ("user", None, "research-agent")])
        texts = chat.take(self.b)
        self.assertEqual(texts[0], "làm bản nháp đi")
        self.assertTrue(texts[1].startswith("[TO TEAMMATE @research-agent] "))
        self.assertIsNone(chat.mention("@lead hi"))
        self.assertEqual(chat.mention("hi @Minh Anh và @thao"), None)               # the Lead first
        self.assertEqual(chat.mention("@Thảo test"), "qa-validator")
        self.assertEqual(chat.mention("a@b.com"), None)

    def test_mcp_say_posts_as_a_member(self):
        p = subprocess.Popen([sys.executable, str(CHAT), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=self.env)
        def rpc(o):
            p.stdin.write(json.dumps(o) + "\n")
            p.stdin.flush()
            return json.loads(p.stdout.readline())
        names = [t["name"] for t in rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]]
        self.assertEqual(names, ["wait_for_message", "say"])
        r = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "say", "arguments": {"member": "qa-validator", "text": "mình test xong rồi"}}})
        self.assertFalse(r["result"]["isError"])
        r = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "say", "arguments": {"member": "ghost", "text": "boo"}}})
        self.assertTrue(r["result"]["isError"])
        p.terminate()
        self.assertEqual([(m["who"], m["text"]) for m in chat.history(self.b)], [("qa-validator", "mình test xong rồi")])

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

    def test_switch_writes_language_file_and_tells_the_lead_with_the_next_message(self):
        self.assertFalse(chat.set_lang("fr", self.b))
        self.assertFalse((self.b / "lang.txt").exists())
        self.assertTrue(chat.set_lang("vi", self.b))
        self.assertIn("Vietnamese", (self.b / "language.md").read_text(encoding="utf-8"))
        self.assertEqual(chat.take(self.b), [])                   # a switch alone wakes nobody and writes no message
        self.assertEqual(chat.history(self.b), [])
        chat.post("xin chao", "user", self.b)
        got = chat.take(self.b)                                   # the notice rides on the next real message, once
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0].startswith("[LANGUAGE]"))
        self.assertIn("Vietnamese", got[0])
        self.assertTrue(got[0].endswith("xin chao"))
        chat.set_lang("vi", self.b)
        chat.post("tiep", "user", self.b)
        self.assertEqual(chat.take(self.b), ["tiep"])             # same language: no second notice
        chat.set_lang("en", self.b)
        chat.set_lang("vi", self.b)                               # switched back before any message: nothing to tell
        chat.post("nua", "user", self.b)
        self.assertEqual(chat.take(self.b), ["nua"])


class TestWindowsCodepage(unittest.TestCase):
    """Claude Code talks UTF-8 to hooks and MCP servers; Windows Python defaults to a legacy codepage (cp1252).
    Vietnamese / Japanese text must survive both ways (this broke the chat: the lead never got the user's message)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name)
        self.env = dict(os.environ, AGENT_TEAM_CHAT_DIR=str(self.b), PYTHONUTF8="0", PYTHONIOENCODING="cp1252")

    def tearDown(self):
        self.tmp.cleanup()

    def test_stop_hook_keeps_text_exact(self):
        text = "Xin chào, đội đã sẵn sàng ạ. チーム"
        ev = json.dumps({"hook_event_name": "Stop", "last_assistant_message": text}).encode("utf-8")
        r = subprocess.run([sys.executable, str(CHAT), "hook"], input=ev, capture_output=True, env=self.env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(chat.history(self.b)[-1]["text"], text)

    def test_mcp_returns_user_text_exact(self):
        text = "Tạo team QA cho website bán hàng ạ"
        chat.post(text, "user", self.b)
        reqs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "wait_for_message", "arguments": {"message": "Đội đã sẵn sàng"}}}]
        p = subprocess.Popen([sys.executable, str(CHAT), "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=self.env)
        try:
            threading.Timer(30, p.kill).start()                             # never hang the suite if the server misbehaves
            p.stdin.write("".join(json.dumps(q) + "\n" for q in reqs).encode("utf-8"))
            p.stdin.flush()
            answer = {}
            while answer.get("id") != 2:                                    # a daemon thread answers: keep stdin open until it does
                line = p.stdout.readline()
                self.assertTrue(line, "the MCP server ended without answering")
                answer = json.loads(line.decode("utf-8"))
        finally:
            p.kill()
            p.wait()
        self.assertIn(text, answer["result"]["content"][0]["text"])
        self.assertEqual(chat.history(self.b)[0]["text"], text)


class TestRunScriptOnWindows(unittest.TestCase):
    """run-team.sh runs in Git Bash on Windows: its env values and the "/run-team" prompt must not be rewritten into POSIX-style paths.
    (Found in a real run: the prompt became "C:/Program Files/Git/run-team" and the chat files went to C:\\c\\Users\\...)"""

    def test_script_keeps_paths_native_and_prompt_intact(self):
        for rel in ("run-team.sh", "templates/team/run-team.sh"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("MSYS_NO_PATHCONV=1", text, rel)
            self.assertIn('cygpath -m "$HERE"', text, rel)
            self.assertIn('export AGENT_TEAM_CHAT_DIR="$HERE_N/.chat"', text, rel)
            self.assertIn('args=("/run-team")', text, rel)
        # the generator fills the template with the team's name; for the factory that must give exactly run-team.sh
        tmpl = (ROOT / "templates/team/run-team.sh").read_text(encoding="utf-8")
        self.assertIn("@@TEAM_NAME@@", tmpl)
        self.assertEqual((ROOT / "run-team.sh").read_text(encoding="utf-8"), tmpl.replace("@@TEAM_NAME@@", "DEV Factory"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
