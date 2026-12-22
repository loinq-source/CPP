"""/runteam --<id>: the global skill, the generated-team registry, `agent-team teams|register|run <id>`. Platform independent (Paths on a temp home)."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from CPP.manager import cli
from CPP.manager import generated  # noqa: E402
from CPP.manager.install import RUN_SKILL, RUNTEAM_SKILL, InstallError, install_manager  # noqa: E402
from CPP.manager.uninstall import _remove_run_skill  # noqa: E402
from CPP.manager.utils import Journal, Paths, read_json, sha256_file  # noqa: E402


def make_team(folder: Path, tid, entry=True):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps({"id": tid, "kind": "team"}), encoding="utf-8")
    if entry:
        (folder / "run-team.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    return folder


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name).resolve()
        self.paths = Paths(self.home)
        p = mock.patch("manager.generated.check_install_target", lambda h, e=None: self.paths)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)


class Registry(Base):
    def test_register_list_and_run(self):
        t = make_team(self.home / "Teams" / "dev", "dev")
        self.assertEqual(generated.register(self.home, t)["id"], "dev")
        self.assertEqual(generated.available(self.home), {"dev": str(t)})
        calls = []
        self.assertEqual(generated.run_generated(self.home, "dev", runner=lambda c, e, cwd: calls.append((c, cwd)) or 0, environ={}), 0)
        self.assertTrue(calls[0][0][1].endswith("run-team.sh"))
        self.assertEqual(calls[0][1], str(t))

    def test_unknown_id_lists_the_available_ones(self):
        generated.register(self.home, make_team(self.home / "a", "dev"))
        generated.register(self.home, make_team(self.home / "b", "dev2"))
        with self.assertRaises(InstallError) as cm:
            generated.run_generated(self.home, "nope", runner=lambda *a: 0, environ={})
        self.assertEqual(cm.exception.code, "TEAM_UNKNOWN")
        self.assertIn("dev, dev2", cm.exception.message)

    def test_ids_must_not_clash_with_the_original_team_or_be_shell_tricks(self):
        for bad in ("dev-factory", "run-team", "Dev", "a b", "x;rm", "../x", ""):
            with self.assertRaises(InstallError, msg=bad):
                generated.run_generated(self.home, bad, runner=lambda *a: 0, environ={})
        with self.assertRaises(InstallError):
            generated.register(self.home, make_team(self.home / "f", "dev-factory"))
        with self.assertRaises(InstallError):
            generated.register(self.home, make_team(self.home / "g", "x", entry=False))      # no run-team.sh

    def test_same_id_for_another_folder_is_refused_but_a_vanished_team_is_dropped(self):
        a = make_team(self.home / "a", "dev")
        generated.register(self.home, a)
        with self.assertRaises(InstallError) as cm:
            generated.register(self.home, make_team(self.home / "b", "dev"))
        self.assertEqual(cm.exception.code, "TEAM_ID_TAKEN")
        for f in a.iterdir():
            f.unlink()
        a.rmdir()
        self.assertEqual(generated.available(self.home), {})
        generated.register(self.home, make_team(self.home / "b", "dev"))                      # the id is free again

    def test_folder_outside_home_or_in_the_manager_is_refused(self):
        with tempfile.TemporaryDirectory() as other:
            with self.assertRaises(InstallError):
                generated.register(self.home, make_team(Path(other), "dev"))
        with self.assertRaises(InstallError):
            generated.register(self.home, make_team(self.paths.root / "x", "dev"))

    def test_scan_finds_teams_in_devfactory_without_registering(self):
        make_team(self.home / "DevFactory" / "proj" / "dev3", "dev3")
        self.assertIn("dev3", generated.available(self.home))


STUB = """#!/bin/bash
{ echo "ARGS=$*"; echo "PWD=$PWD"; echo "CONSENTED=${AGENT_TEAM_CONSENTED:-}"; echo "TOKEN=${AGENT_TEAM_MANAGER_TOKEN:-}"; echo "NOBROWSER=${AGENT_TEAM_NO_BROWSER:-}"; } > ran.txt
"""


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class RunLikeTheOriginal(Base):
    def run_stub(self, env_extra=None, locale="vi"):
        t = make_team(self.home / "Teams" / "dev", "dev")
        (t / "run-team.sh").write_text(STUB, encoding="utf-8")
        generated.register(self.home, t)
        env = dict(os.environ, AGENT_TEAM_NO_BROWSER="1", **(env_extra or {}))
        with mock.patch("manager.generated.Registry") as R:
            R.return_value.get.return_value = {"locale": locale}
            code = generated.run_generated(self.home, "dev", environ=env)
        return code, dict(l.split("=", 1) for l in (t / "ran.txt").read_text(encoding="utf-8").splitlines())

    def test_runs_in_the_team_folder_with_the_language_flag_and_no_browser(self):
        code, got = self.run_stub()
        self.assertEqual(code, 0)
        self.assertEqual(got["ARGS"], "--vi")
        self.assertTrue(got["PWD"].endswith("Teams/dev"))
        self.assertEqual(got["NOBROWSER"], "1")

    def test_nothing_inherited_can_answer_the_consent_question(self):
        _, got = self.run_stub({"AGENT_TEAM_CONSENTED": "1", "AGENT_TEAM_MANAGER_TOKEN": "x"})
        self.assertEqual((got["CONSENTED"], got["TOKEN"]), ("", ""))

    def test_language_follows_the_manager_choice(self):
        self.assertEqual(self.run_stub(locale="ja")[1]["ARGS"], "--ja")

    def test_a_team_folder_that_is_home_or_inside_claude_is_refused(self):
        generated.register(self.home, make_team(self.home / "Teams" / "dev", "dev"))
        teams = {"dev": {"path": str(self.paths.claude / "x")}}
        make_team(self.paths.claude / "x", "dev")
        with mock.patch("manager.generated.available", lambda h: {"dev": str(self.paths.claude / "x")}):
            with self.assertRaises(InstallError):
                generated.run_generated(self.home, "dev", runner=lambda *a: 0, environ={})


class Voice(Base):
    def test_voice_check_finds_the_shared_pack_and_the_legacy_one(self):
        from CPP.manager.install import voice_check
        (self.paths.models / "voice-ja").mkdir(parents=True)
        self.assertEqual(voice_check(self.paths.models, "ja", self.paths.legacy_models)["status"], "CONFIG_REQUIRED")
        (self.paths.models / "voice-ja" / "installed.txt").write_text("ok")
        self.assertEqual(voice_check(self.paths.models, "ja", self.paths.legacy_models)["status"], "PASSED")
        (self.paths.models / "voice-ja" / "installed.txt").unlink()
        (self.paths.legacy_models / "voice-ja").mkdir(parents=True)
        (self.paths.legacy_models / "voice-ja" / "installed.txt").write_text("ok")
        self.assertEqual(voice_check(self.paths.models, "ja", self.paths.legacy_models)["status"], "PASSED")

    def test_the_shared_folder_is_one_for_all_teams(self):
        self.assertEqual(self.paths.models, self.paths.root / "models")


class Cli(Base):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("manager.cli._home", lambda: self.home), mock.patch("manager.cli._loc", lambda h: "en"), redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_teams_register_run_unknown(self):
        t = make_team(self.home / "w" / "devinter", "devinter")
        self.assertEqual(self.run_cli("register", str(t))[0], 0)
        code, out, _ = self.run_cli("teams")
        self.assertEqual((code, out.split("\t")[0]), (0, "devinter"))
        code, _, err = self.run_cli("run", "ghost")
        self.assertEqual(code, 1)
        self.assertIn("devinter", err)
        self.assertIn("TEAM_UNKNOWN", err)
        self.assertEqual(self.run_cli("teams")[0], 0)


class Skill(Base):
    def test_skill_installed_with_ledger_and_removed_only_when_unchanged(self):
        (self.home / ".claude").mkdir()
        install_manager(self.paths, Journal(self.home / "j.json", "t", "install"))
        f = self.paths.runteam_skill_dir / "SKILL.md"
        self.assertEqual(f.read_text(encoding="utf-8"), RUNTEAM_SKILL)
        self.assertEqual(read_json(self.paths.manager_ledger)["runteam_skill"], sha256_file(f))
        self.assertTrue((self.paths.run_skill_dir / "SKILL.md").is_file())                   # the original /run-team is still there
        self.assertNotEqual(RUNTEAM_SKILL, RUN_SKILL)
        f.write_text(f.read_text(encoding="utf-8") + "\nmine\n", encoding="utf-8")            # the user edited it
        _remove_run_skill(self.paths)
        self.assertTrue(f.is_file())
        self.assertFalse((self.paths.run_skill_dir / "SKILL.md").exists())
        j2 = Journal(self.home / "j2.json", "t2", "install")
        f.write_text(RUNTEAM_SKILL, encoding="utf-8")
        led = read_json(self.paths.manager_ledger)
        self.assertEqual(led["runteam_skill"], read_json(self.paths.manager_ledger)["runteam_skill"])
        _remove_run_skill(self.paths)                                                          # hash differs from the ledger? it was kept above, ledger still has the old hash
        self.assertFalse(f.exists())

    def test_an_existing_user_skill_named_runteam_is_kept(self):
        d = self.paths.runteam_skill_dir
        d.mkdir(parents=True)                                                                  # also creates ~/.claude
        (d / "SKILL.md").write_text("mine", encoding="utf-8")
        r = install_manager(self.paths, Journal(self.home / "j.json", "t", "install"))
        self.assertEqual((d / "SKILL.md").read_text(encoding="utf-8"), "mine")
        self.assertTrue(any("runteam" in c for c in r["conflicts"]))

    def test_skill_text_uses_runteam_not_run_team_and_validates_the_id(self):
        self.assertIn("name: runteam", RUNTEAM_SKILL)
        self.assertIn('agent-team\\" run <id>', RUNTEAM_SKILL)
        self.assertIn("%USERPROFILE%\\.claude\\agent-team\\manager\\bin\\agent-team.cmd", RUNTEAM_SKILL)
        self.assertIn("chữ thường", RUNTEAM_SKILL)
        self.assertIn("disable-model-invocation: true", RUNTEAM_SKILL)


if __name__ == "__main__":
    unittest.main()


class UninstallKeepsTeams(unittest.TestCase):
    """Uses the installer's own fixtures (a real install into a temp home)."""

    def setUp(self):
        from CPP.tests.test_installer import Base as IB
        class T(IB):
            def runTest(self):
                pass
        T.setUpClass()
        self.t = T()
        self.t.setUp()
        self.addCleanup(T.tearDownClass)

    def test_purge_forgets_the_ids_and_the_shared_voice_but_never_a_team_folder(self):
        from CPP.manager.uninstall import uninstall_factory
        t = self.t
        t.install()
        team = make_team(t.home / "Teams" / "dev", "dev")
        with mock.patch("manager.generated.check_install_target", lambda h, e=None: t.paths):
            generated.register(t.home, team)
        (t.paths.models / "voice-vi").mkdir(parents=True)
        (t.paths.models / "voice-vi" / "installed.txt").write_text("ok")
        uninstall_factory(t.home, confirm=lambda p: True, environ={})
        self.assertTrue(generated.registry_file(t.paths).is_file())                           # a plain uninstall keeps both
        self.assertTrue((t.paths.models / "voice-vi" / "installed.txt").is_file())
        t.install()
        uninstall_factory(t.home, purge=True, confirm=lambda p: True, confirm_purge=lambda p: True, environ={})
        self.assertFalse(generated.registry_file(t.paths).exists())
        self.assertFalse(t.paths.models.exists())
        self.assertTrue((team / "run-team.sh").is_file())                                      # the user's generated team is untouched
        self.assertTrue((t.home / ".claude" / "CLAUDE.md").is_file())
