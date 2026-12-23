"""Update now: stop the team, update it, open it again with the same session."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "web"))
import self_update  # noqa: E402

TID = self_update.team_id()


def layout(home: Path):
    """A fake Manager install: the CLI, the installed team, the remembered installer folder, a workspace with the team folder."""
    cli = home / ".claude" / "agent-team" / "manager" / "bin" / "agent-team"
    cli.parent.mkdir(parents=True)
    cli.write_text('#!/bin/sh\necho "$@" >> "$HOME/cli-calls.txt"\n', encoding="utf-8")
    cli.chmod(0o755)
    team = home / ".claude" / "agent-team" / "teams" / TID
    (team / "data" / "config").mkdir(parents=True)
    (team / "data" / "sessions").mkdir()
    (team / "active.json").write_text("{}", encoding="utf-8")
    src = home / "installer"
    (src / "bundles" / TID).mkdir(parents=True)
    (src / "bundle.lock.json").write_text(json.dumps({"bundles": [{"id": TID, "version": "1.0.0", "digest": "x"}]}), encoding="utf-8")
    (team / "data" / "config" / "setup-source.json").write_text(json.dumps({"root": str(src)}), encoding="utf-8")
    here = home / "DevFactory" / TID
    (here / ".chat").mkdir(parents=True)
    return cli, team, src, here


class SelfUpdate(unittest.TestCase):
    def test_only_a_team_the_manager_started_can_update_itself(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d).resolve()
            self.assertFalse(self_update.feasible(home / "DevFactory" / TID, home)[0])           # nothing installed
            cli, team, src, here = layout(home)
            self.assertEqual(self_update.feasible(here, home), (True, ""))
            self.assertFalse(self_update.feasible(home / "DevFactory" / "other", home)[0])        # not <workspace>/<team id>
            (src / "bundle.lock.json").write_text(json.dumps({"bundles": [{"id": "some-other-team", "version": "1.0.0", "digest": "x"}]}), encoding="utf-8")
            self.assertIn("no build of this team", self_update.feasible(here, home)[1])             # another team's installer: never updates this one
            (src / "bundle.lock.json").write_text(json.dumps({"bundles": [{"id": TID, "version": "1.0.0", "digest": "x"}]}), encoding="utf-8")
            (team / "data" / "config" / "setup-source.json").unlink()
            self.assertIn("installer folder", self_update.feasible(here, home)[1])

    def test_the_running_session_is_released_so_the_update_is_not_refused(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d).resolve()
            cli, team, src, here = layout(home)
            sd = team / "data" / "sessions"
            (sd / "a.json").write_text(json.dumps({"id": "a", "state": "RUNNING", "pid": 4242}), encoding="utf-8")
            (sd / "b.json").write_text(json.dumps({"id": "b", "state": "RUNNING", "pid": 777}), encoding="utf-8")      # another window: untouched
            self.assertEqual(self_update.release_session(home, TID, 4242), 1)
            self.assertEqual(json.loads((sd / "a.json").read_text())["state"], "STOPPED")
            self.assertEqual(json.loads((sd / "b.json").read_text())["state"], "RUNNING")

    def test_run_updates_remembers_the_session_and_starts_the_team_again(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d).resolve()
            cli, team, src, here = layout(home)
            (here / ".chat" / "lead-session.txt").write_text("645612ec-3edd-4394-ade2-028d30a5576b", encoding="utf-8")
            (here / ".chat" / "lang.txt").write_text("en", encoding="utf-8")
            with mock.patch.dict(os.environ, {"HOME": str(home)}), mock.patch.object(self_update.Path, "home", return_value=home), \
                    mock.patch.object(self_update.os, "execv") as ex, mock.patch.object(self_update.time, "sleep"):
                self.assertEqual(self_update.run(here, home), 0)
            calls = (home / "cli-calls.txt").read_text().splitlines()
            self.assertTrue(calls[0].startswith(f"update {TID} --bundle {src / 'bundles' / TID} --lock {src / 'bundle.lock.json'}"))
            self.assertEqual((here / ".chat" / "resume.next").read_text(), "645612ec-3edd-4394-ade2-028d30a5576b")
            argv = ex.call_args[0][1]
            self.assertEqual(argv[1:3], ["start", TID])
            self.assertIn(str(here.parent), argv)
            self.assertIn("--trial-unverified", argv)

    def test_the_installer_is_pulled_only_when_it_is_behind_and_clean(self):
        def git(cwd, *a):
            return subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True, env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        with tempfile.TemporaryDirectory() as d:
            up, me = Path(d) / "up", Path(d) / "me"
            up.mkdir()
            git(up, "init", "-q", "-b", "main")
            (up / "a.txt").write_text("1")
            git(up, "add", "."); git(up, "commit", "-qm", "one")
            subprocess.run(["git", "clone", "-q", str(up), str(me)], check=True, capture_output=True)
            self.assertEqual(self_update.pull_if_behind(me), "")                                 # up to date
            (up / "a.txt").write_text("2"); git(up, "commit", "-qam", "two")
            git(me, "fetch", "-q")
            (me / "mine.txt").write_text("my own change")
            self.assertEqual(self_update.pull_if_behind(me), "skipped")                           # your own changes: never touched
            (me / "mine.txt").unlink()
            self.assertEqual(self_update.pull_if_behind(me), "pulled")
            self.assertEqual((me / "a.txt").read_text(), "2")


if __name__ == "__main__":
    unittest.main()
