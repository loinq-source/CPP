"""Tests for validate_team / generate_diagrams / generate_team. Fake fixtures only."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FACTORY / "scripts"))

import generate_diagrams  # noqa: E402
import generate_team  # noqa: E402
import validate_team  # noqa: E402

SECTIONS = "\n\n".join(f"{s}\ntext" for s in validate_team.REQUIRED_SKILL_SECTIONS)


def mk_skill(root: Path, role: str, sid: str, owner_dir: str | None = None):
    sd = root / ".claude" / "skills" / sid
    sd.mkdir(parents=True)
    (sd / "SKILL.md").write_text(
        f"---\nname: {sid}\ndescription: Skill {sid} for role {role}; use when the task needs exactly this capability.\n---\n\n# {sid}\n\n{SECTIONS}\n",
        encoding="utf-8")
    t = root / "tests" / "skills" / role / sid
    t.mkdir(parents=True)
    cases = [{"id": f"{sid}-{i}", "kind": k, "input": "x", "expect": "y", "status": "NOT_RUN"}
             for i, k in enumerate(("positive", "negative", "missing-data"))]
    (t / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    (t / "expected-results.md").write_text("# results\n", encoding="utf-8")


def mk_job(base: Path, roles=("backend", "frontend", "qa")) -> Path:
    job = base / "job"
    for r in roles:
        d = job / ".claude" / "agents"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{r}.md").write_text(
            f"---\nname: {r}\ndescription: Agent {r} of the sample team; use it only for {r} work in this team.\n"
            f"tools: Read, Grep, Glob, Write, Skill\nskills: {r}-core\nmodel: inherit\ncolor: blue\n---\n\n# {r}\n",
            encoding="utf-8")
        mk_skill(job, r, f"{r}-core")
    return job


BRIEF = {"id": "dev-sample", "name": "DEV Sample", "goal": "Build and test a sample SaaS service.",
         "job_id": "job-001", "departments": ["engineering", "quality"], "factory_version": "1.0.0",
         "roles": [{"id": "backend", "department": "engineering"}, {"id": "frontend", "department": "engineering"},
                   {"id": "qa", "department": "quality"}]}


class TestFactorySource(unittest.TestCase):
    def test_factory_passes_static_validation(self):
        rep = validate_team.validate(FACTORY)
        self.assertEqual(rep.errors, [], rep.errors)
        self.assertEqual(rep.as_dict()["runtime"], "NOT_RUN")

    def test_lead01_02_structure(self):  # LEAD-01 / LEAD-02 / FAC-01
        self.assertTrue((FACTORY / "CLAUDE.md").is_file())
        self.assertFalse((FACTORY / ".claude" / "agents" / "leader.md").exists())
        m = json.loads((FACTORY / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(m["agents"]), 9)
        self.assertEqual(m["team_lead"]["kind"], "main-session")

    def test_factory_diagrams_up_to_date(self):  # GIT-01 (run generate_diagrams.py to refresh)
        stale = [n for n, t in generate_diagrams.render(FACTORY).items()
                 if not (FACTORY / "docs" / "diagrams" / n).is_file()
                 or (FACTORY / "docs" / "diagrams" / n).read_bytes() != t.encode("utf-8")]
        self.assertEqual(stale, [])


class TestValidator(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt-"))
        self.src = self.tmp / "team"
        shutil.copytree(FACTORY, self.src, ignore=shutil.ignore_patterns("__pycache__"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def codes(self):
        return {e["code"] for e in validate_team.validate(self.src).errors}

    def test_leader_dir_detected(self):
        (self.src / ".claude" / "agents" / "leader.md").write_text("---\nname: leader\ndescription: x\n---\n", encoding="utf-8")
        self.assertIn("LEADER_FORBIDDEN", self.codes())

    def test_secret_file_detected_without_reading(self):  # SEC-02 (name-level only)
        (self.src / ".env.test").write_text("FAKE=1", encoding="utf-8")
        self.assertIn("SECRET_FILE", self.codes())

    def test_skill_missing_section_and_tests(self):  # FAC-06
        p = self.src / ".claude" / "skills" / "agent-skill-validation" / "SKILL.md"
        p.write_text(p.read_text(encoding="utf-8").replace("## Xử lý lỗi", "## Other"), encoding="utf-8")
        shutil.rmtree(self.src / "tests" / "skills" / "release-engineer")
        c = self.codes()
        self.assertIn("SKILL_SECTION", c)
        self.assertIn("SKILL_TESTS", c)

    def test_manifest_dir_mismatch_and_dup_skill(self):
        p = self.src / ".claude" / "agents" / "research-agent.md"
        p.write_text(p.read_text(encoding="utf-8").replace("skills: ", "skills: agent-skill-validation, ", 1), encoding="utf-8")
        c = self.codes()
        self.assertIn("SKILL_SHARED", c)
        m = json.loads((self.src / "manifest.json").read_text(encoding="utf-8"))
        m["agents"].append({"id": "extra", "role": "teammate", "path": ".claude/agents/extra.md"})
        (self.src / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
        c = self.codes()
        self.assertIn("MANIFEST_DIRS", c)
        self.assertIn("FACTORY_ROLES", c)

    def test_placeholder_text_blocks(self):
        p = self.src / ".claude" / "skills" / "agent-skill-validation" / "SKILL.md"
        p.write_text(p.read_text(encoding="utf-8") + "\nCall https://example.com/api\n", encoding="utf-8")
        self.assertIn("PLACEHOLDER", self.codes())

    def test_symlink_detected(self):
        try:
            os.symlink(self.src / "README.md", self.src / "link.md")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertIn("SYMLINK", self.codes())


class TestGenerator(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gt-"))
        self.ws = self.tmp / "ws"
        self.ws.mkdir()
        self.job = mk_job(self.ws)
        self.brief = self.tmp / "brief.json"
        self.brief.write_text(json.dumps(BRIEF), encoding="utf-8")
        self.out = self.ws / "dev-sample"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def gen(self, **kw):
        return generate_team.generate(kw.get("brief", self.brief), kw.get("job", self.job),
                                      kw.get("ws", self.ws), kw.get("out", self.out))

    def test_fac02_generates_exactly_requested_roles(self):  # FAC-02 / LEAD-04 / FAC-09
        r = self.gen()
        self.assertEqual(r["status"], "SOURCE_READY")
        self.assertEqual(r["runtime"], "NOT_RUN")
        m = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([a["id"] for a in m["agents"]], ["backend", "frontend", "qa"])
        self.assertEqual(m["kind"], "generated-team")
        self.assertEqual(m["validation"], {"static": "PASSED", "runtime": "NOT_RUN"})
        self.assertFalse((self.out / ".claude" / "agents" / "leader.md").exists())
        self.assertTrue((self.out / "CLAUDE.md").is_file() and (self.out / "run-team.sh").is_file())
        self.assertFalse((self.out / ".claude" / "agents" / "devops.md").exists())
        self.assertEqual(validate_team.validate(self.out).errors, [])
        # independent of the Factory: no reference to the Factory install path or symlinks
        for p in self.out.rglob("*"):
            self.assertFalse(p.is_symlink())

    def test_diagrams_deterministic_and_stale_detected(self):  # GIT-01
        self.gen()
        a = {n: (self.out / "docs/diagrams" / n).read_bytes() for n in ("organization.mmd", "permissions.mmd")}
        b = {n: t.encode("utf-8") for n, t in generate_diagrams.render(self.out).items()}
        self.assertEqual(a, b)
        run = lambda *x: subprocess.run([sys.executable, str(self.out / "scripts" / "generate_diagrams.py"), str(self.out), *x],
                                        capture_output=True, text=True)
        self.assertEqual(run("--check").returncode, 0)
        m = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        m["agents"][0]["department"] = "quality"
        (self.out / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
        self.assertEqual(run("--check").returncode, 1)

    def test_refuses_missing_agent_not_fabricated(self):  # FAC-04
        (self.job / ".claude" / "agents" / "qa.md").unlink()
        with self.assertRaises(generate_team.GenError):
            self.gen()
        self.assertFalse(self.out.exists())

    def test_refuses_output_outside_workspace(self):  # SEC-06
        with self.assertRaises(generate_team.GenError):
            self.gen(out=self.tmp / "elsewhere")

    def test_refuses_overwrite_nonempty(self):
        self.out.mkdir()
        (self.out / "keep.txt").write_text("mine", encoding="utf-8")
        with self.assertRaises(generate_team.GenError):
            self.gen()
        self.assertEqual((self.out / "keep.txt").read_text(encoding="utf-8"), "mine")

    def test_rejects_leader_role_and_reserved_id(self):
        for patch in ({"roles": [{"id": "leader"}]}, {"id": "dev-factory"}):
            b = {**BRIEF, **patch}
            self.brief.write_text(json.dumps(b), encoding="utf-8")
            with self.assertRaises(generate_team.GenError):
                self.gen()

    def test_secret_in_job_blocks_and_cleans_up(self):  # SEC-03
        (self.job / ".claude" / "agents" / ".env").write_text("FAKE=1", encoding="utf-8")
        with self.assertRaises(generate_team.GenError):
            self.gen()
        self.assertFalse(self.out.exists())
        self.assertEqual([p.name for p in self.ws.iterdir() if "building" in p.name], [])

    def test_invalid_authored_skill_blocks_publish(self):  # FAC-06
        p = self.job / ".claude" / "skills" / "qa-core" / "SKILL.md"
        p.write_text(p.read_text(encoding="utf-8").replace("## Hỏi / xin phép", "## x"), encoding="utf-8")
        with self.assertRaises(generate_team.GenError):
            self.gen()
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
