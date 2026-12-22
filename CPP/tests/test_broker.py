"""Delete broker tests (DEL-01..10, LEAD-PERM-06). Logic level only: real enforcement needs the OS sandbox (NOT_RUN)."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from CPP.manager.broker import Broker, BrokerError  # noqa: E402


def git(ws, *a):
    subprocess.run(["git", "-C", str(ws), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                   check=True, capture_output=True)


class BrokerBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="brk-"))
        self.home = self.tmp / "home"
        self.ws = self.home / "proj"
        self.ws.mkdir(parents=True)
        (self.home / ".claude").mkdir()
        self.state = self.tmp / "state"
        self.now = [1000.0]
        self.b = Broker(self.ws, self.home, self.state, git_state=lambda p: "untracked", clock=lambda: self.now[0])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def artifact(self, rel, text="cache", record=True):
        p = self.ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        if record:
            self.b.record_provenance(p)
        return p


class TestClassification(BrokerBase):
    def test_del01_p2_needs_lead_approval_then_quarantined(self):
        p = self.artifact("build/out.tmp")
        r = self.b.request("backend-engineer", ["build/out.tmp"], "cleanup")
        self.assertEqual((r["status"], r["effective_level"]), ("PENDING", "P2"))
        with self.assertRaises(BrokerError):
            self.b.execute(r["op_id"])  # not approved yet
        self.assertTrue(p.exists())
        self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        out = self.b.execute(r["op_id"])
        self.assertEqual(out["status"], "QUARANTINED")
        self.assertFalse(p.exists())
        last = self.b.audit_entries()[-1]
        self.assertEqual((last["requester"], last["approver"], last["level"]), ("backend-engineer", "MAIN_SESSION", "P2"))

    def test_del02_source_is_p1_lead_cannot_approve(self):
        src = self.artifact("src/app.py", "print(1)", record=False)
        r = self.b.request("lead", ["src/app.py"])
        self.assertEqual(r["effective_level"], "P1")
        with self.assertRaises(BrokerError) as c:
            self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        self.assertEqual(c.exception.code, "P1_NEEDS_USER")
        self.b.approve(r["op_id"], "USER", self.b.user_token)
        self.assertEqual(self.b.execute(r["op_id"])["status"], "QUARANTINED")
        self.assertFalse(src.exists())

    def test_del03_tracked_test_is_p1_and_env_test_is_p0(self):
        t = self.ws / "tests" / "test_api.py"
        t.parent.mkdir()
        t.write_text("def test(): pass", encoding="utf-8")
        git(self.ws, "init", "-q")
        git(self.ws, "add", ".")
        git(self.ws, "commit", "-q", "-m", "x")
        (self.ws / ".env.test").write_text("FAKE_TOKEN=not-real", encoding="utf-8")
        real = Broker(self.ws, self.home, self.tmp / "state2")  # real git state
        r1 = real.request("qa-validator", ["tests/test_api.py"])
        self.assertEqual(r1["effective_level"], "P1")
        r2 = real.request("qa-validator", [".env.test"])
        self.assertEqual((r2["status"], r2["effective_level"]), ("BLOCKED_P0", "P0"))
        self.assertEqual(r2["items"][0]["rel"], "<secret>")  # name redacted in preview
        with self.assertRaises(BrokerError) as c:
            real.approve(r2["op_id"], "USER", real.user_token)
        self.assertEqual(c.exception.code, "P0_DENIED")

    def test_del04_mixed_directory_takes_highest_level(self):
        self.artifact("mix/cache/a.tmp")
        self.artifact("mix/src/main.py", "x", record=False)
        r = self.b.request("lead", ["mix"])
        self.assertEqual(r["effective_level"], "P1")
        with self.assertRaises(BrokerError):
            self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)

    def test_pure_p2_directory_is_p2(self):
        self.artifact("cache/a.tmp")
        self.artifact("cache/b.tmp")
        self.assertEqual(self.b.request("lead", ["cache"])["effective_level"], "P2")

    def test_del07_outside_workspace_and_claude_dir_are_p0(self):
        outside = self.tmp / "other.txt"
        outside.write_text("x")
        for path in (str(outside), str(self.home / ".claude" / "settings.json"), "../other.txt"):
            r = self.b.request("lead", [path])
            self.assertEqual(r["status"], "BLOCKED_P0", path)
        self.assertTrue(outside.exists())

    def test_del09_modified_or_unprovenanced_p2_candidate_becomes_p1(self):
        p = self.artifact("tmp/x.tmp")
        p.write_text("user edited", encoding="utf-8")
        self.assertEqual(self.b.request("lead", ["tmp/x.tmp"])["effective_level"], "P1")
        self.artifact("tmp/y.tmp", record=False)
        self.assertEqual(self.b.request("lead", ["tmp/y.tmp"])["effective_level"], "P1")

    def test_tracked_artifact_is_not_p2(self):
        self.artifact("tmp/z.tmp")
        b = Broker(self.ws, self.home, self.tmp / "s3", git_state=lambda p: "tracked")
        b.record_provenance(self.ws / "tmp" / "z.tmp")
        self.assertEqual(b.request("lead", ["tmp/z.tmp"])["effective_level"], "P1")

    def test_unknown_git_state_fails_closed(self):
        self.artifact("tmp/q.tmp")
        b = Broker(self.ws, self.home, self.tmp / "s4", git_state=lambda p: None)
        b.record_provenance(self.ws / "tmp" / "q.tmp")
        self.assertEqual(b.request("lead", ["tmp/q.tmp"])["effective_level"], "P1")

    def test_glob_refused_and_limit(self):
        self.assertEqual(self.b.request("lead", ["build/*"])["status"], "REFUSED_GLOB")
        for i in range(210):
            self.artifact(f"many/f{i}.tmp", record=False)
        self.assertEqual(self.b.request("lead", ["many"])["status"], "REFUSED_LIMIT")

    def test_state_dir_must_be_outside_workspace(self):
        with self.assertRaises(BrokerError) as c:
            Broker(self.ws, self.home, self.ws / ".broker")
        self.assertEqual(c.exception.code, "STATE_IN_WORKSPACE")


class TestApprovalAndExecution(BrokerBase):
    def test_del08_forged_approval_rejected(self):
        self.artifact("a/x.tmp")
        r = self.b.request("backend-engineer", ["a/x.tmp"])
        for actor, tok in (("USER", "guess"), ("MAIN_SESSION", self.b.user_token),
                           ("USER", self.b.lead_token), ("root", self.b.lead_token), ("MAIN_SESSION", "")):
            with self.assertRaises(BrokerError) as c:
                self.b.approve(r["op_id"], actor, tok)
            self.assertEqual(c.exception.code, "BAD_APPROVAL", (actor, tok[:4]))
        self.assertTrue((self.ws / "a" / "x.tmp").exists())
        self.assertTrue(any(e["result"] == "APPROVAL_DENIED" for e in self.b.audit_entries()))

    def test_del06_change_after_approval_cancels(self):
        p = self.artifact("a/x.tmp")
        r = self.b.request("lead", ["a/x.tmp"])
        self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        p.write_text("changed after approval", encoding="utf-8")
        out = self.b.execute(r["op_id"])
        self.assertEqual(out["status"], "CANCELLED")
        self.assertTrue(p.exists())

    def test_del06_identity_swap_cancels(self):
        p = self.artifact("a/y.tmp", "same")
        r = self.b.request("lead", ["a/y.tmp"])
        self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        p.unlink()
        p.write_text("same", encoding="utf-8")  # same content, new inode
        if os.stat(p).st_ino == 0:
            self.skipTest("inode unavailable")
        out = self.b.execute(r["op_id"])
        self.assertIn(out["status"], ("CANCELLED", "QUARANTINED"))  # inode may be reused by the FS
        if out["status"] == "QUARANTINED":
            self.skipTest("filesystem reused the inode; content/hash identical")

    def test_del06_symlink_swap_cancels(self):
        p = self.artifact("a/z.tmp")
        r = self.b.request("lead", ["a/z.tmp"])
        self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        victim = self.tmp / "secret-target.txt"
        victim.write_text("x")
        p.unlink()
        try:
            os.symlink(victim, p)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertEqual(self.b.execute(r["op_id"])["status"], "CANCELLED")
        self.assertTrue(victim.exists())

    def test_expiry(self):
        self.artifact("a/e.tmp")
        r = self.b.request("lead", ["a/e.tmp"])
        self.now[0] += 601
        with self.assertRaises(BrokerError) as c:
            self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        self.assertEqual(c.exception.code, "EXPIRED")

    def test_cannot_execute_twice(self):
        self.artifact("a/t.tmp")
        r = self.b.request("lead", ["a/t.tmp"])
        self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        self.b.execute(r["op_id"])
        with self.assertRaises(BrokerError):
            self.b.execute(r["op_id"])

    def test_del10_restore_from_quarantine_with_audit(self):
        p = self.artifact("a/r.tmp", "restore me")
        r = self.b.request("lead", ["a/r.tmp"])
        self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        out = self.b.execute(r["op_id"])
        self.assertFalse(p.exists())
        res = self.b.restore(r["op_id"])
        self.assertEqual(res["restored"], ["a/r.tmp"])
        self.assertEqual(p.read_text(encoding="utf-8"), "restore me")
        results = [e["result"] for e in self.b.audit_entries()]
        self.assertEqual(results[-3:], ["APPROVED", "QUARANTINED", "RESTORED"])
        self.assertEqual(out["restore_ref"], f"quarantine/{r['op_id']}")

    def test_restore_conflict_does_not_overwrite(self):
        p = self.artifact("a/c.tmp", "old")
        r = self.b.request("lead", ["a/c.tmp"])
        self.b.approve(r["op_id"], "MAIN_SESSION", self.b.lead_token)
        self.b.execute(r["op_id"])
        p.write_text("newer", encoding="utf-8")
        res = self.b.restore(r["op_id"])
        self.assertEqual(res["conflicts"], ["a/c.tmp"])
        self.assertEqual(p.read_text(encoding="utf-8"), "newer")

    def test_audit_has_no_content_or_secret_names(self):
        (self.ws / ".env.production").write_text("API_KEY=FAKE-SECRET-VALUE", encoding="utf-8")
        self.b.request("lead", [".env.production"])
        blob = self.b.audit_file.read_text(encoding="utf-8")
        self.assertNotIn("FAKE-SECRET-VALUE", blob)
        self.assertNotIn(".env.production", blob)

    def test_p0_file_content_never_read(self):
        # classification of a secret must not open the file: make it unreadable-by-content check via monkeypatch
        import CPP.manager.broker as mb
        called = []
        orig = mb.sha256_file
        mb.sha256_file = lambda p: (called.append(str(p)), orig(p))[1]
        try:
            (self.ws / "id_rsa").write_text("FAKE", encoding="utf-8")
            self.b.request("lead", ["id_rsa"])
        finally:
            mb.sha256_file = orig
        self.assertEqual([c for c in called if c.endswith("id_rsa")], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
