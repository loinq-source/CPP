"""A generated team (LPO, say) is told only about newer builds of itself, and the Manager updates it from that build with backups.
Everything in a temporary home; no network, no real team started."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "team" / "dev-factory" / "web"))
os.environ["AGENT_TEAM_NO_UPDATE_CHECK"] = "1"

import team_build  # noqa: E402
import updates  # noqa: E402
from manager import generated  # noqa: E402

TID = "demo-team"


def make_team(folder: Path, text: str, built_at: str | None = None) -> None:
    (folder / "web").mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps({"id": TID, "kind": "generated-team", "version": "0.1.0"}))
    (folder / "version.json").write_text(json.dumps({"id": TID, "version": "0.1.0"}))
    (folder / "run-team.sh").write_text("#!/bin/sh\n")
    (folder / "CLAUDE.md").write_text(text)
    (folder / "web" / "page.html").write_text("page")
    if built_at:
        team_build.write_lock(folder, TID, "0.1.0", built_at)


class GeneratedUpdate(unittest.TestCase):
    def setUp(self):
        base = Path.home() / ".cache" / "agent-team-tests"          # the Manager accepts only a home under /Users on macOS
        base.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=base)
        self.home = Path(self.tmp.name).resolve()
        self.pub = self.home / ".claude" / "agent-team" / "teams" / TID          # where the Factory publishes builds
        self.run = self.home / "DevFactory" / "dev-factory" / "results" / "teams" / TID       # where the team runs (registered)
        make_team(self.pub, "v1", "2026-12-23T01:00:00+00:00")
        make_team(self.run, "v1", "2026-12-23T01:00:00+00:00")
        (self.run / "project").mkdir()
        (self.run / "project" / "app.py").write_text("the team's own work")
        (self.run / ".chat").mkdir()
        (self.run / ".chat" / "chat.jsonl").write_text("{}")
        generated.register(self.home, self.run)

    def tearDown(self):
        self.tmp.cleanup()

    def test_same_build_means_no_notice(self):
        self.assertIsNone(updates.generated_state(self.home, TID, self.run))
        self.assertEqual(generated.update_generated(self.home, TID)["status"], "UP_TO_DATE")

    def test_a_newer_published_build_is_announced_and_applied_with_a_backup(self):
        (self.pub / "CLAUDE.md").write_text("v2")
        (self.pub / "web" / "new.js").write_text("new")
        team_build.write_lock(self.pub, TID, "0.2.0", "2026-12-23T02:00:00+00:00")
        st = updates.generated_state(self.home, TID, self.run)
        self.assertEqual((st["installed"], st["available"], st["files"]), ("0.1.0", "0.2.0", 2))
        r = generated.update_generated(self.home, TID)
        self.assertEqual((r["status"], r["changed"]), ("UPDATED", 2))
        self.assertEqual((self.run / "CLAUDE.md").read_text(), "v2")
        self.assertEqual((self.run / "web" / "new.js").read_text(), "new")
        self.assertEqual((Path(r["backup"]) / "CLAUDE.md").read_text(), "v1")                    # the old file is kept
        self.assertEqual((self.run / "project" / "app.py").read_text(), "the team's own work")  # the work is never touched
        self.assertTrue((self.run / ".chat" / "chat.jsonl").is_file())
        self.assertIsNone(updates.generated_state(self.home, TID, self.run))                      # up to date afterwards

    def test_an_older_published_build_is_never_offered(self):
        (self.run / "CLAUDE.md").write_text("maintained in place")
        team_build.write_lock(self.run, TID, "0.1.0", "2026-12-23T03:00:00+00:00")
        (self.pub / "CLAUDE.md").write_text("older")
        team_build.write_lock(self.pub, TID, "0.1.0", "2026-12-23T02:00:00+00:00")
        self.assertIsNone(updates.generated_state(self.home, TID, self.run))
        self.assertEqual(generated.update_generated(self.home, TID)["status"], "UP_TO_DATE")
        self.assertEqual((self.run / "CLAUDE.md").read_text(), "maintained in place")

    def test_without_locks_only_files_changed_later_count(self):
        for f in (self.run, self.pub):
            (f / team_build.LOCK).unlink()
        (self.run / "CLAUDE.md").write_text("edited in place")                  # the running copy is newer
        old = time.time() - 3600
        os.utime(self.pub / "CLAUDE.md", (old, old))
        self.assertIsNone(updates.generated_state(self.home, TID, self.run))
        (self.pub / "CLAUDE.md").write_text("published later")
        later = time.time() + 60
        os.utime(self.pub / "CLAUDE.md", (later, later))
        self.assertEqual(updates.generated_state(self.home, TID, self.run)["files"], 1)

    def test_the_manager_copy_of_team_build_matches_the_team_one(self):
        self.assertEqual((ROOT / "manager" / "team_build.py").read_text(), (ROOT / "team" / "dev-factory" / "web" / "team_build.py").read_text())


if __name__ == "__main__":
    unittest.main()
