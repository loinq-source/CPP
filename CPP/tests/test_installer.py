"""Installer / Manager tests. Use fake HOME dirs and fake fixtures only; no real credentials, no real ~/.claude."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packaging"))

from CPP.setup import uninstall_menu
import build_installer  # noqa: E402
from CPP.manager import cli  # noqa: E402
from CPP.manager.bundle import BundleError, verify_bundle  # noqa: E402
from CPP.manager.install import InstallError, NeedConfirm, derive_state, install_factory  # noqa: E402
from CPP.manager.launch import start_factory  # noqa: E402
from CPP.manager.registry import Ledger, Registry  # noqa: E402
from CPP.manager.utils import sha256_file  # noqa: E402
from CPP.manager.repair import inspect_release, repair_factory  # noqa: E402
from CPP.manager.rollback import rollback_factory  # noqa: E402
from CPP.manager.security import PolicyError, check_install_target, validate_workspace  # noqa: E402
from CPP.manager.update import update_factory  # noqa: E402
from CPP.manager.uninstall import uninstall_factory  # noqa: E402
from CPP.manager.install import shortcut_spec  # noqa: E402
from CPP.manager.utils import Journal, Paths, find_bash, recover_stale_journal, tree_manifest  # noqa: E402

SRC = ROOT / "team" / "dev-factory"


def chk(status):
    def f(ctx):
        return [{"id": "stub", "required": True, "status": status, "evidence": "stub"}]
    return f


def make_bundle(base: Path, name: str, version="1.0.0", mutate=None) -> tuple[Path, Path]:
    src = base / f"src-{name}"
    shutil.copytree(SRC, src, ignore=shutil.ignore_patterns("__pycache__"))
    m = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    m["version"] = version
    (src / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8", newline="\n")
    if mutate:
        mutate(src)
    out, lock = base / f"bundle-{name}", base / f"lock-{name}.json"
    build_installer.build(src, out, lock, None)
    return out, lock


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="atsetup-"))
        cls.bundle, cls.lock = make_bundle(cls.tmp, "v1")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="home-", dir=self.tmp))
        (self.home / ".claude").mkdir()
        self.settings = self.home / ".claude" / "settings.json"
        self.settings.write_text('{"user":"setting"}', encoding="utf-8")
        (self.home / ".claude" / "CLAUDE.md").write_text("mine", encoding="utf-8")
        (self.home / ".claude" / "agents").mkdir()
        (self.home / ".claude" / "agents" / "mine.md").write_text("agent", encoding="utf-8")
        self.paths = Paths(os.path.realpath(self.home))

    def install(self, checks=None, **kw):
        kw.setdefault("allow_unsigned", True)
        kw.setdefault("shortcuts", False)
        kw.setdefault("environ", {})
        kw.setdefault("confirm", lambda p: True)
        return install_factory(kw.pop("bundle", self.bundle), kw.pop("lock", self.lock), self.home,
                               checks=checks or chk("PASSED"), **kw)

    def snapshot_user(self):
        out = {}
        for p in (self.home / ".claude").rglob("*"):
            if p.is_file() and "agent-team" not in p.parts and "skills" not in p.parts:
                out[p.relative_to(self.home).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
        return out


class TestBundle(Base):
    def test_verify_ok_and_unsigned_refused(self):
        info = verify_bundle(self.bundle, self.lock, allow_unsigned=True)
        self.assertEqual(info["signature"], "UNSIGNED_ALLOWED")
        with self.assertRaises(BundleError) as c:
            verify_bundle(self.bundle, self.lock)
        self.assertEqual(c.exception.code, "SIGNATURE_UNVERIFIED")

    def test_set03_missing_and_tampered(self):  # SET-03
        with self.assertRaises(BundleError) as c:
            verify_bundle(self.tmp / "nope", self.lock, allow_unsigned=True)
        self.assertEqual(c.exception.code, "BUNDLE_MISSING")
        b, l = make_bundle(self.tmp, "tamper")
        (b / "CLAUDE.md").write_text("evil", encoding="utf-8")
        with self.assertRaises(BundleError) as c:
            verify_bundle(b, l, allow_unsigned=True)
        self.assertEqual(c.exception.code, "DIGEST_MISMATCH")
        self.assertFalse((self.paths.root).exists())

    def test_lead01_leader_dir_rejected(self):  # LEAD-01 / FAC-01
        def add_leader(src):
            (src / ".claude" / "agents" / "leader.md").write_text("---\nname: leader\ndescription: x\n---\n", encoding="utf-8")
        b, l = make_bundle(self.tmp, "leader", mutate=add_leader)
        with self.assertRaises(BundleError) as c:
            verify_bundle(b, l, allow_unsigned=True)
        self.assertEqual(c.exception.code, "LEADER_FORBIDDEN")

    def test_lead02_manifest_has_nine_no_leader(self):  # LEAD-02
        m = json.loads((self.bundle / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["team_lead"]["kind"], "main-session")
        self.assertEqual(len(m["agents"]), 10)
        self.assertFalse(any("leader" in a["id"] for a in m["agents"]))

    def test_secret_file_in_bundle_rejected(self):
        def add_env(src):
            (src / ".env").write_text("FAKE=1", encoding="utf-8")
        with self.assertRaises(SystemExit):
            make_bundle(self.tmp, "secret", mutate=add_env)

    def test_boot01_02_entrypoints(self):  # BOOT-01/02
        self.assertFalse((ROOT / "run-team.sh").exists())
        self.assertTrue((ROOT / "install.sh").is_file() and not (ROOT / "setup.sh").exists())
        self.assertTrue((self.bundle / "run-team.sh").is_file())

    def test_symlink_rejected(self):
        d = self.tmp / "linktree"
        d.mkdir(exist_ok=True)
        (d / "a").write_text("x")
        try:
            os.symlink(d / "a", d / "l")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        from CPP.manager.utils import UnsafeTree
        with self.assertRaises(UnsafeTree):
            tree_manifest(d)


class TestInstall(Base):
    def test_confirm_required_and_decline_have_no_side_effects(self):  # SET-04
        with self.assertRaises(NeedConfirm):
            install_factory(self.bundle, self.lock, self.home, allow_unsigned=True, confirm=None, environ={})
        r = self.install(confirm=lambda p: False)
        self.assertEqual(r["status"], "CANCELLED")
        self.assertFalse(self.paths.root.exists())

    def test_real_checks_never_ready_while_blocked(self):  # SET-08/09
        with mock.patch("manager.install.shutil.which", return_value=None):
            r = install_factory(self.bundle, self.lock, self.home, allow_unsigned=True, shortcuts=False,
                                environ={}, confirm=lambda p: True)
        self.assertEqual(r["state"], "CONFIG_REQUIRED")
        by = {c["id"]: c for c in r["checks"]}
        self.assertEqual(by["strict_isolation"]["status"], "BLOCKED")
        self.assertEqual(by["voice"]["status"], "CONFIG_REQUIRED")
        self.assertEqual(by["skills_inventory"]["status"], "PASSED")
        self.assertEqual(by["python_runtime"]["status"], "PASSED")
        self.assertTrue(Path(r["evidence"]).is_file())
        self.assertEqual(Registry(self.paths).get()["state"], "CONFIG_REQUIRED")

    def test_voice_check_passes_only_with_finished_voice_install(self):
        def voice(finished):
            home = Path(tempfile.mkdtemp(prefix="home-", dir=self.tmp))
            (home / ".claude").mkdir()
            vd = Paths(os.path.realpath(home)).models / "voice-vi"   # fake fixture files, never executed
            (vd / "venv" / "Scripts").mkdir(parents=True)
            (vd / "venv" / "Scripts" / "python.exe").write_text("fake", encoding="utf-8")
            if finished:
                (vd / "installed.txt").write_text("fake", encoding="utf-8")
            with mock.patch("manager.install.shutil.which", return_value=None):
                r = install_factory(self.bundle, self.lock, home, allow_unsigned=True, shortcuts=False,
                                    environ={}, confirm=lambda p: True, data_policy="reuse")
            return {c["id"]: c for c in r["checks"]}["voice"]["status"]
        self.assertEqual(voice(False), "CONFIG_REQUIRED")     # interpreter alone is not enough
        self.assertEqual(voice(True), "PASSED")

    def test_voice_check_for_japanese_needs_the_voicevox_registration(self):
        def voice(registered):
            home = Path(tempfile.mkdtemp(prefix="home-", dir=self.tmp))
            (home / ".claude").mkdir()
            if registered:
                vd = Paths(os.path.realpath(home)).models / "voice-ja"
                vd.mkdir(parents=True)
                (vd / "installed.txt").write_text("fake", encoding="utf-8")
            with mock.patch("manager.install.shutil.which", return_value=None):
                r = install_factory(self.bundle, self.lock, home, allow_unsigned=True, shortcuts=False, locale="ja",
                                    environ={}, confirm=lambda p: True, data_policy="reuse")
            return {c["id"]: c for c in r["checks"]}["voice"]
        self.assertEqual(voice(False)["status"], "CONFIG_REQUIRED")
        self.assertIn("voice-ja", voice(False)["evidence"])
        self.assertEqual(voice(True)["status"], "PASSED")
        self.assertIn("VOICEVOX", voice(True)["evidence"])

    def _voice_fixture(self, locale):
        from CPP.manager.install import voice_check
        home = Path(tempfile.mkdtemp(prefix="home-", dir=self.tmp))
        (home / ".claude").mkdir()
        paths = Paths(os.path.realpath(home))
        paths.root.mkdir(parents=True, exist_ok=True)
        reg = Registry(paths)
        reg.update("CONFIG_REQUIRED", "t", locale=locale, checks=[
            {"id": "strict_isolation", "required": True, "status": "BLOCKED", "evidence": "x"}, voice_check(paths.models, locale)])
        root = Path(tempfile.mkdtemp(prefix="setup-", dir=self.tmp))
        (root / "bundles" / "dev-factory").mkdir(parents=True)
        (root / "bundles" / "dev-factory" / "run-team.sh").write_text("#!/bin/bash\n", encoding="utf-8")
        S = json.loads((ROOT / "locales" / "vi.json").read_text(encoding="utf-8"))
        return paths, reg, root, S

    def test_install_sets_up_the_voice_for_the_chosen_language_and_refreshes_the_check(self):
        from CPP.setup import install_menu
        for locale, kind in (("ja", "voice-ja"), ("vi", "voice-vi"), ("en", "voice-vi")):
            paths, reg, root, S = self._voice_fixture(locale)
            calls, said = [], []

            def fake_call(cmd, **kw):
                calls.append(cmd)
                d = paths.models / kind
                (d / "venv" / "bin").mkdir(parents=True, exist_ok=True)
                (d / "venv" / "bin" / "python").write_text("fake", encoding="utf-8")   # what a finished vi install leaves
                (d / "installed.txt").write_text("fake", encoding="utf-8")
                return 0
            with mock.patch("manager.security.check_install_target", return_value=paths), \
                 mock.patch("setup.install_menu.subprocess.call", fake_call):
                self.assertTrue(install_menu.voice_step(root, locale, S, said.append, paths.home))
            self.assertEqual(len(calls), 1, locale)
            self.assertEqual(calls[0][1:], [(root / "bundles" / "dev-factory" / "run-team.sh").as_posix(), f"--{locale}", kind])
            v = {c["id"]: c for c in reg.get()["checks"]}["voice"]
            self.assertEqual(v["status"], "PASSED", locale)
            self.assertEqual(reg.get()["state"], "CONFIG_REQUIRED")      # isolation is still BLOCKED: the voice never makes it READY
            # run again: already set up, so the command is not started a second time
            with mock.patch("manager.security.check_install_target", return_value=paths), \
                 mock.patch("setup.install_menu.subprocess.call", fake_call):
                self.assertTrue(install_menu.voice_step(root, locale, S, said.append, paths.home))
            self.assertEqual(len(calls), 1, locale)

    def test_a_voice_that_is_not_set_up_never_fails_the_install(self):
        from CPP.setup import install_menu
        paths, reg, root, S = self._voice_fixture("ja")
        said = []
        with mock.patch("manager.security.check_install_target", return_value=paths), \
             mock.patch("setup.install_menu.subprocess.call", return_value=1):
            self.assertFalse(install_menu.voice_step(root, "ja", S, said.append, paths.home))
        self.assertEqual({c["id"]: c for c in reg.get()["checks"]}["voice"]["status"], "CONFIG_REQUIRED")
        self.assertIn("run-team.sh --ja voice-ja", said[-1])             # the one command to do it later
        with mock.patch("manager.security.check_install_target", return_value=paths), \
             mock.patch("setup.install_menu.subprocess.call", side_effect=OSError("no bash")):
            self.assertFalse(install_menu.voice_step(root, "ja", S, said.append, paths.home))

    def test_ready_only_when_all_required_pass(self):
        self.assertEqual(derive_state([{"required": True, "status": "PASSED"}, {"required": True, "status": "BLOCKED"}]),
                         "CONFIG_REQUIRED")
        self.assertEqual(derive_state([{"required": True, "status": "FAILED"}]), "ERROR")
        self.assertEqual(derive_state([{"required": False, "status": "FAILED"}, {"required": True, "status": "PASSED"}]),
                         "READY")

    def test_install_layout_and_user_config_untouched(self):  # SET-05/07, HOME-01, SEC-07
        before = self.snapshot_user()
        r = self.install()
        self.assertEqual(r["state"], "READY")
        t = self.paths.team
        self.assertTrue((t / "releases" / "1.0.0" / "run-team.sh").is_file())
        self.assertFalse((t / "releases" / "1.0.0" / ".claude" / "agents" / "leader.md").exists())
        self.assertTrue((t / "active.json").is_file())
        self.assertTrue((self.paths.manager / "bin" / "agent-team").is_file())
        self.assertTrue((self.paths.manager / ".venv").is_dir())
        self.assertTrue(self.paths.ledger.is_file())
        inv = json.loads(next((t / "profiles").glob("*/inventory.json")).read_text(encoding="utf-8"))
        self.assertEqual(len(inv["skills"]), 15)
        self.assertEqual(len(inv["acl"]["teammates"]), 10)
        self.assertEqual(len(inv["acl"]["lead"]["may_invoke"]), 15)
        self.assertFalse(inv["mapping_verified"])
        hs = json.loads(next((t / "profiles").glob("*/settings.json")).read_text(encoding="utf-8"))
        cmds = [h["command"] for ev in hs["hooks"].values() for m in ev for h in m["hooks"]]
        self.assertGreaterEqual(len(cmds), 5)
        self.assertEqual(hs["env"], {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"})
        self.assertIn("Bash(sudo *)", hs["permissions"]["deny"])
        self.assertNotIn("hooks", json.loads(self.settings.read_text(encoding="utf-8")))  # user settings untouched
        self.assertEqual(self.snapshot_user(), before)
        self.assertTrue((self.home / ".claude" / "skills" / "agent-team" / "SKILL.md").is_file())

    def test_idempotent_set11(self):
        self.install()
        r = self.install()
        self.assertEqual(r["status"], "ALREADY_INSTALLED")

    def test_adapter_name_conflict_not_overwritten(self):  # HOME-02
        d = self.home / ".claude" / "skills" / "agent-team"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("someone else's skill", encoding="utf-8")
        r = self.install()
        self.assertEqual((d / "SKILL.md").read_text(encoding="utf-8"), "someone else's skill")
        self.assertTrue(any("adapter" in w for w in r["warnings"]))

    def test_unowned_shortcut_not_overwritten(self):  # SET-11
        desk = self.home / "Desktop"
        desk.mkdir()
        name = (shortcut_spec(sys.platform) or shortcut_spec("darwin"))[0]
        (desk / name).write_text("mine", encoding="utf-8")
        r = self.install(shortcuts=True, desktop_dir=desk)
        self.assertEqual((desk / name).read_text(encoding="utf-8"), "mine")
        self.assertTrue(any("shortcut" in w for w in r["warnings"]))

    def test_home03_config_dir_conflict(self):
        with self.assertRaises(PolicyError) as c:
            self.install(environ={"CLAUDE_CONFIG_DIR": str(self.tmp / "elsewhere")})
        self.assertEqual(c.exception.code, "CONFIG_DIR_CONFLICT")
        self.assertFalse(self.paths.root.exists())

    def test_home02_claude_symlink_refused(self):
        other = Path(tempfile.mkdtemp(dir=self.tmp))
        shutil.rmtree(self.home / ".claude")
        try:
            os.symlink(other, self.home / ".claude", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(PolicyError) as c:
            self.install()
        self.assertEqual(c.exception.code, "CLAUDE_DIR_SYMLINK")

    def test_set10_failure_rolls_back(self):
        def boom(ctx):
            raise RuntimeError("disk full (simulated)")
        with self.assertRaises(RuntimeError):
            self.install(checks=boom)
        self.assertFalse((self.paths.team).exists())
        self.assertIsNone(Registry(self.paths).get())
        self.assertFalse(self.paths.lock_file.exists())

    def test_journal_recovery_after_crash(self):
        self.install()
        victim = self.paths.root / "leftover-from-crash"
        victim.mkdir()
        (victim / "f").write_text("x")
        j = Journal(self.paths.journal_file, "crash", "install")
        j.add(victim)  # status stays in-progress, lock absent => crashed tx
        removed = recover_stale_journal(self.paths)
        self.assertTrue(removed)
        self.assertFalse(victim.exists())

    def test_data_retained_reinstall_flow(self):  # UN-05
        self.install()
        (self.paths.data / "memory" / "note.txt").write_text("keep me", encoding="utf-8")
        uninstall_factory(self.home, confirm=lambda p: True, environ={})
        with self.assertRaises(NeedConfirm) as c:
            self.install()
        self.assertEqual(c.exception.code, "DATA_RETAINED")
        r = self.install(data_policy="reuse")
        self.assertEqual(r["state"], "READY")
        self.assertEqual((self.paths.data / "memory" / "note.txt").read_text(encoding="utf-8"), "keep me")


class TestUninstall(Base):
    def test_un01_keeps_data_manager_and_user_config(self):
        before = self.snapshot_user()
        self.install()
        (self.paths.data / "jobs" / "job1.json").write_text("{}", encoding="utf-8")
        (self.paths.backups / "b.txt").write_text("b", encoding="utf-8")
        r = uninstall_factory(self.home, confirm=lambda p: True, environ={})
        self.assertEqual(r["status"], "NOT_INSTALLED")
        self.assertTrue(r["data_retained"])
        self.assertFalse((self.paths.releases / "1.0.0").exists())
        self.assertFalse(self.paths.active_json.exists())
        self.assertTrue((self.paths.data / "jobs" / "job1.json").is_file())
        self.assertTrue((self.paths.backups / "b.txt").is_file())
        self.assertTrue((self.paths.manager / "bin" / "agent-team").is_file())
        inst = Registry(self.paths).get()
        self.assertEqual(inst["state"], "NOT_INSTALLED")
        self.assertTrue(inst["data_retained"])
        self.assertEqual(self.snapshot_user(), before)

    def test_global_run_team_skill_is_installed_kept_if_not_ours_and_removed_with_the_team(self):
        f = self.home / ".claude" / "skills" / "run-team" / "SKILL.md"
        self.install()
        text = f.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\nname: run-team\n"))
        self.assertIn("agent-team\" run dev-factory", text)
        self.assertIn("không chạy team trong phiên", text)
        self.assertIn(".claude/skills/run-team/SKILL.md", text)       # inside a team folder it defers to the Lead's own skill
        uninstall_factory(self.home, confirm=lambda p: True, environ={})
        self.assertFalse(f.exists())                               # ours and unchanged: removed with the team
        self.assertFalse(f.parent.exists())
        f.parent.mkdir(parents=True)
        f.write_text("my own run-team skill", encoding="utf-8")     # a skill of the user's with the same name
        r = self.install()
        self.assertEqual(f.read_text(encoding="utf-8"), "my own run-team skill")
        uninstall_factory(self.home, confirm=lambda p: True, environ={})
        self.assertEqual(f.read_text(encoding="utf-8"), "my own run-team skill")

    def test_un03_modified_file_kept_as_conflict(self):
        self.install()
        f = self.paths.releases / "1.0.0" / "CHANGELOG.md"
        f.write_text("user edit", encoding="utf-8")
        r = uninstall_factory(self.home, confirm=lambda p: True, environ={})
        self.assertIn("releases/1.0.0/CHANGELOG.md", r["kept"])
        self.assertEqual(f.read_text(encoding="utf-8"), "user edit")

    def test_un03_desktop_shortcut_removed_even_if_not_in_ledger(self):
        self.install()
        from CPP.manager.install import desktop_folder, shortcut_specs
        desk = desktop_folder(self.home)
        desk.mkdir(parents=True, exist_ok=True)
        mine = desk / "RunTeam.command"
        mine.write_text(shortcut_specs("darwin")[0][1], encoding="utf-8")
        old = desk / "DevFactory.command"
        old.write_text('#!/bin/bash\n"$HOME/.claude/agent-team/manager/bin/agent-team" menu\n', encoding="utf-8")
        other = desk / "ManageDevFactory.command"
        other.write_text("echo my own file", encoding="utf-8")
        from CPP.manager.utils import atomic_write_json
        led = self.paths.ledger
        d = json.loads(led.read_text()); d["shortcuts"] = {}; atomic_write_json(led, d)
        uninstall_factory(self.home, confirm=lambda p: True, environ={})
        self.assertFalse(mine.exists())
        self.assertFalse(old.exists())
        self.assertTrue(other.exists())

    def test_un02_purge_needs_separate_confirmation(self):
        self.install()
        with self.assertRaises(NeedConfirm):
            uninstall_factory(self.home, purge=True, confirm=lambda p: True, environ={})
        r = uninstall_factory(self.home, purge=True, confirm=lambda p: True, confirm_purge=lambda p: True, environ={})
        self.assertFalse(r["data_retained"])
        self.assertFalse(self.paths.data.exists())
        self.assertTrue((self.paths.manager / "bin" / "agent-team").is_file())
        self.assertTrue(self.settings.is_file())

    def test_uninstall_blocked_with_running_session(self):
        self.install()
        (self.paths.data / "sessions" / "s1.json").write_text('{"state":"RUNNING"}', encoding="utf-8")
        with self.assertRaises(InstallError) as c:
            uninstall_factory(self.home, confirm=lambda p: True, environ={})
        self.assertEqual(c.exception.code, "SESSION_ACTIVE")

    def test_uninstall_when_not_installed(self):
        self.assertEqual(uninstall_factory(self.home, confirm=lambda p: True, environ={})["status"], "NOT_INSTALLED")


class TestLifecycle(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.b2, cls.l2 = make_bundle(cls.tmp, "v2", "1.1.0")

    def test_update_then_rollback(self):  # UPD-01, LIFE-04
        self.install()
        (self.paths.data / "memory" / "m.txt").write_text("m", encoding="utf-8")
        seen = {}
        def conf(p):
            seen.update(p)
            return True
        r = update_factory(self.b2, self.l2, self.home, confirm=conf, allow_unsigned=True, checks=chk("PASSED"),
                           environ={})
        self.assertEqual(r["to"], "1.1.0")
        self.assertEqual(seen["from"], "1.0.0")
        act = json.loads(self.paths.active_json.read_text(encoding="utf-8"))
        self.assertEqual(act["version"], "1.1.0")
        self.assertEqual(act["previous"]["version"], "1.0.0")
        self.assertTrue((self.paths.releases / "1.0.0").is_dir())
        self.assertEqual((self.paths.data / "memory" / "m.txt").read_text(encoding="utf-8"), "m")
        r = rollback_factory(self.home, confirm=lambda p: True, checks=chk("PASSED"), environ={})
        self.assertEqual(r["to"], "1.0.0")
        self.assertEqual(json.loads(self.paths.active_json.read_text(encoding="utf-8"))["version"], "1.0.0")

    def test_upd03_worse_gate_rolls_back(self):
        self.install()
        before = self.paths.active_json.read_text(encoding="utf-8")
        with self.assertRaises(InstallError) as c:
            update_factory(self.b2, self.l2, self.home, confirm=lambda p: True, allow_unsigned=True,
                           checks=chk("FAILED"), environ={})
        self.assertEqual(c.exception.code, "GATE_FAILED")
        self.assertEqual(self.paths.active_json.read_text(encoding="utf-8"), before)
        self.assertFalse((self.paths.releases / "1.1.0").exists())
        self.assertEqual(Registry(self.paths).get()["version"], "1.0.0")
        self.assertEqual(Registry(self.paths).get()["state"], "READY")

    def test_upd02_blocked_by_session_and_downgrade_refused(self):
        self.install()
        (self.paths.data / "sessions" / "s.json").write_text('{"state":"RUNNING"}', encoding="utf-8")
        with self.assertRaises(InstallError) as c:
            update_factory(self.b2, self.l2, self.home, confirm=lambda p: True, allow_unsigned=True, environ={})
        self.assertEqual(c.exception.code, "SESSION_ACTIVE")
        (self.paths.data / "sessions" / "s.json").unlink()
        with self.assertRaises(InstallError) as c:
            update_factory(self.bundle, self.lock, self.home, confirm=lambda p: True, allow_unsigned=True, environ={})
        self.assertEqual(c.exception.code, "NOT_NEWER")

    def test_update_same_version_different_content_replaces_files_keeps_data(self):
        self.install()
        (self.paths.data / "config" / "keep.txt").parent.mkdir(parents=True, exist_ok=True)
        (self.paths.data / "config" / "keep.txt").write_text("mine", encoding="utf-8")
        old = json.loads(self.paths.active_json.read_text(encoding="utf-8"))["digest"]
        b3, l3 = make_bundle(self.tmp, "v1b", "1.0.0", mutate=lambda src: (src / "CHANGELOG.md").write_text("same version, new content\n", encoding="utf-8"))
        r = update_factory(b3, l3, self.home, confirm=lambda p: True, allow_unsigned=True, environ={}, checks=chk("PASSED"))
        self.assertTrue(r.get("refreshed"), r)
        self.assertNotEqual(json.loads(self.paths.active_json.read_text(encoding="utf-8"))["digest"], old)
        self.assertEqual(Registry(self.paths).get()["version"], "1.0.0")
        self.assertEqual((self.paths.data / "config" / "keep.txt").read_text(encoding="utf-8"), "mine")
        self.assertIn("same version", (self.paths.releases / "1.0.0" / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_repair_restores_missing_keeps_modified(self):
        self.install()
        rel = self.paths.releases / "1.0.0"
        (rel / "README.md").unlink()
        (rel / "CHANGELOG.md").write_text("edited", encoding="utf-8")
        rep = inspect_release(self.home, {})
        self.assertEqual(rep["missing"], ["README.md"])
        self.assertEqual(rep["modified"], ["CHANGELOG.md"])
        r = repair_factory(self.home, self.bundle, self.lock, confirm=lambda p: True, allow_unsigned=True,
                           checks=chk("PASSED"), environ={})
        self.assertEqual(r["restored"], ["README.md"])
        self.assertTrue((rel / "README.md").is_file())
        self.assertEqual((rel / "CHANGELOG.md").read_text(encoding="utf-8"), "edited")


class TestLaunchAndPolicy(Base):
    def test_set12_not_ready_refuses_and_installs_nothing(self):
        r = self.install(checks=chk("CONFIG_REQUIRED"))
        self.assertEqual(r["state"], "CONFIG_REQUIRED")
        with self.assertRaises(InstallError) as c:
            start_factory(self.home, self.home / "ws", environ={})
        self.assertEqual(c.exception.code, "NOT_READY")

    def test_start_ready_materializes_team_folder_and_runs(self):
        self.install()
        ws = self.home / "proj"
        ws.mkdir()
        calls = {}
        class P:
            def wait(self): return 0
        def runner(cmd, env, cwd):
            calls.update(cmd=cmd, cwd=cwd, ws=env["AGENT_TEAM_WORKSPACE"], tok=bool(env["AGENT_TEAM_MANAGER_TOKEN"]),
                         teams=env.get("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"))
            return P()
        self.assertEqual(start_factory(self.home, ws, runner=runner, environ={}), 0)
        self.assertTrue(calls["cmd"][1].endswith("dev-factory/run-team.sh") and calls["tok"])
        self.assertEqual(Path(calls["cwd"]), ws / "dev-factory")
        self.assertTrue((ws / "dev-factory" / ".claude" / "agents" / "qa-validator.md").is_file())
        self.assertTrue((ws / "dev-factory" / "CLAUDE.md").is_file())
        self.assertEqual(calls["teams"], "1")
        sess = list((self.paths.data / "sessions").glob("*.json"))
        self.assertEqual(json.loads(sess[0].read_text(encoding="utf-8"))["state"], "STOPPED")

    def test_old_project_copy_is_brought_up_to_the_release_with_a_backup(self):
        self.install()
        ws = self.home / "proj"
        ws.mkdir()
        class P:
            def wait(self): return 0
        run = lambda: start_factory(self.home, ws, runner=lambda c, e, cwd: P(), environ={})
        self.assertEqual(run(), 0)
        team = ws / "dev-factory"
        good = (team / "run-team.sh").read_text(encoding="utf-8")
        (team / "run-team.sh").write_text("old copy", encoding="utf-8")
        (team / "results").mkdir(exist_ok=True)
        (team / "results" / "mine.md").write_text("keep", encoding="utf-8")
        self.assertEqual(run(), 0)                                   # no TEAM_DIR_MODIFIED any more
        self.assertEqual((team / "run-team.sh").read_text(encoding="utf-8"), good)
        self.assertEqual((team / "results" / "mine.md").read_text(encoding="utf-8"), "keep")
        baks = list(ws.glob(".dev-factory-backup-*/run-team.sh"))
        self.assertEqual([b.read_text(encoding="utf-8") for b in baks], ["old copy"])

    def test_user_skill_edits_survive_a_refresh_but_other_changes_do_not(self):
        self.install()
        ws = self.home / "proj"
        ws.mkdir()
        class P:
            def wait(self): return 0
        run = lambda: start_factory(self.home, ws, runner=lambda c, e, cwd: P(), environ={})
        self.assertEqual(run(), 0)
        team = ws / "dev-factory"
        skill = next(p for p in (team / ".claude" / "skills").glob("*/SKILL.md") if p.parent.name != "run-team")
        rel = skill.relative_to(team).as_posix()
        skill.write_text(skill.read_text(encoding="utf-8") + "\nmy own line\n", encoding="utf-8")
        import hashlib
        (team / ".chat").mkdir(exist_ok=True)
        (team / ".chat" / "user-edits.json").write_text(json.dumps({"files": {rel: hashlib.sha256(skill.read_bytes()).hexdigest()}}))
        (team / "run-team.sh").write_text("tampered", encoding="utf-8")
        guard = team / ".claude" / "hooks" / "guard_paths.py"
        guard.write_text("tampered", encoding="utf-8")
        self.assertEqual(run(), 0)
        self.assertIn("my own line", skill.read_text(encoding="utf-8"))                 # kept: the user saved it from the page
        self.assertNotEqual(guard.read_text(encoding="utf-8"), "tampered")              # restored
        self.assertNotEqual((team / "run-team.sh").read_text(encoding="utf-8"), "tampered")
        skill.write_text("edited again behind the page's back", encoding="utf-8")        # hash no longer matches the record
        self.assertEqual(run(), 0)
        self.assertNotIn("behind the page", skill.read_text(encoding="utf-8"))
        # a record cannot protect a guard file
        (team / ".chat" / "user-edits.json").write_text(json.dumps({"files": {".claude/hooks/guard_paths.py": hashlib.sha256(b"tampered").hexdigest()}}))
        guard.write_text("tampered", encoding="utf-8")
        self.assertEqual(run(), 0)
        self.assertNotEqual(guard.read_text(encoding="utf-8"), "tampered")

    def test_trial_runs_when_not_ready_without_token_and_keeps_state(self):
        r = self.install(checks=chk("BLOCKED"))
        self.assertNotEqual(r["state"], "READY")
        ws = self.home / "proj"
        ws.mkdir()
        with self.assertRaises(InstallError):                       # normal start still refuses
            start_factory(self.home, ws, environ={})
        calls = {}
        class P:
            def wait(self): return 0
        def runner(cmd, env, cwd):
            calls.update(cmd=cmd, cwd=cwd, tok=env.get("AGENT_TEAM_MANAGER_TOKEN"), consent=env.get("AGENT_TEAM_CONSENTED"))
            return P()
        self.assertEqual(start_factory(self.home, ws, runner=runner, environ={"AGENT_TEAM_MANAGER_TOKEN": "x"}, trial=True), 0)
        self.assertIsNone(calls["tok"])                              # no Manager token
        self.assertEqual(calls["consent"], "1")                      # the one question was already answered: run-team.sh does not ask again
        self.assertIn("--accept-unverified-isolation", calls["cmd"])
        self.assertEqual(Registry(self.paths).get()["state"], r["state"])   # state never promoted

    def test_start_detects_modified_release(self):
        self.install()
        (self.paths.releases / "1.0.0" / "CLAUDE.md").write_text("tampered", encoding="utf-8")
        ws = self.home / "proj"
        ws.mkdir()
        with self.assertRaises(InstallError) as c:
            start_factory(self.home, ws, runner=lambda *a: 0, environ={})
        self.assertEqual(c.exception.code, "RELEASE_MODIFIED")

    def test_sec08_workspace_rules(self):
        h = self.home
        for bad, code in ((h / "missing", "WORKSPACE_MISSING"), (h, "WORKSPACE_IS_HOME"),
                          (h / ".claude", "WORKSPACE_IN_CLAUDE"), (self.tmp, "WORKSPACE_OUTSIDE_HOME")):
            with self.assertRaises(PolicyError) as c:
                validate_workspace(bad, h)
            self.assertEqual(c.exception.code, code, str(bad))
        (h / "ok").mkdir()
        self.assertTrue(validate_workspace(h / "ok", h).is_dir())

    def test_home04_private_rejected_and_unknown_team(self):
        self.assertEqual(cli.main(["status", "dev-factory", "--private"]), 2)
        self.assertEqual(cli.main(["status", "other-team"]), 2)


class TestWindowsSupport(Base):
    def test_manager_installs_cmd_wrapper_that_uses_venv_python(self):
        self.install()
        cmd = self.paths.manager / "bin" / "agent-team.cmd"
        self.assertTrue(cmd.is_file())
        text = cmd.read_bytes().decode("utf-8")
        self.assertIn("\r\n", text)
        self.assertIn(".venv\\Scripts\\python.exe", text)
        self.assertIn("-m manager.cli %*", text)
        self.assertIn("bin/agent-team.cmd", json.loads(self.paths.manager_ledger.read_text(encoding="utf-8"))["files"])

    def test_shortcut_spec_per_platform(self):
        from CPP.manager.install import shortcut_specs
        self.assertEqual(shortcut_spec("darwin")[0], "RunTeam.command")
        name, body = shortcut_spec("win32")
        self.assertEqual(name, "RunTeam.cmd")
        self.assertIn("agent-team.cmd", body)
        self.assertIn("run dev-factory", body)
        self.assertNotIn("menu", body)
        self.assertTrue(body.rstrip().endswith("pause"))
        self.assertIsNone(shortcut_spec("linux"))
        self.assertEqual(len(shortcut_specs("win32")), 1)      # ONE shortcut; it runs the team directly
        self.assertEqual(shortcut_specs("linux"), [])

    def test_one_shortcut_installed_old_three_cleaned_and_removed_with_ledger(self):
        desk = self.home / "Desktop"
        with mock.patch("manager.install.sys.platform", "win32"):
            self.install(shortcuts=True, desktop_dir=desk)
            self.assertEqual(sorted(p.name for p in desk.iterdir()), ["RunTeam.cmd"])
            led = Ledger(self.paths.ledger).load()          # simulate an older install that made three owned shortcuts
            for n in ("DevFactory", "RunTeamDevFactory", "ManageDevFactory"):
                p = desk / f"{n}.cmd"
                p.write_text("old", encoding="utf-8")
                led["shortcuts"][str(p)] = sha256_file(p)
            Ledger(self.paths.ledger).save(led)
            self.install(shortcuts=True, desktop_dir=desk)
        self.assertEqual(sorted(p.name for p in desk.iterdir()), ["RunTeam.cmd"])
        uninstall_factory(self.home, confirm=lambda p: True)
        self.assertEqual(list(desk.iterdir()), [])

    def test_run_command_updates_quietly_then_starts_the_team(self):
        from CPP.manager import cli
        calls = []
        real_main = cli.main
        with mock.patch("manager.cli._home", return_value=self.home), mock.patch("manager.cli._offer_update", lambda h: calls.append("offer")), \
                mock.patch("manager.launch.start_factory", lambda *a, **k: calls.append("start") or 0), \
                mock.patch("manager.cli.choose_workspace", lambda h: str(self.home / "DevFactory")), \
                mock.patch("builtins.input", lambda p="": "y"):          # the one access question, answered yes (only asked on a terminal)
            self.install(checks=chk("BLOCKED"))
            self.assertEqual(real_main(["run", "dev-factory"]), 0)
        self.assertEqual(calls[0], "offer")
        self.assertIn("start", calls)

    def test_menu_command_routes_to_run_update_version(self):
        import io
        from contextlib import redirect_stdout
        from CPP.manager import cli
        self.install(checks=chk("BLOCKED"))
        calls = []
        seq = iter(["3", "1", "2", "0"])
        out = io.StringIO()
        with redirect_stdout(out), mock.patch("manager.cli._home", return_value=self.home), \
                mock.patch("builtins.input", lambda p="": next(seq)), \
                mock.patch("manager.cli.main", lambda argv: calls.append(argv) or 0), \
                mock.patch("manager.cli._manage", lambda h: calls.append("manage") or 0):
            self.assertEqual(cli._menu(self.home), 0)
        self.assertIn("phiên bản : 1.0.0", out.getvalue())
        self.assertEqual(calls, [["start", "dev-factory"], "manage"])

    def test_reinstall_recreates_missing_shortcuts_without_touching_unowned(self):
        desk = self.home / "Desktop"
        with mock.patch("manager.install.sys.platform", "win32"):
            self.install(shortcuts=True, desktop_dir=desk)
            (desk / "RunTeam.cmd").unlink()
            r = self.install(shortcuts=True, desktop_dir=desk)
            self.assertEqual(r["status"], "ALREADY_INSTALLED")
            self.assertTrue((desk / "RunTeam.cmd").is_file())
            (desk / "RunTeam.cmd").write_text("mine", encoding="utf-8")            # edited by the user: not ours any more
            r = self.install(shortcuts=True, desktop_dir=desk)
        self.assertEqual((desk / "RunTeam.cmd").read_text(encoding="utf-8"), "mine")
        self.assertEqual(sum("not owned" in w for w in r["warnings"]), 1)

    def test_workspace_and_installer_folder_are_found_without_typing_paths(self):
        from CPP.manager import cli
        with mock.patch("builtins.input", side_effect=AssertionError("the workspace is never asked")):
            ws = cli.choose_workspace(self.home)               # no question: the default folder in the user's home
        self.assertEqual(Path(ws), self.home / "DevFactory")
        self.assertTrue(Path(ws).is_dir())
        (self.home / "Downloads" / "pkg" / "bundles" / "dev-factory").mkdir(parents=True)
        (self.home / "Downloads" / "pkg" / "bundle.lock.json").write_text("{}", encoding="utf-8")
        found = cli.find_setup_packages(self.home)
        self.assertIn((self.home / "Downloads" / "pkg").resolve(), found)
        with mock.patch("builtins.input", lambda p="": "x" if False else "1"), \
                mock.patch("manager.cli.find_setup_packages", return_value=[Path("a"), Path("b")]):
            self.assertEqual(cli.choose_setup_package(self.home), Path("a"))
        with mock.patch("manager.cli.pick_folder", return_value=None), \
                mock.patch("builtins.input", lambda p="": "0"):
            self.assertIsNone(cli.choose_workspace.__globals__["pick_folder"]("x"))

    @unittest.skipIf(sys.platform == "win32", "install.sh is for macOS/Linux")
    def test_install_sh_reuses_a_python_already_there_and_never_downloads_without_asking(self):
        import subprocess
        bin_ = self.tmp / "sh-bin"; bin_.mkdir()
        for t in ("bash", "ls", "sort", "dirname", "mktemp", "rm", "mkdir", "cat"):
            src = next(Path(d, t) for d in ("/bin", "/usr/bin") if Path(d, t).exists())
            (bin_ / t).symlink_to(src)                                       # a PATH with no python at all
        base = self.tmp / "pybase"
        fake = base / "cpython-3.99.0-test" / "bin" / "python3"
        env = dict(os.environ, PATH=str(bin_), AGENT_TEAM_PYBASE=str(base), HOME=str(self.tmp))
        env.pop("AGENT_TEAM_PYTHON", None)
        run = lambda: subprocess.run(["/bin/bash", str(ROOT / "install.sh")], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=60)
        r = run()
        self.assertEqual(r.returncode, 21)                                   # nothing on the machine, no terminal: says what to do, downloads nothing
        self.assertIn("No Python >= 3.10", r.stderr)
        self.assertFalse(base.exists())
        fake.parent.mkdir(parents=True)
        fake.write_text("#!/bin/sh\necho FAKE-PYTHON \"$@\"\n", encoding="utf-8"); fake.chmod(0o755)
        r = run()                                                            # a Python fetched earlier is found and used: no question, no download
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("FAKE-PYTHON", r.stdout)
        self.assertNotIn("Download", r.stderr)

    def test_claude_folder_is_found_or_created_without_asking(self):
        from CPP.setup import update_menu
        S = json.loads((ROOT / "locales" / "en.json").read_text(encoding="utf-8"))
        home, out = self.tmp / "ch-home", []
        home.mkdir()
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("manager.security.sys.platform", "linux"):   # macOS insists on /Users/<name>; a temp home is not
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
            self.assertTrue(update_menu.ensure_claude_folder(S, out.append, home))      # not there yet: the base folder is created
            self.assertTrue((home / ".claude").is_dir())
            self.assertIn(str(home.resolve() / ".claude"), out[-1])
            (home / ".claude" / "keep.txt").write_text("mine", encoding="utf-8")
            self.assertTrue(update_menu.ensure_claude_folder(S, out.append, home))      # already there: used as it is, nothing touched
            self.assertEqual((home / ".claude" / "keep.txt").read_text(encoding="utf-8"), "mine")
            self.assertEqual(len(out), 2)
            other = self.tmp / "ch-file"; other.mkdir(); (other / ".claude").write_text("x", encoding="utf-8")
            self.assertFalse(update_menu.ensure_claude_folder(S, out.append, other))     # a FILE named .claude: refused, with the reason
            self.assertTrue(out[-1].startswith("Cannot use"))
            link = self.tmp / "ch-link"; link.mkdir(); (link / ".claude").symlink_to(home / ".claude")
            self.assertFalse(update_menu.ensure_claude_folder(S, out.append, link))      # a symlink: refused
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.tmp / "elsewhere")}), mock.patch("manager.security.sys.platform", "linux"):
            self.assertFalse(update_menu.ensure_claude_folder(S, out.append, home))      # Claude Code configured elsewhere: say so, do not guess

    def test_running_the_team_offers_update_when_installer_folder_has_another_build(self):
        from CPP.manager import cli
        from CPP.manager.install import remember_setup_source
        self.install()
        self.assertIsNone(cli.newer_build_available(self.home))             # no installer folder remembered
        remember_setup_source(self.paths, self.tmp)
        self.assertIsNone(cli.newer_build_available(self.home))             # remembered folder is not a Setup package
        pkg = self.tmp / "pkg"
        (pkg / "bundles" / "dev-factory").mkdir(parents=True)
        digest = json.loads(self.paths.active_json.read_text(encoding="utf-8"))["digest"]
        (pkg / "bundle.lock.json").write_text(json.dumps({"bundles": [{"id": "dev-factory", "version": "9.9.9", "digest": digest}]}), encoding="utf-8")
        remember_setup_source(self.paths, pkg)
        self.assertIsNone(cli.newer_build_available(self.home))             # same build: nothing to offer
        (pkg / "bundle.lock.json").write_text(json.dumps({"bundles": [{"id": "dev-factory", "version": "9.9.9", "digest": "x" * 64}]}), encoding="utf-8")
        src, new, old = cli.newer_build_available(self.home)
        self.assertEqual((src.name, new), ("pkg", "9.9.9"))
        calls = []
        with mock.patch("builtins.input", lambda p="": self.fail("the update must not ask anything")), mock.patch("manager.cli.main", lambda argv: calls.append(argv) or 0):
            cli._offer_update(self.home)
        self.assertEqual(calls[0][:2], ["update", "dev-factory"])
        self.assertIn("--allow-unsigned", calls[0])
        with mock.patch("builtins.input", lambda p="": self.fail("the update must not ask anything")), mock.patch("manager.cli.main", lambda argv: 0):
            cli._offer_update(self.home)

    def test_single_consent_when_the_team_starts(self):
        self.install(checks=chk("BLOCKED"))
        import io
        asked = []
        def fake_input(prompt=""):
            asked.append(prompt)
            return "y"
        started = []
        with mock.patch("builtins.input", fake_input), mock.patch("sys.stdin.isatty", lambda: True), \
             mock.patch("manager.launch.start_factory", lambda home, ws, trial=False: started.append(trial) or 0), \
             mock.patch("manager.cli._home", lambda: self.home):
            cli.main(["start", "dev-factory", "--workspace", str(self.home / "DevFactory")])
        self.assertEqual(len(asked), 1)
        self.assertIn("đầy đủ máy tính", asked[0])               # the one question: may the team use the whole computer
        self.assertEqual(started, [True])
        asked.clear(); started.clear()
        with mock.patch("builtins.input", lambda p="": "n"), mock.patch("sys.stdin.isatty", lambda: True), \
             mock.patch("manager.launch.start_factory", lambda home, ws, trial=False: started.append(trial) or 0), \
             mock.patch("manager.cli._home", lambda: self.home):
            self.assertEqual(cli.main(["start", "dev-factory", "--workspace", str(self.home / "DevFactory")]), 1)
        self.assertEqual(started, [])                             # no consent, no start

    def test_install_update_repair_ask_nothing(self):
        self.install()
        with mock.patch("builtins.input", lambda p="": self.fail("must not ask: " + p)):
            self.assertTrue(cli._proceed({"action": "update"}))

    def test_installer_menu_update_and_remove_installer(self):
        from CPP.setup import update_menu
        self.install()
        msgs = []
        self.assertEqual(update_menu.update_installer(msgs.append, lambda p: self.fail("no question"), self.home), 0)
        self.assertTrue(any("Manager updated" in m for m in msgs))
        self.assertEqual(update_menu.update_installer(msgs.append, lambda p: self.fail("no question"), self.home), 0)   # asks nothing
        for bad in (self.home, self.home / ".claude", self.tmp):     # never home, ~/.claude or a folder that is not a Setup package
            self.assertEqual(update_menu.remove_installer(bad, msgs.append, lambda p: "y", self.home), 1)
        self.assertEqual(update_menu.remove_installer(ROOT, msgs.append, lambda p: "wrong", self.home), 1)   # wrong word: nothing deleted
        self.assertTrue((ROOT / "install.sh").is_file())

    def test_locale_menus_have_real_newlines(self):
        for lg in ("vi", "en", "ja"):
            d = json.loads((ROOT / "locales" / f"{lg}.json").read_text(encoding="utf-8"))
            for k in ("menu", "update_menu", "uninstall_menu"):
                self.assertNotIn("\\n", d[k]); self.assertIn("\n", d[k])

    def test_version_command_reports_state_and_setup_folder(self):
        import io
        from contextlib import redirect_stdout
        from CPP.manager import cli
        from CPP.manager.install import remember_setup_source
        self.install(checks=chk("BLOCKED"))
        remember_setup_source(self.paths, self.tmp)           # not a Setup folder: must be ignored, not crash
        out = io.StringIO()
        with redirect_stdout(out), mock.patch("manager.cli._home", return_value=self.home):
            self.assertEqual(cli.main(["version", "dev-factory"]), 0)
        text = out.getvalue()
        self.assertIn("phiên bản : 1.0.0", text)
        self.assertIn("trạng thái : CONFIG_REQUIRED", text)
        self.assertIn("stub = BLOCKED", text)
        self.assertIn("Chưa nhớ thư mục bộ cài", text)

    def test_find_bash_never_uses_wsl_launcher(self):
        with mock.patch("manager.utils.sys.platform", "win32"):
            d = Path(tempfile.mkdtemp(dir=self.tmp))
            wsl = d / "System32" / "bash.exe"
            wsl.parent.mkdir()
            wsl.write_text("x")
            self.assertIsNone(find_bash({"AGENT_TEAM_BASH": str(wsl), "PATH": ""}))
            gitroot = d / "Git"
            (gitroot / "bin").mkdir(parents=True)
            (gitroot / "bin" / "bash.exe").write_text("x")
            self.assertEqual(find_bash({"AGENT_TEAM_BASH": str(gitroot / "bin" / "bash.exe")}),
                             str(gitroot / "bin" / "bash.exe"))
            self.assertEqual(find_bash({"ProgramFiles": str(d), "PATH": ""}), str(gitroot / "bin" / "bash.exe"))
            self.assertIsNone(find_bash({"PATH": ""}))

    def test_find_bash_is_plain_bash_on_posix(self):
        with mock.patch("manager.utils.sys.platform", "darwin"):
            self.assertEqual(find_bash({}), "bash")

    def test_launcher_scripts_exist_and_are_not_admin_only(self):
        self.assertTrue((ROOT / "install.ps1").is_file())
        self.assertFalse((ROOT / "setup.ps1").exists())
        self.assertIn("Administrator", (ROOT / "install.ps1").read_text(encoding="utf-8"))


class TestWhatTheUserHit(Base):
    """Update / uninstall that "did nothing" and a language that was never remembered (found by running the installer for real)."""

    def sess(self, name, **d):
        (self.paths.data / "sessions").mkdir(parents=True, exist_ok=True)
        f = self.paths.data / "sessions" / f"{name}.json"
        f.write_text(json.dumps(d), encoding="utf-8")
        return f

    def test_closed_window_leaves_no_blocking_session(self):
        from CPP.manager.uninstall import active_sessions
        from CPP.manager.utils import pid_alive
        self.install()
        self.assertTrue(pid_alive(os.getpid()))
        self.assertFalse(pid_alive(2 ** 22 + 12345))
        dead = self.sess("dead", state="RUNNING", pid=2 ** 22 + 12345, at="2026-01-01T00:00:00+00:00")
        old = self.sess("old", state="RUNNING", at="2020-01-01T00:00:00+00:00")             # older record without a pid
        live = self.sess("live", state="RUNNING", pid=os.getpid(), at="2020-01-01T00:00:00+00:00")
        fresh = self.sess("fresh", state="STARTING", at=__import__("manager.utils", fromlist=["now_iso"]).now_iso())
        bare = self.sess("bare", state="RUNNING")                                           # nothing known: safe side = running
        self.assertEqual(sorted(active_sessions(self.paths)), ["bare", "fresh", "live"])
        for f in (dead, old):
            d = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual((d["state"], d["stale"]), ("STOPPED", True))                   # marked, not deleted
        for f in (live, fresh, bare):
            f.unlink()
        self.assertEqual(active_sessions(self.paths), [])

    def test_uninstall_and_update_are_not_blocked_by_a_closed_team_window(self):
        self.install()
        self.sess("gone", state="RUNNING", pid=2 ** 22 + 777, at="2026-01-01T00:00:00+00:00")
        r = uninstall_factory(self.home, confirm=lambda p: True)
        self.assertEqual(r["status"], "NOT_INSTALLED")
        self.assertIn("removed_items", r)

    def test_launch_writes_the_pid_and_passes_the_installer_language(self):
        self.install(locale="ja")
        self.assertEqual(Registry(self.paths).get()["locale"], "ja")
        got = {}
        class P:
            def wait(self): return 0
        def runner(cmd, env, cwd):
            got["cmd"] = cmd
            got["session"] = [json.loads(f.read_text(encoding="utf-8")) for f in (self.paths.data / "sessions").glob("*.json")]
            return P()
        ws = self.home / "ws"
        ws.mkdir()
        self.assertEqual(start_factory(self.home, ws, runner=runner, environ={}, trial=True), 0)
        self.assertIn("--ja", got["cmd"])
        self.assertEqual(got["session"][0]["pid"], os.getpid())

    def test_language_is_remembered_and_changeable(self):
        import io
        from contextlib import redirect_stdout
        from CPP.manager import cli
        self.install(locale="en")
        out = io.StringIO()
        with redirect_stdout(out), mock.patch("manager.cli._home", return_value=self.home):
            self.assertEqual(cli.main(["language", "dev-factory", "vi"]), 0)
            self.assertEqual(Registry(self.paths).get()["locale"], "vi")
            self.assertIn("Tiếng Việt", out.getvalue())
            self.assertEqual(cli.main(["language", "dev-factory", "ja"]), 0)
        self.assertEqual(Registry(self.paths).get()["locale"], "ja")
        self.assertFalse(cli.set_locale(self.home, "fr"))

    def test_manager_menu_has_a_language_entry_in_every_language(self):
        from CPP.manager import cli
        for code in ("vi", "en", "ja"):
            self.assertIn("[4]", cli.MSG[code]["menu"])
            for k in cli.MSG["vi"]:
                self.assertIn(k, cli.MSG[code])

    def test_same_build_update_says_up_to_date_instead_of_an_error(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        from CPP.manager import cli
        self.install(locale="en")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), mock.patch("manager.cli._home", return_value=self.home):
            rc = cli.main(["update", "dev-factory", "--bundle", str(self.bundle), "--lock", str(self.lock), "--allow-unsigned"])
        self.assertEqual(rc, 0)
        self.assertIn("latest version", out.getvalue())
        self.assertNotIn("NOT_NEWER", out.getvalue() + err.getvalue())

    def test_installer_menu_refreshes_the_installed_manager_before_updating_and_removing(self):
        from CPP.setup import update_menu
        self.install()
        seen = []
        with mock.patch("setup.update_menu.refresh_manager", lambda h=None, out=print, S=None: seen.append("refresh") or True), \
                mock.patch("setup.update_menu.call", lambda a, h=None, out=print, S=None: seen.append(a[0]) or 0), \
                mock.patch("setup.uninstall_menu.call", lambda a, h=None, out=print, S=None: seen.append(a[0]) or 0):
            update_menu.update(ROOT, home=self.home, allow_unsigned=True)
            update_menu.repair(ROOT, home=self.home, allow_unsigned=True)
            seq = iter(["1", "y", "n"])
            uninstall_menu.run(ROOT, {"uninstall_menu": "m", "uninstall_ask": "a", "uninstall_cancel": "c", "purge_prompt": "p", "invalid": "i"}, lambda p="": next(seq), lambda *a: None, self.home)
        self.assertEqual(seen, ["refresh", "update", "refresh", "repair", "refresh", "uninstall"])

    def test_refresh_manager_runs_for_real_and_is_quiet_without_a_manager(self):
        from CPP.setup import update_menu
        self.assertFalse(update_menu.refresh_manager(self.home))       # nothing installed yet: no error, no output
        self.install()
        msgs = []
        self.assertTrue(update_menu.refresh_manager(self.home, msgs.append))

    def test_setup_menu_language_entry_saves_the_choice(self):
        from CPP.setup import main as setup_main
        self.install(locale="en")
        seq = iter(["2", "6", "1", "0"])            # start in English, [6] Language, Vietnamese, exit
        out = []
        with mock.patch.dict(os.environ, {"AGENT_TEAM_NO_DIALOG": "1"}):
            self.assertEqual(setup_main.main(lambda p="": next(seq), out.append, self.home), 0)
        self.assertEqual(Registry(self.paths).get()["locale"], "vi")
        self.assertTrue(any("[6]" in str(m) for m in out))
        self.assertTrue(any("Đã lưu ngôn ngữ" in str(m) for m in out))

    def test_vietnamese_output_does_not_crash_a_legacy_console_code_page(self):
        import subprocess
        self.install(locale="en")
        env = dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="cp1258", USERPROFILE=str(self.home), HOME=str(self.home), PYTHONPATH=str(ROOT))
        env.pop("PYTHONIOENCODING")                      # the real console: stdout uses the legacy code page unless the code fixes it
        r = subprocess.run([sys.executable, "-m", "manager.cli", "language", "dev-factory", "vi"], capture_output=True, env=env, cwd=ROOT, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertIn("Đã đổi ngôn ngữ".encode("utf-8"), r.stdout)
        self.assertNotIn(b"UnicodeEncodeError", r.stderr)
        from CPP.manager.install import WRAPPER, WRAPPER_CMD
        for wrapper in (WRAPPER, WRAPPER_CMD):
            self.assertIn("PYTHONUTF8=1", wrapper)

    def test_uninstall_asks_one_simple_yes_in_the_chosen_language(self):
        import io
        from contextlib import redirect_stdout
        from CPP.manager import cli
        self.install(locale="vi")
        asked = []
        def fake_input(p=""):
            asked.append(p)
            return "y"
        out = io.StringIO()
        with redirect_stdout(out), mock.patch("manager.cli._home", return_value=self.home), mock.patch("builtins.input", fake_input), \
                mock.patch("sys.stdin.isatty", lambda: True):
            self.assertEqual(cli.main(["uninstall", "dev-factory"]), 0)
        self.assertEqual(len(asked), 1)
        self.assertIn("[y/N]", asked[0])
        self.assertIn("Gỡ DEV Team", asked[0])
        self.assertNotIn("Type 'dev-factory'", asked[0])
        self.assertIn("Đã gỡ team", out.getvalue())
        inst = Registry(self.paths).get()
        self.assertTrue(inst is None or inst.get("state") == "NOT_INSTALLED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
