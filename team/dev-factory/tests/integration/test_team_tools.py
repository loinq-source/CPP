"""Tests for validate_team / generate_diagrams / generate_team. Fake fixtures only."""
from __future__ import annotations

import hashlib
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
        f"---\nname: {sid}\ndescription: Skill {sid} for role {role}; use when the sample SaaS service task needs exactly this capability.\n---\n\n# {sid}\n\n{SECTIONS}\n",
        encoding="utf-8")
    t = root / "tests" / "skills" / role / sid
    t.mkdir(parents=True)
    cases = [{"id": f"{sid}-{i}", "kind": k, "input": "x", "expect": "y", "status": "NOT_RUN"}
             for i, k in enumerate(("positive", "negative", "missing-data"))]
    (t / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    (t / "expected-results.md").write_text("# results\n", encoding="utf-8")


def mk_job(base: Path, roles=("backend", "frontend", "qa", "research-agent")) -> Path:   # the dispatcher is adapted by the generator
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
         "domain": "sample SaaS service", "kind": "dev-sample",
         "research_questions": ["Which members does a sample SaaS team need?", "Which files are dangerous in a SaaS repository?",
                                "Which MCP servers fit each member of the sample team?"],
         "guards": {"*": ["**/*.sqlite"], "frontend": ["infra/**"]},
         "roles": [{"id": "backend", "department": "engineering"}, {"id": "frontend", "department": "engineering"},
                   {"id": "qa", "department": "quality"},
                   {"id": "research-agent", "department": "quality"}, {"id": "dispatcher", "department": "quality"}]}


def mk_blueprint(job: Path, ids, kind="dev-sample", extra="") -> dict:
    """The approved blueprint of the sample team (8 sections, role table in section 2) and the brief's pin for it."""
    rows = "\n".join(f"| `{i}` | role | work | no | haiku | Read |" for i in ids)
    secs = "\n".join(f"## {n}. Section {n}\n{('| id | role | job | not | model | tools |' + chr(10) + '|---|---|---|---|---|---|' + chr(10) + rows) if n == 2 else 'text'}\n"
                      for n in range(1, 9))
    rel = f"results/research/team-{kind}/blueprint.md"
    f = job / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# Blueprint\n\n" + secs + extra, encoding="utf-8")
    src = job / "research" / "research-agent"
    src.mkdir(parents=True, exist_ok=True)
    (src / "sources.json").write_text(json.dumps([{"url": "https://code.claude.com/docs/en/sub-agents", "provider": "Anthropic", "accessed": "2026-12-01",
                                                   "claims": ["subagent frontmatter"]}]), encoding="utf-8")
    return {"path": rel, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}


def pin(brief: dict, job: Path) -> dict:
    """The brief with the blueprint of its roles written into the job and pinned."""
    return {**brief, "blueprint": mk_blueprint(job, [r["id"] for r in brief["roles"]])}


