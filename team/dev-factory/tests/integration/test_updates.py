"""web/updates.py: a newer team build (digest differs) and a git checkout that is behind. Everything in a temporary home; no network."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "web"))
os.environ["AGENT_TEAM_NO_UPDATE_CHECK"] = "1"
import updates  # noqa: E402


def git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,
                   env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t"))


class TestUpdates(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        self.team = self.home / ".claude" / "agent-team" / "teams" / "dev-factory"
        (self.team / "data" / "config").mkdir(parents=True)
        self.src = self.tmp / "setup"
        self.src.mkdir()

    def install(self, digest="aaa", version="1.0.0"):
        (self.team / "active.json").write_text(json.dumps({"version": version, "digest": digest}))
        (self.team / "data" / "config" / "setup-source.json").write_text(json.dumps({"root": str(self.src)}))

    def lock(self, digest, version):
        (self.src / "bundle.lock.json").write_text(json.dumps({"bundles": [{"id": "dev-factory", "version": version, "digest": digest}]}))

    def test_nothing_installed_or_no_installer_folder_means_no_notice(self):
        self.assertEqual(updates.state(self.home)["team"], None)
        self.install()
        (self.team / "data" / "config" / "setup-source.json").write_text(json.dumps({"root": str(self.tmp / "gone")}))
        s = updates.state(self.home)
        self.assertEqual((s["team"], s["installer"]), (None, None))

    def test_same_digest_is_up_to_date_and_a_different_one_is_a_new_build(self):
        self.install("aaa", "1.0.0")
        self.lock("aaa", "1.0.0")
        self.assertIsNone(updates.state(self.home)["team"])
        self.lock("bbb", "1.1.0")
        self.assertEqual(updates.state(self.home)["team"], {"installed": "1.0.0", "available": "1.1.0"})

    def test_installer_checkout_behind_its_upstream(self):
        remote = self.tmp / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", "-b", "main", str(remote)], check=True)
        git(self.src, "init", "-q", "-b", "main")
        (self.src / "a.txt").write_text("1")
        git(self.src, "add", "-A")
        git(self.src, "commit", "-q", "-m", "one")
        git(self.src, "remote", "add", "origin", str(remote))
        git(self.src, "push", "-q", "-u", "origin", "main")
        self.install()
        self.lock("aaa", "1.0.0")
        self.assertIsNone(updates.state(self.home)["installer"])
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True)
        (other / "b.txt").write_text("2")
        git(other, "add", "-A")
        git(other, "commit", "-q", "-m", "two")
        git(other, "push", "-q", "origin", "main")
        git(self.src, "fetch", "-q")                      # the page does this itself in the background (not in tests)
        self.assertEqual(updates.state(self.home)["installer"], {"behind": 1})
        # another team (LPO) that remembers the same installer folder sees none of it: the folder ships only the DEV Factory
        lpo = self.home / ".claude" / "agent-team" / "teams" / "lpo-dev-team"
        (lpo / "data" / "config").mkdir(parents=True)
        (lpo / "active.json").write_text(json.dumps({"version": "1.0.0", "digest": "zzz"}))
        (lpo / "data" / "config" / "setup-source.json").write_text(json.dumps({"root": str(self.src)}))
        self.lock("bbb", "1.1.0")
        real = updates._team_id
        updates._team_id = lambda: "lpo-dev-team"
        try:
            s = updates.state(self.home)
        finally:
            updates._team_id = real
        self.assertEqual((s["team"], s["installer"]), (None, None))
        self.assertEqual(updates.state(self.home)["team"], {"installed": "1.0.0", "available": "1.1.0"})      # the DEV Factory itself still sees its update

    def test_no_path_leaves_the_module(self):
        self.install("aaa")
        self.lock("bbb", "2.0.0")
        self.assertNotIn(str(self.tmp), json.dumps(updates.state(self.home)))


if __name__ == "__main__":
    unittest.main()
