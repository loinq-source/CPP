"""team_id.py: slugify, validate, taken ids, suggest, CLI. Uses a temp HOME; never touches the real one."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import team_id as ti  # noqa: E402

SCRIPT = ROOT / "scripts" / "team_id.py"


def make_team(folder: Path, tid):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps({"id": tid}), encoding="utf-8")
    (folder / "run-team.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    return folder


class TestSlugValidate(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(ti.slugify("Đội Phát Triển Phần Mềm"), "doi-phat-trien-phan-mem"[:24].strip("-"))
        self.assertEqual(ti.slugify("Dev Inter!!"), "dev-inter")
        self.assertEqual(ti.slugify("開発チーム"), "team")
        self.assertEqual(ti.slugify("web開発 2"), "web-2")
        self.assertEqual(ti.slugify(""), "team")
        self.assertEqual(ti.slugify(None), "team")
        self.assertEqual(ti.slugify("---"), "team")
        long = ti.slugify("a" * 100)
        self.assertEqual(len(long), 24)
        s = ti.slugify("abcdefghijklmnopqrstuvw-xyz")
        self.assertLessEqual(len(s), 24)
        self.assertFalse(s.endswith("-"))

    def test_validate(self):
        for good in ("dev", "dev2", "devinter", "a", "web-shop", "x1"):
            self.assertTrue(ti.validate(good)[0], good)
        for bad in ("dev-factory", "run-team", "runteam", "agent-team", "-dev", "dev-", "Dev", "a b", "x;rm", "../x", "dév", "", None, "a" * 41):
            self.assertFalse(ti.validate(bad)[0], str(bad))
        self.assertTrue(ti.validate("a" * 40)[0])

    def test_rules_match_the_manager_when_it_is_next_door(self):
        mgr = ROOT.parent.parent / "manager" / "generated.py"
        if not mgr.is_file():
            self.skipTest("standalone team: the Manager is not here")
        text = mgr.read_text(encoding="utf-8")
        self.assertIn(ti.ID_RE.pattern, text)
        for r in ti.RESERVED:
            self.assertIn(f'"{r}"', text)


class TestTaken(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def write_registry(self, teams):
        f = self.home / ".claude" / "agent-team" / "registry" / "generated-teams.json"
        f.parent.mkdir(parents=True)
        f.write_text(json.dumps({"teams": teams}), encoding="utf-8")

    def test_registry_and_scan(self):
        a = make_team(self.home / "Teams" / "a", "dev")
        self.write_registry({"dev": {"path": str(a)}})
        make_team(self.home / "DevFactory" / "proj" / "t", "devinter")
        make_team(self.home / "DevFactory" / "direct", "dev3")
        make_team(self.home / "DevFactory" / "a" / "b" / "too-deep", "deep")                  # three levels: not scanned
        self.assertEqual(ti.taken_ids(self.home), {"dev", "devinter", "dev3"})

    def test_broken_entries_are_skipped(self):
        gone = self.home / "gone"
        self.write_registry({"Bad Id": {"path": "/x"}, "ghost": {"path": str(gone)}, "dev-factory": {"path": "/y"}, "list": ["x"]})
        (self.home / "DevFactory" / "x").mkdir(parents=True)
        (self.home / "DevFactory" / "x" / "manifest.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(ti.taken_ids(self.home), set())
        (self.home / ".claude" / "agent-team" / "registry" / "generated-teams.json").write_text("garbage", encoding="utf-8")
        self.assertEqual(ti.taken_ids(self.home), set())

    def test_nothing_exists(self):
        self.assertEqual(ti.taken_ids(self.home), set())


class TestSuggest(unittest.TestCase):
    def test_numbering(self):
        self.assertEqual(ti.suggest("dev", set()), "dev")
        self.assertEqual(ti.suggest("dev", {"dev"}), "dev2")
        self.assertEqual(ti.suggest("dev", {"dev", "dev2"}), "dev3")
        self.assertEqual(ti.suggest("devinter", {"devinter"}), "devinter2")
        self.assertEqual(ti.suggest("devinter2", {"devinter", "devinter2"}), "devinter3")
        self.assertEqual(ti.suggest("dev2", {"dev", "dev2"}), "dev3")
        self.assertEqual(ti.suggest("dev2", {"dev"}), "dev2")

    def test_reserved_and_invalid_bases_never_come_back(self):
        self.assertEqual(ti.suggest("dev-factory", set()), "dev-factory2")
        self.assertEqual(ti.suggest("run team", set()), "run-team2")
        self.assertEqual(ti.suggest("開発", set()), "team")
        self.assertEqual(ti.suggest("team", {"team"}), "team2")

    def test_long_ids_keep_the_number_within_24(self):
        base = "a" * 24
        out = ti.suggest(base, {base})
        self.assertLessEqual(len(out), 24)
        self.assertTrue(out.endswith("2"))
        self.assertTrue(ti.validate(out)[0])

    def test_decide_with_a_wanted_id(self):
        d = ti.decide("anything", want="devinter", home=tempfile.gettempdir() + "/nonexistent-home-x")
        self.assertEqual(d["id"], "devinter")
        d = ti.decide("", want="Bad Id!", home=tempfile.gettempdir() + "/nonexistent-home-x")
        self.assertEqual(d["id"], "bad-id")
        self.assertIn("not valid", d["reason"])


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        make_team(self.home / "DevFactory" / "p" / "dev", "dev")

    def run_cli(self, *a):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *a], capture_output=True, text=True, timeout=30)

    def test_suggest_json(self):
        r = self.run_cli("suggest", "--domain", "Dev", "--home", str(self.home))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertEqual(d["id"], "dev2")
        self.assertEqual(d["taken"], ["dev"])
        self.assertTrue(d["reason"])

    def test_want_and_check(self):
        d = json.loads(self.run_cli("suggest", "--domain", "x", "--want", "devinter", "--home", str(self.home)).stdout)
        self.assertEqual(d["id"], "devinter")
        d = json.loads(self.run_cli("suggest", "--domain", "x", "--want", "dev", "--home", str(self.home)).stdout)
        self.assertEqual(d["id"], "dev2")
        r = self.run_cli("check", "dev", "--home", str(self.home))
        self.assertEqual((r.returncode, json.loads(r.stdout)["ok"]), (1, False))
        r = self.run_cli("check", "dev9", "--home", str(self.home))
        self.assertEqual((r.returncode, json.loads(r.stdout)["ok"]), (0, True))
        r = self.run_cli("check", "run-team", "--home", str(self.home))
        self.assertEqual(r.returncode, 1)
        self.assertIn("reserved", json.loads(r.stdout)["reason"])


if __name__ == "__main__":
    unittest.main()
