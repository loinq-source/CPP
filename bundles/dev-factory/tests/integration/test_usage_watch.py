"""usage_watch.py: the Lead tells the user (in the team chat) when the plan limit runs low / out, with the reset time."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".claude" / "hooks" / "usage_watch.py"
sys.path.insert(0, str(ROOT / ".claude" / "hooks"))
sys.path.insert(0, str(ROOT / "web"))
import usage_watch  # noqa: E402
import chat  # noqa: E402

NOW = 1_800_000_000


def ev(pct, reset=NOW + 5400, w="five_hour"):
    return {"rate_limits": {w: {"used_percentage": pct, "resets_at": reset}}}


class TestUsageWatch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="uw-"))
        (self.d / "lang.txt").write_text("en")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def lead(self):
        return [m for m in chat.history(self.d) if m["from"] == "lead"]

    def test_each_level_is_announced_once_with_the_reset_time(self):
        for pct in (40, 79.9):
            usage_watch.run(ev(pct), self.d, NOW)
        self.assertEqual(self.lead(), [])
        for pct in (80, 83, 96, 97, 100, 100):
            usage_watch.run(ev(pct), self.d, NOW)
        texts = [m["text"] for m in self.lead()]
        self.assertEqual(len(texts), 3)
        self.assertIn("80%", texts[0])
        self.assertIn("in 1h 30m", texts[0])
        self.assertIn("USED UP", texts[2])
        self.assertTrue(all("resets at" in t for t in texts))

    def test_status_line_and_page_data(self):
        line = usage_watch.run({"rate_limits": {**ev(30)["rate_limits"], **ev(55, NOW + 3 * 86400, "seven_day")["rate_limits"]}}, self.d, NOW)
        self.assertIn("7-day 55%", line)
        data = json.loads((self.d / "usage.json").read_text())
        self.assertEqual(data["windows"]["five_hour"]["pct"], 30.0)

    def test_message_follows_the_language_and_the_limit_coming_back_is_announced(self):
        (self.d / "lang.txt").write_text("vi")
        usage_watch.run(ev(100), self.d, NOW)
        self.assertIn("HẾT", self.lead()[0]["text"])
        usage_watch.run({}, self.d, NOW + 6000)                   # window ended; Claude Code dropped it
        self.assertIn("đã hồi", self.lead()[-1]["text"])
        n = len(self.lead())
        usage_watch.run({}, self.d, NOW + 6100)
        self.assertEqual(len(self.lead()), n)                      # said once

    def test_new_window_starts_over(self):
        usage_watch.run(ev(85), self.d, NOW)
        usage_watch.run(ev(85, NOW + 20000), self.d, NOW + 10000)
        self.assertEqual(len(self.lead()), 2)

    def test_garbage_never_breaks_the_status_line(self):
        for bad in ({}, {"rate_limits": "x"}, {"rate_limits": {"five_hour": {"used_percentage": "9", "resets_at": None}}},
                    {"rate_limits": {"five_hour": {"used_percentage": True, "resets_at": 1}}}):
            self.assertEqual(usage_watch.run(bad, self.d, NOW), "")
        r = subprocess.run([sys.executable, str(HOOK)], input=b"not json", capture_output=True,
                           env={**os.environ, "AGENT_TEAM_CHAT_DIR": str(self.d)})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.lead(), [])

    def test_the_leads_model_name_is_kept_for_the_page_and_only_if_it_looks_like_a_name(self):
        usage_watch.run({"model": {"id": "claude-sonnet-5-5", "display_name": "Sonnet 5.5"}}, self.d, NOW)
        self.assertEqual(json.loads((self.d / "model.json").read_text())["name"], "Sonnet 5.5")
        usage_watch.run({"model": {"display_name": "<script>alert(1)</script>"}}, self.d, NOW + 1)      # not a name: the old one stays
        self.assertEqual(json.loads((self.d / "model.json").read_text())["name"], "Sonnet 5.5")
        usage_watch.run({"model": "x"}, self.d, NOW + 2)
        self.assertEqual(json.loads((self.d / "model.json").read_text())["name"], "Sonnet 5.5")

    def test_settings_run_it_as_the_status_line(self):
        s = json.loads((ROOT / ".claude" / "team.settings.json").read_text())
        self.assertEqual(s["statusLine"]["type"], "command")
        self.assertIn("usage_watch.py", s["statusLine"]["command"])


if __name__ == "__main__":
    unittest.main()
