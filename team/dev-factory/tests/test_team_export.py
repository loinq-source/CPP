"""Export team: the zip, what stays out of it, and setup.sh on "another computer" (a temporary home)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "web"))
import chat  # noqa: E402
import team_export  # noqa: E402


class TestTeamExport(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="export-"))
        self.team, self.out = self.tmp / "src", self.tmp / "out dir"
        self.out.mkdir()
        for rel, body in {"manifest.json": json.dumps({"id": "demo-team", "version": "0.1.0"}), "run-team.sh": "#!/bin/bash\necho started \"$PWD\"\n",
                          "web/chat.py": "x", "web/__pycache__/a.pyc": "x", ".env": "TOKEN=1", "config/server.key": "k", ".claude/settings.local.json": "{}",
                          "build-lock.json": json.dumps({"id": "demo-team", "files": {}, "source": "/Users/me/private"}),
                          "results/report.md": "r", "results/.env": "T=1", "results/teams/other/manifest.json": "{}", "project/app.js": "a", "project/node_modules/x.js": "x",
                          ".chat/agents.json": "{}", ".chat/chat.jsonl": '{"t": 1, "from": "user", "text": "hi"}\n', ".chat/files/ab-pic.png": "p", ".chat/web.log": "token",
                          ".chat/lead-session.txt": "s", ".chat/project.path": "/Users/me/app", ".chat/permissions/a.json": "{}"}.items():
            f = self.team / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(body, encoding="utf-8")
        os.symlink("/etc/hosts", self.team / "web" / "link")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, data):
        res = team_export.build(self.team, self.team / ".chat", self.out, data, "en")
        z = zipfile.ZipFile(res["path"])
        self.addCleanup(z.close)
        return res, z, {n.removeprefix("demo-team/") for n in z.namelist()}

    def test_without_data_only_the_team(self):
        res, z, names = self.build(False)
        self.assertEqual(names, {"setup.sh", "setup.command", "README.txt", "team/manifest.json", "team/run-team.sh", "team/web/chat.py", "team/build-lock.json", "team/.chat/agents.json"})
        self.assertNotIn(b"/Users/me", z.read("demo-team/team/build-lock.json"))
        self.assertEqual(sorted(res["left_out"]), [".env", "config/server.key"])
        self.assertEqual(z.getinfo("demo-team/setup.sh").external_attr >> 16 & 0o777, 0o755)

    def test_with_data_the_work_and_the_chat_but_nothing_of_this_computer(self):
        _, _, names = self.build(True)
        self.assertLessEqual({"team/results/report.md", "team/project/app.js", "team/.chat/chat.jsonl", "team/.chat/files/ab-pic.png", "team/.chat/keep.next"}, names)
        for bad in ("results/.env", "results/teams", "node_modules", "web.log", "lead-session", "project.path", "permissions", "link"):
            self.assertFalse([n for n in names if bad in n], bad)

    def test_a_failed_export_leaves_nothing_behind(self):
        with mock.patch.object(zipfile.ZipFile, "write", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.build(False)
        self.assertEqual(list(self.out.iterdir()), [])
        (self.team / "manifest.json").write_text(json.dumps({"id": "x; rm -rf ~"}))
        with self.assertRaises(team_export.ExportError):
            self.build(False)

    def test_the_users_choice_of_folder(self):
        run = lambda: team_export.export(self.team, self.team / ".chat", False, "vi")
        with mock.patch.object(team_export, "pick_folder", return_value=(None, True)):
            self.assertEqual(run(), {"cancelled": True})
        with mock.patch.object(team_export, "pick_folder", return_value=(self.out, True)), mock.patch.object(team_export.subprocess, "run"):
            self.assertEqual(Path(run()["path"]).parent, self.out)

    @unittest.skipUnless(shutil.which("bash") and shutil.which("unzip") and os.name != "nt", "needs bash and unzip")
    def test_setup_installs_and_never_overwrites(self):
        res, _, _ = self.build(True)
        home, dl = self.tmp / "ho me", self.tmp / "down load"
        (home / "Desktop").mkdir(parents=True)
        subprocess.run(["unzip", "-q", res["path"], "-d", str(dl)], check=True)
        fake = self.tmp / "bin"
        fake.mkdir()
        (fake / "claude").write_text("#!/bin/sh\n")
        (fake / "claude").chmod(0o755)
        env = {**os.environ, "HOME": str(home), "PATH": f"{fake}:{Path(sys.executable).parent}:{os.environ['PATH']}"}
        go = lambda: subprocess.run(["bash", str(dl / "demo-team" / "setup.sh"), "--no-open"], env=env, capture_output=True, text=True, timeout=60)
        r = go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        first = home / "DevFactory" / "demo-team"
        (first / "mine.txt").write_text("keep")
        self.assertEqual(go().returncode, 0)
        self.assertEqual((first / "mine.txt").read_text(), "keep")
        self.assertTrue((home / "DevFactory" / "demo-team-2" / "run-team.sh").is_file())
        self.assertEqual(sorted(p.name for p in (home / "DevFactory").iterdir()), ["demo-team", "demo-team-2"])
        if sys.platform == "darwin":
            r = subprocess.run([str(home / "Desktop" / "Run demo-team.command")], env=env, capture_output=True, text=True, timeout=20)
            self.assertIn("started", r.stdout)

    def test_the_first_start_keeps_the_exported_chat_once(self):
        b = self.team / ".chat"
        (b / chat.KEEP_NEXT).touch()
        chat.reset(b)
        self.assertEqual(len(chat.history(b)), 1)
        chat.reset(b)
        self.assertEqual(chat.history(b), [])


if __name__ == "__main__":
    unittest.main()