class TestFactorySource(unittest.TestCase):
    def test_factory_passes_static_validation(self):
        rep = validate_team.validate(FACTORY)
        self.assertEqual(rep.errors, [], rep.errors)
        self.assertEqual(rep.as_dict()["runtime"], "NOT_RUN")

    def test_lead01_02_structure(self):  # LEAD-01 / LEAD-02 / FAC-01
        self.assertTrue((FACTORY / "CLAUDE.md").is_file())
        self.assertFalse((FACTORY / ".claude" / "agents" / "leader.md").exists())
        m = json.loads((FACTORY / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(m["agents"]), 10)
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
        self.base = {**BRIEF, "blueprint": mk_blueprint(self.job, [r["id"] for r in BRIEF["roles"]])}
        self.brief = self.tmp / "brief.json"
        self.brief.write_text(json.dumps(self.base), encoding="utf-8")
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
        self.assertEqual([a["id"] for a in m["agents"]], ["backend", "frontend", "qa", "research-agent", "dispatcher"])
        self.assertEqual({a["id"]: a["kind"] for a in m["agents"]}["dispatcher"], "dispatcher")
        self.assertEqual({a["id"]: a["kind"] for a in m["agents"]}["research-agent"], "research")
        self.assertEqual(m["kind"], "generated-team")
        self.assertEqual(m["validation"], {"static": "PASSED", "runtime": "NOT_RUN"})
        self.assertFalse((self.out / ".claude" / "agents" / "leader.md").exists())
        self.assertTrue((self.out / "CLAUDE.md").is_file() and (self.out / "run-team.sh").is_file())
        self.assertFalse((self.out / ".claude" / "agents" / "devops.md").exists())
        self.assertEqual(validate_team.validate(self.out).errors, [])
        # independent of the Factory: no reference to the Factory install path or symlinks
        for p in self.out.rglob("*"):
            self.assertFalse(p.is_symlink())

    def test_platform_copied_and_identity_read_at_runtime(self):
        self.gen()
        for rel in (".claude/hooks/usage_watch.py", ".claude/hooks/guard_grants.py", ".claude/hooks/guard_mcp.py", "voice/voice_ja.py",
                    "voice/voice_vi.py", "web/skills_edit.py", "web/updates.py", "scripts/mcp_broker.py", "scripts/staff_profiles.py",
                    "config/defaults.json", "config/mcp-catalog.json", "setup/setup.py", "runtime/requirements.lock",
                    ".claude/agents/dispatcher.md", ".claude/skills/work-dispatch/SKILL.md"):
            self.assertTrue((self.out / rel).is_file(), rel)
        for rel in ("scripts/generate_team.py", "bundle.lock.json", ".claude/skills/team-brief"):
            self.assertFalse((self.out / rel).exists(), rel)
        self.assertTrue(os.access(self.out / "run-team.sh", os.X_OK))
        self.assertIn("DEV Sample", (self.out / "run-team.sh").read_text(encoding="utf-8"))
        self.assertNotIn("@@", (self.out / "run-team.sh").read_text(encoding="utf-8"))
        # 'dev-factory' / 'DEV Factory' only as provenance (manifest.json, CHANGELOG)
        hits = []
        for p in self.out.rglob("*"):
            if p.is_file() and p.suffix not in (".pyc",):
                tx = p.read_text(encoding="utf-8", errors="ignore")
                if "dev-factory" in tx.lower() or "dev factory" in tx.lower():
                    hits.append(p.relative_to(self.out).as_posix())
        self.assertEqual(sorted(hits), ["CHANGELOG.md", "manifest.json"], hits)   # provenance only
        m = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["provenance"]["created_by_team"], "dev-factory")

    def test_mandatory_members_and_size_limit(self):
        for drop in ("dispatcher", "research-agent"):
            b = {**self.base, "roles": [r for r in self.base["roles"] if r["id"] != drop]}
            self.brief.write_text(json.dumps(b), encoding="utf-8")
            with self.assertRaises(generate_team.GenError):
                self.gen()
        b = {**self.base, "roles": self.base["roles"] + [{"id": f"extra-{i}"} for i in range(8)]}
        self.brief.write_text(json.dumps(b), encoding="utf-8")
        with self.assertRaises(generate_team.GenError):
            self.gen()
        self.assertFalse(self.out.exists())

    def test_validator_checks_generated_platform(self):
        self.gen()
        (self.out / "voice" / "voice_ja.py").unlink()
        (self.out / ".claude" / "languages" / "ja.md").unlink()
        os.chmod(self.out / "run-team.sh", 0o644)
        codes = {e["code"] for e in validate_team.validate(self.out).errors}
        self.assertTrue({"GEN_PLATFORM", "GEN_LANGUAGE", "GEN_ENTRY_EXEC"} <= codes, codes)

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
            b = {**self.base, **patch}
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

    # --- Step E: the authoring chain forces domain understanding ---------------------------------------------------------------
    def rewrite(self, **patch):
        self.brief.write_text(json.dumps({**self.base, **patch}), encoding="utf-8")

    def codes(self):
        return {e["code"] for e in validate_team.validate(self.out, FACTORY).errors}

    def test_brief_json_requires_domain_questions_blueprint(self):
        for k in ("domain", "research_questions", "blueprint"):
            self.brief.write_text(json.dumps({x: v for x, v in self.base.items() if x != k}), encoding="utf-8")
            with self.assertRaises(generate_team.GenError, msg=k):
                self.gen()
        for patch in ({"research_questions": ["only one question here"]}, {"domain": "x"}, {"size_limit": 13},
                      {"boss": {"names": {"vi": 'Sếp "x"'}}}, {"guards": {"ghost": ["a/*"]}}, {"guards": {"*": ["../etc/*"]}},
                      {"kind": "Bad Kind"}, {"blueprint": {"path": "/etc/passwd", "sha256": "0" * 64}}):
            self.rewrite(**patch)
            with self.assertRaises(generate_team.GenError, msg=str(patch)):
                self.gen()
        self.assertFalse(self.out.exists())

    def test_blueprint_gate(self):
        bp = self.job / self.base["blueprint"]["path"]
        good = bp.read_text(encoding="utf-8")
        bp.write_text(good + "\nedited after approval\n", encoding="utf-8")                    # sha256 pin broken
        with self.assertRaises(generate_team.GenError) as c:
            self.gen()
        self.assertIn("sha256", str(c.exception))
        for bad in (good.replace("## 5. Section 5", "## 5b Section"),                            # a missing section
                    good.replace("| `qa` |", "| `qa-other` |")):                                 # role table differs from brief.roles
            bp.write_text(bad, encoding="utf-8")
            self.rewrite(blueprint={**self.base["blueprint"], "sha256": hashlib.sha256(bad.encode()).hexdigest()})
            with self.assertRaises(generate_team.GenError):
                self.gen()
        self.assertFalse(self.out.exists())
        self.rewrite(blueprint={"path": "results/research/team-none/blueprint.md", "sha256": "0" * 64})
        with self.assertRaises(generate_team.GenError):
            self.gen()

    def test_research_member_authored_from_the_brief(self):
        (self.job / ".claude" / "agents" / "research-agent.md").unlink()
        shutil.rmtree(self.job / ".claude" / "skills" / "research-agent-core")
        shutil.rmtree(self.job / "tests" / "skills" / "research-agent")
        self.gen()
        a = (self.out / ".claude" / "agents" / "research-agent.md").read_text(encoding="utf-8")
        k = (self.out / ".claude" / "skills" / "role-research" / "SKILL.md").read_text(encoding="utf-8")
        for t in (a, k):
            self.assertIn("sample SaaS service", t)
            self.assertIn("Which files are dangerous in a SaaS repository?", t)
        self.assertNotIn("team-brief", a + k)
        self.assertEqual(validate_team.validate(self.out, FACTORY).errors, [])
        self.assertLess(validate_team.similarity(k, (FACTORY / ".claude/skills/role-research/SKILL.md").read_text(encoding="utf-8")), 0.3)
        self.assertEqual(json.loads((self.out / "docs" / "brief.json").read_text(encoding="utf-8"))["domain"], "sample SaaS service")
        self.assertTrue((self.out / "docs" / "blueprint.md").is_file())

    def test_guards_rendered_and_enforced_per_role(self):
        import importlib.util
        self.gen()
        g = json.loads((self.out / "config" / "guards.json").read_text(encoding="utf-8"))
        self.assertEqual(g["roles"], {"*": ["**/*.sqlite"], "frontend": ["infra/**"]})
        spec = importlib.util.spec_from_file_location("gen_common", self.out / ".claude" / "hooks" / "_common.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        ws = Path(os.path.realpath(self.ws))
        self.assertIsNotNone(mod.guard_problem("data/app.sqlite", ws, "backend"))      # every role
        self.assertIsNotNone(mod.guard_problem("data/app.sqlite", ws, ""))             # the Lead too
        self.assertIsNotNone(mod.guard_problem("infra/main.tf", ws, "frontend"))       # only the frontend
        self.assertIsNone(mod.guard_problem("infra/main.tf", ws, "backend"))
        self.assertIsNone(mod.guard_problem("src/app.py", ws, "frontend"))
        self.assertIsNotNone(mod.path_problem(".env", ws))                             # the floor stays

    def test_validator_domain_clone_leak_sources_guards(self):
        self.gen()
        skill = self.out / ".claude" / "skills" / "backend-core" / "SKILL.md"
        good = skill.read_text(encoding="utf-8")
        self.assertEqual(self.codes(), set())
        skill.write_text(good.replace("sample", "other").replace("SaaS", "x"), encoding="utf-8")
        self.assertIn("GEN_DOMAIN", self.codes())
        skill.write_text(good + "\nAsk the skill-engineer and use team-brief.\n", encoding="utf-8")
        self.assertIn("GEN_LEAK", self.codes())
        fx = (FACTORY / ".claude" / "skills" / "team-architecture" / "SKILL.md").read_text(encoding="utf-8")
        skill.write_text(fx.replace("name: team-architecture", "name: backend-core") + "\nsample SaaS\n", encoding="utf-8")
        self.assertIn("GEN_CLONE", self.codes())
        skill.write_text(good, encoding="utf-8")
        src = self.out / "research" / "research-agent" / "sources.json"
        for bad in ([{"url": "ftp://x", "provider": "A", "accessed": "2026-12-01", "claims": ["c"]}],
                    [{"url": "https://a.dev/x", "provider": "A", "accessed": "yesterday", "claims": ["c"]}],
                    [{"url": "https://a.dev/x", "provider": "A", "accessed": "2999-01-01", "claims": ["c"]}],
                    [{"url": "https://a.dev/x", "provider": "A", "accessed": "2026-12-01"}], []):
            src.write_text(json.dumps(bad), encoding="utf-8")
            self.assertIn("GEN_SOURCES", self.codes(), bad)
        src.unlink()
        self.assertIn("GEN_SOURCES", self.codes())
        gj = self.out / "config" / "guards.json"
        gj.write_text(json.dumps({"roles": {"ghost": ["/abs/*"]}}), encoding="utf-8")
        self.assertIn("GEN_GUARDS", self.codes())
        (self.out / "docs" / "blueprint.md").unlink()
        self.assertIn("GEN_BLUEPRINT", self.codes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
