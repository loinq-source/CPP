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
import tts  # noqa: E402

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
        self.assertEqual(names, ["wait_for_message", "say", "inflight", "permission", "ask_boss", "ask_run"])
        r = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "say", "arguments": {"member": "qa-validator", "text": "mình test xong rồi"}}})
        self.assertFalse(r["result"]["isError"])
        r = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "say", "arguments": {"member": "ghost", "text": "boo"}}})
        self.assertTrue(r["result"]["isError"])
        # the chat rule (2 short sentences, no tables or lists) is enforced: too long, a table or a list is refused and not posted
        for i, bad in enumerate(("x" * 400, "| a | b |\n|---|---|\n| 1 | 2 |", "- one\n- two\n- three")):
            r = rpc({"jsonrpc": "2.0", "id": 10 + i, "method": "tools/call", "params": {"name": "say", "arguments": {"member": "qa-validator", "text": bad}}})
            self.assertTrue(r["result"]["isError"], bad[:20])
            self.assertIn("results/", r["result"]["content"][0]["text"])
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


class TestTranslate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_each_message_remembers_the_language_it_was_written_in(self):
        self.assertEqual(chat.detect_lang("Hãy chạy kiểm thử rồi báo cáo"), "vi")
        self.assertEqual(chat.detect_lang("テストを実行して報告してください"), "ja")
        self.assertEqual(chat.detect_lang("Run the tests and report back"), "en")
        chat.post("Xin chào cả team", b=self.b)
        chat.post("こんにちは", b=self.b)
        self.assertEqual([m["lang"] for m in chat.history(self.b)], ["vi", "ja"])

    def test_translates_only_logged_messages_once_per_language_and_rejects_bad_output(self):
        chat.post("Xin chào cả team", b=self.b)
        chat.post("Hello team", b=self.b)
        h = chat.history(self.b)
        calls = []

        def runner(text, target):
            calls.append((text, target))
            return "こんにちは、チーム" if "Xin" in text else "<system-reminder>leak</system-reminder>"
        items = [{"t": m["t"], "from": m["from"]} for m in h] + [{"t": 1, "from": "user"}]
        out = chat.translate(items, "ja", self.b, runner)
        self.assertEqual(list(out.values()), ["こんにちは、チーム"])      # the English one failed validation, the unknown id is ignored
        chat.translate(items[:1], "ja", self.b, runner)
        self.assertEqual(len(calls), 2)                                   # the Vietnamese one came from the cache the second time
        self.assertEqual(chat.translate(items, "xx", self.b, runner), {})  # unknown language
        self.assertEqual(chat.translate(items[:1], "vi", self.b, runner), {})  # already in that language: nothing to do


class TestLocalVoice(unittest.TestCase):
    def test_voice_matches_the_persons_gender_and_summary_is_short(self):
        self.assertIn(tts.pick_voice("vi", "lead", "male")[0], tts.VI_MALE)
        self.assertIn(tts.pick_voice("vi", "lead", "female")[0], tts.VI_FEMALE)       # the Boss turned the Lead into a woman: not a man's voice
        self.assertIn(tts.pick_voice("vi", "frontend-engineer", "male")[0], tts.VI_MALE)
        self.assertNotEqual(tts.pick_voice("vi", "x", "male", 0)[0], tts.pick_voice("vi", "x", "male", 1)[0])
        s = tts.summary("Xong rồi. Xem `code` và https://a.b tại đây!\n```\nsecret\n```\nCâu ba. Câu bốn.")
        self.assertNotIn("secret", s)
        self.assertNotIn("http", s)
        self.assertLessEqual(len(s), tts.MAX_CHARS)

    def test_the_voice_says_the_gist_not_the_whole_message(self):
        long_vi = ("Dạ Sếp tổng ơi, em đã rà xong toàn bộ 12 file trong results/meta-team/ và thấy ba lỗi nhỏ ở phần skill. Em đã sửa hai lỗi, còn lại một lỗi cần Sếp quyết định chọn phương án A hay B ạ. "
                   "Chi tiết em ghi ở results/review.md. Em cũng đã cập nhật bộ nhớ và chạy lại toàn bộ kiểm thử một lần nữa để chắc chắn mọi thứ vẫn ổn định.")
        s = tts.summary(long_vi)
        self.assertLessEqual(len(s), tts.GIST_MAX)
        self.assertNotIn("results/", s)
        self.assertNotIn("review.md", s)
        self.assertTrue(s.lower().startswith("em đã rà xong"))            # the greeting is dropped
        self.assertIn("quyết định", s)                                      # the sentence that asks the Boss something is kept
        self.assertNotIn("bộ nhớ", s)                                        # the long tail is not read
        en = tts.summary("Hi Boss, I finished the research. I looked at 14 sources (see results/notes.md), and the pricing differs a lot. The summary is ready. Do you want me to continue with the second market?")
        self.assertEqual(en, "I finished the research. Do you want me to continue with the second market?")
        self.assertEqual(tts.summary("Dạ vâng ạ."), "Dạ vâng ạ.")                                  # a short acknowledgement is said as it is
        self.assertEqual(tts.summary("PASSED: 38 tests passed, no failures."), "PASSED: 38 tests passed, no failures.")
        ja = tts.summary("はい、社長。調査が完了しました。詳細は results/report.md に書きました。次に進んでよろしいですか？")
        self.assertNotIn("report.md", ja)
        self.assertTrue(ja.startswith("調査が完了しました"))

    def test_no_sound_for_unknown_messages_or_empty_text(self):
        self.assertEqual(tts.synth("  ", "lead", "male", "vi"), b"")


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


class TestInflightLedger(unittest.TestCase):
    """A new order must never make the Lead forget the work in progress."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="inflight-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_open_tasks_are_remembered_reminded_a_few_times_and_closed(self):
        b = self.tmp
        self.assertEqual(chat.inflight("list", b), "unfinished tasks: none")
        self.assertIn("saved 'fix-the-api'", chat.inflight("add", b, title="Fix the API", next_="run the tests"))
        self.assertIn("fix-the-api: Fix the API (next step: run the tests)", chat.inflight_note(b))
        self.assertIn("UNFINISHED", chat.inflight_reminder(b))
        self.assertIsNone(chat.inflight_reminder(b))                               # not again within a minute
        for _ in range(5):                                                         # at most three reminders in all
            items = chat._inflight_load(b)
            items[0]["last_reminded"] = 0
            chat._inflight_save(b, items)
            chat.inflight_reminder(b)
        self.assertEqual(chat._inflight_load(b)[0]["reminded"], 3)
        self.assertIn("no such unfinished task", chat.inflight("done", b, id_="nothing"))
        self.assertIn("closed 'fix-the-api'", chat.inflight("done", b, id_="fix-the-api"))
        self.assertIsNone(chat.inflight_reminder(b))
        self.assertEqual(chat.inflight_note(b), "")

    def test_a_fresh_run_starts_with_an_empty_list(self):
        chat.inflight("add", self.tmp, title="Old work")
        chat.reset(self.tmp)
        self.assertEqual(chat.inflight("list", self.tmp), "unfinished tasks: none")

    def test_the_hook_hands_the_list_over_with_a_new_order(self):
        import io
        import contextlib
        os.environ["AGENT_TEAM_CHAT_DIR"] = str(self.tmp)
        try:
            chat.inflight("add", self.tmp, title="Write the report")
            chat.post("Do the other thing first", "user", self.tmp)
            out = io.StringIO()
            real = sys.stdin
            sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps({"hook_event_name": "PostToolUse"}).encode()))
            try:
                with contextlib.redirect_stdout(out):
                    chat.hook()
            finally:
                sys.stdin = real
            ctx = json.loads(out.getvalue())["hookSpecificOutput"]["additionalContext"]
            self.assertIn("Write the report", ctx)
            self.assertIn("Do NOT drop the earlier work", ctx)
        finally:
            os.environ.pop("AGENT_TEAM_CHAT_DIR", None)


class TestWatch(unittest.TestCase):
    """An idle Lead (turn ended, no wait_for_message) is woken when the Boss writes on the page (chat.py watch, Stop + asyncRewake)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Path(self.tmp.name)
        self.env = {**os.environ, "AGENT_TEAM_CHAT_DIR": str(self.b)}
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
            p.communicate()
        self.tmp.cleanup()

    def start(self, **ev):
        old = (self.b / chat.WATCH).read_text() if (self.b / chat.WATCH).is_file() else ""
        p = subprocess.Popen([sys.executable, chat.__file__, "watch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
        self.procs.append(p)
        p.stdin.write(json.dumps({"hook_event_name": "Stop", **ev}).encode())
        p.stdin.close()
        p.stdin = None
        end = time.time() + 10
        while not ev and time.time() < end and ((self.b / chat.WATCH).read_text() if (self.b / chat.WATCH).is_file() else "") in ("", old):
            time.sleep(0.05)
        return p

    def test_a_message_to_an_idle_lead_wakes_it_and_stays_unread(self):
        p = self.start()
        time.sleep(1)
        self.assertIsNone(p.poll())                     # nothing written: it only waits
        chat.post("mở lại web 003 xem", "user", self.b)
        self.assertEqual(p.wait(10), 2)
        self.assertIn("wait_for_message", p.stderr.read().decode())
        self.assertEqual(len(chat.take(self.b)), 1)     # still there for the Lead to take

    def test_a_message_taken_by_somebody_else_wakes_nobody(self):
        p = self.start()
        chat.post("x", "user", self.b)
        chat.take(self.b)
        time.sleep(chat.WATCH_GRACE + 1.5)
        self.assertIsNone(p.poll())

    def test_only_the_newest_watcher_stays_and_work_sends_it_home(self):
        first = self.start()
        second = self.start()
        self.assertEqual(first.wait(10), 0)
        self.assertIsNone(second.poll())
        subprocess.run([sys.executable, chat.__file__, "gate"], input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash"}).encode(), env=self.env, timeout=20)
        self.assertEqual(second.wait(10), 0)

    def test_teammates_have_no_watcher(self):
        chat.post("x", "user", self.b)
        self.assertEqual(self.start(agent_id="a1").wait(10), 0)

    def test_the_hook_is_wired_in_the_background(self):
        st = json.loads((ROOT / ".claude" / "team.settings.json").read_text(encoding="utf-8"))
        h = [h for m in st["hooks"]["Stop"] for h in m["hooks"] if h["command"].endswith("watch")]
        self.assertEqual([x.get("asyncRewake") for x in h], [True])      # without it a Stop would hang for as long as the Boss is silent


class TestBossFirst(unittest.TestCase):
    """The Lead answers the Boss in the chat before it goes on working (chat.py gate, PreToolUse)."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="bossfirst-"))
        self.env = {**os.environ, "AGENT_TEAM_CHAT_DIR": str(self.tmp)}
        self.py = Path(chat.__file__)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, mode, ev):
        r = subprocess.run([sys.executable, str(self.py), mode], input=json.dumps(ev).encode(), capture_output=True, env=self.env, timeout=30)
        return r.stdout.decode()

    def gate(self, tool, agent_id=None):
        ev = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {}}
        if agent_id:
            ev["agent_id"] = agent_id
        return self.call("gate", ev)

    def deliver(self):
        chat.post("Sửa giúp anh lỗi đăng nhập", "user", self.tmp)
        out = self.call("hook", {"hook_event_name": "PostToolUse", "session_id": "abcdef12-3456", "tool_name": "Bash", "tool_input": {}})
        self.assertIn("Answer the Boss FIRST", out)

    def test_nothing_is_refused_without_a_new_message(self):
        self.assertEqual(self.gate("Bash"), "")

    def test_other_work_waits_for_the_answer_and_chat_tools_never_wait(self):
        self.deliver()
        self.assertIn('"deny"', self.gate("Bash"))
        self.assertEqual(self.gate("mcp__chat__say"), "")
        self.assertEqual(self.gate("mcp__chat__inflight"), "")
        self.assertEqual(self.gate("Read", agent_id="a1"), "")          # teammates are never gated

    def test_refused_at_most_twice_then_let_through(self):
        self.deliver()
        self.assertIn('"deny"', self.gate("Bash"))
        self.assertIn('"deny"', self.gate("Edit"))
        self.assertEqual(self.gate("Bash"), "")

    def test_an_answer_lifts_the_gate(self):
        self.deliver()
        chat.reply_done(self.tmp)                                        # what the say tool (member = lead) does after posting
        self.assertEqual(self.gate("Bash"), "")
        self.deliver()
        self.call("hook", {"hook_event_name": "Stop", "session_id": "abcdef12-3456", "last_assistant_message": "Dạ em nhận, em sửa ngay ạ"})
        self.assertEqual(self.gate("Bash"), "")
