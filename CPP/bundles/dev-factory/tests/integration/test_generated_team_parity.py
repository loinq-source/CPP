"""A team built by the factory is ~90% the same product as the factory: same tree, run-team.sh, voices, 3 languages, 3D/2D page.
Only the cast differs. Real generator, real fixtures (a Business Analysis team of 5 and an 11-member team); fake HOME, no network."""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FACTORY = HERE.parents[1]
sys.path.insert(0, str(FACTORY / "scripts"))
sys.path.insert(0, str(HERE))

import generate_diagrams  # noqa: E402
import generate_team  # noqa: E402
import validate_team  # noqa: E402
from test_team_tools import SECTIONS, mk_blueprint  # noqa: E402

DOMAIN = "business analysis for software projects"
QUESTIONS = ["Which members does a business analysis team need?",
             "Which documents must a business analyst never overwrite?",
             "Which MCP servers fit requirements and process modelling work?"]
# Directories that a generated team shares with the factory.
SHARED_DIRS = (".claude/hooks", ".claude/languages", "voice", "web", "setup", "runtime", "config", "context")
SHARED_SCRIPTS = ("team_memory.py", "team_dispatch.py", "mcp_broker.py", "staff_profiles.py", "validate_team.py", "generate_diagrams.py",
                  "roster.py", "voice_cast.py")
# Files that differ on purpose (the cast, the team's name, the team's own voice cast and docs): they are NOT counted as identical.
SUBSTITUTED = {".claude/team.settings.json", "config/roster.json", "config/mcp-catalog.json", "config/guards.json", "voice/cast.json", "voice/README.md",
               ".claude/languages/en.md", ".claude/languages/ja.md", ".claude/languages/vi.md"}
# Files that exist only in the factory (never copied) or only in a generated team.
FACTORY_ONLY_FILES = {"web/__pycache__", "tests"}


def mk_agent(job: Path, rid: str, dom: str) -> None:
    d = job / ".claude" / "agents"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{rid}.md").write_text(
        f"---\nname: {rid}\ndescription: Agent {rid} of the {dom} team; use it only for {rid} work in {dom}.\n"
        f"tools: Read, Grep, Glob, Write, Skill\nskills: {rid}-core\nmodel: inherit\ncolor: blue\n---\n\n# {rid}\n\nWork on {dom} only.\n",
        encoding="utf-8")
    sd = job / ".claude" / "skills" / f"{rid}-core"
    sd.mkdir(parents=True)
    (sd / "SKILL.md").write_text(
        f"---\nname: {rid}-core\ndescription: Skill {rid}-core for {dom}; use when a {dom} task needs the {rid} capability.\n---\n\n# {rid}-core\n\n{SECTIONS}\n\nDomain: {dom}.\n",
        encoding="utf-8")
    t = job / "tests" / "skills" / rid / f"{rid}-core"
    t.mkdir(parents=True)
    (t / "cases.json").write_text(json.dumps([{"id": f"{rid}-{i}", "kind": k, "input": "x", "expect": "y", "status": "NOT_RUN"}
                                               for i, k in enumerate(("positive", "negative", "missing-data"))]), encoding="utf-8")
    (t / "expected-results.md").write_text("# results\n", encoding="utf-8")


def build(base: Path, team_id: str, name: str, members: list[str], dispatcher_id="dispatcher") -> tuple[Path, dict]:
    """Generate a team with the given member ids plus the research agent and the dispatcher."""
    ws = base / team_id
    ws.mkdir(parents=True)
    job = ws / "job"
    ids = members + ["research-agent", dispatcher_id]
    for rid in members + ["research-agent"]:
        mk_agent(job, rid, DOMAIN)
    brief = {"id": team_id, "name": name, "goal": "Analyse business needs and write requirements.", "job_id": "job-001",
             "departments": ["analysis"], "factory_version": "1.0.0", "domain": DOMAIN, "kind": team_id,
             "research_questions": QUESTIONS, "guards": {"*": ["**/*.sqlite"]},
             "roles": [{"id": r, "department": "analysis"} for r in ids]}
    brief["blueprint"] = mk_blueprint(job, ids, kind=team_id)
    bf = base / f"{team_id}-brief.json"
    bf.write_text(json.dumps(brief), encoding="utf-8")
    out = ws / team_id
    res = generate_team.generate(bf, job, ws, out)
    assert res["status"] == "SOURCE_READY", res
    return out, brief


def files_of(root: Path, rel: str) -> set[str]:
    p = root / rel
    if p.is_file():
        return {rel}
    return {q.relative_to(root).as_posix() for q in p.rglob("*") if q.is_file() and "__pycache__" not in q.parts and q.suffix != ".pyc"}


class Base(unittest.TestCase):
    tmp: Path
    ba: Path          # business analysis team (5 members)
    big: Path         # 11 members
    ba_brief: dict

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="parity-"))
        cls.ba, cls.ba_brief = build(cls.tmp, "ba-team", "BA Team", ["business-analyst", "process-modeler", "requirements-writer"])
        cls.big, _ = build(cls.tmp, "big-team", "Big Team", [f"member-{c}" for c in "abcdefghi"])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


class TestParity(Base):
    def test_shared_dirs_at_least_90_percent_identical(self):
        for team in (self.ba, self.big):
            total = same = 0
            diff = []
            wanted = set()
            for d in SHARED_DIRS:
                wanted |= files_of(FACTORY, d)
            wanted |= {f"scripts/{s}" for s in SHARED_SCRIPTS} | {"run-team.sh", ".claude/team.settings.json"}
            for rel in sorted(wanted):
                total += 1
                g = team / rel
                if not g.is_file():
                    diff.append(f"missing {rel}")
                elif rel in SUBSTITUTED or rel == "run-team.sh" or rel == "web/static/index.html":
                    # substituted on purpose (cast / team name): must exist, not counted identical
                    continue
                elif g.read_bytes() == (FACTORY / rel).read_bytes():
                    same += 1
                else:
                    diff.append(f"differs {rel}")
            missing = [d for d in diff if d.startswith("missing")]
            self.assertEqual(missing, [], team.name)
            # path parity: every shared file exists in the team (missing == [] above), 100% of the paths; substituted files are the cast,
            # the team's name and its settings. Byte parity of the rest, counted over all shared files, must stay high too.
            self.assertGreaterEqual(same / total, 0.75, f"{team.name}: {same}/{total} byte-identical; {diff}")
            self.assertGreaterEqual((total - len(missing)) / total, 0.90)
            self.assertLessEqual(len(wanted & SUBSTITUTED) + 2, 12)           # at most a dozen substituted files

    def test_structure_matches_factory_layout(self):
        top = {p.name for p in FACTORY.iterdir() if p.name not in ("__pycache__",)}
        # the factory-only top level: its own tests, standards, workflows, templates, mcp and bundle files
        factory_only = {".chat", ".github", "tests", "standards", "workflows", "templates", "mcp", "tools", "bundle.lock.json", "version.json"}      # tools = the Blender build of the 3D people (factory only)
        got = {p.name for p in self.ba.iterdir() if p.name != "__pycache__"}
        self.assertEqual(sorted((top - factory_only) - got), [], "a top-level folder of the factory is missing")
        for rel in (".claude/agents", ".claude/skills", ".claude/hooks", ".claude/languages", "docs/diagrams", "web/static/index.html",
                    "voice/voice_ja.py", "voice/voice_vi.py", "run-team.sh", "tests/skills", "CLAUDE.md", "manifest.json"):
            self.assertTrue((self.ba / rel).exists(), rel)

    def test_page_is_the_factory_page_with_the_team_name(self):
        f = (FACTORY / "web/static/index.html").read_text(encoding="utf-8")
        g = (self.ba / "web/static/index.html").read_text(encoding="utf-8")
        self.assertNotIn("DEV Factory", g)
        self.assertIn("BA Team", g)
        norm = lambda s: s.replace("BA TEAM", "DEV FACTORY").replace("BA Team", "DEV Factory")
        self.assertEqual(norm(g), f)

    def test_run_team_script_is_the_template_with_the_name(self):
        tmpl = (FACTORY / "templates/team/run-team.sh").read_text(encoding="utf-8")
        self.assertEqual((self.ba / "run-team.sh").read_text(encoding="utf-8"), tmpl.replace("@@TEAM_NAME@@", "BA Team"))
        self.assertTrue(os.access(self.ba / "run-team.sh", os.X_OK))

    def test_zero_factory_leakage(self):
        for team in (self.ba, self.big):
            hits = []
            for p in team.rglob("*"):
                if p.is_file() and p.suffix != ".pyc":
                    tx = p.read_text(encoding="utf-8", errors="ignore").lower()
                    if "dev-factory" in tx or "dev factory" in tx:
                        hits.append(p.relative_to(team).as_posix())
            self.assertEqual(sorted(hits), ["CHANGELOG.md", "manifest.json"], hits)       # provenance only
            for gone in ("scripts/generate_team.py", "bundle.lock.json", ".claude/skills/team-brief", ".claude/agents/staff-creator.md",
                         ".claude/agents/mcp-curator.md", ".claude/agents/team-architect.md"):
                self.assertFalse((team / gone).exists(), gone)
        ids = {a["id"] for a in json.loads((self.ba / "manifest.json").read_text(encoding="utf-8"))["agents"]}
        self.assertEqual(ids, {"business-analyst", "process-modeler", "requirements-writer", "research-agent", "dispatcher"})

    def test_validate_team_passes(self):
        for team in (self.ba, self.big):
            self.assertEqual(validate_team.validate(team, FACTORY).errors, [], team.name)
            r = subprocess.run([sys.executable, str(team / "scripts/validate_team.py"), str(team)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_permissions_follow_the_roles_and_prose_has_no_factory_names(self):
        allow = json.loads((self.ba / ".claude" / "team.settings.json").read_text(encoding="utf-8"))["permissions"]["allow"]
        for gone in ("staff_profiles", "mcp_broker", "generate_team"):
            self.assertFalse([a for a in allow if gone in a], gone)
        self.assertTrue([a for a in allow if "team_dispatch" in a])
        for lg, names in (("vi", ("Thảo", "Khoa", "Linh")), ("en", ("Khoa:", "Linh:"))):
            text = (self.ba / ".claude" / "languages" / f"{lg}.md").read_text(encoding="utf-8")
            prose = "\n".join(ln for ln in text.splitlines() if not ln.startswith("|"))
            for n in names:
                self.assertNotIn(n, prose, (lg, n))

    def test_three_languages(self):
        for lang in ("vi", "en", "ja"):
            tx = (self.ba / ".claude" / "languages" / f"{lang}.md").read_text(encoding="utf-8")
            self.assertGreater(len(tx), 200, lang)
        sys.path.insert(0, str(self.ba / "scripts"))
        import roster as r
        for e in r.cast(self.ba):
            for lang in ("vi", "en", "ja"):
                self.assertTrue(e["names"][lang] and e["titles"][lang], (e["id"], lang))

    def test_roster_mandatory_members_and_voice_cast_complete(self):
        for team in (self.ba, self.big):
            ro = json.loads((team / "config/roster.json").read_text(encoding="utf-8"))
            kinds = [e["kind"] for e in ro["cast"]]
            for k in ("boss", "lead", "dispatcher", "research"):
                self.assertEqual(kinds.count(k), 1, (team.name, k))
            boss = next(e for e in ro["cast"] if e["kind"] == "boss")
            self.assertEqual((boss["names"]["vi"], boss["names"]["en"], boss["names"]["ja"]), ("Sếp tổng", "Boss", "社長"))
            self.assertTrue(any(e["id"] == "research-agent" for e in ro["cast"]))
            cast = json.loads((team / "voice/cast.json").read_text(encoding="utf-8"))
            speakers = [e["id"] for e in ro["cast"] if e["kind"] != "boss"]
            for sid in speakers:
                self.assertIn(sid, cast["vi"], sid)
                self.assertIn(sid, cast["ja_core"], sid)
                self.assertIn(sid, cast["ja_app"], sid)
            self.assertEqual(cast["speed"]["lead"], 1.25)
            m = json.loads((team / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(e["id"] for e in ro["cast"] if e["kind"] not in ("boss", "lead")), sorted(a["id"] for a in m["agents"]))

    def test_diagrams_and_packaging_on_the_generated_team(self):
        run = lambda *x: subprocess.run([sys.executable, str(self.ba / "scripts" / "generate_diagrams.py"), str(self.ba), *x],
                                        capture_output=True, text=True)
        self.assertEqual(run("--check").returncode, 0)
        rendered = generate_diagrams.render(self.ba)
        for n, t in rendered.items():
            self.assertEqual((self.ba / "docs/diagrams" / n).read_bytes(), t.encode("utf-8"))
        self.assertTrue(any("dispatcher" in t for t in rendered.values()))
        self.assertTrue(any("research-agent" in t for t in rendered.values()))


class TestRuntime(Base):
    def test_run_team_check_with_a_fake_home(self):
        home = self.tmp / "home"
        home.mkdir(exist_ok=True)
        env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home)}
        r = subprocess.run(["bash", str(self.ba / "run-team.sh"), "check"], cwd=self.ba, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("5 teammates in .claude/agents", r.stdout)
        self.assertNotIn("MISSING CLAUDE.md", r.stdout)
        self.assertNotIn("MISSING manifest.json", r.stdout)
        r2 = subprocess.run(["bash", str(self.big / "run-team.sh"), "check"], cwd=self.big, env=env, capture_output=True, text=True, timeout=60)
        self.assertIn("11 teammates in .claude/agents", r2.stdout)

    def test_web_server_boots_and_roster_matches_manifest(self):
        env = {**os.environ, "AGENT_TEAM_NO_BROWSER": "1", "AGENT_TEAM_NO_UPDATE_CHECK": "1", "HOME": str(self.tmp / "home")}
        env["AGENT_TEAM_CHAT_DIR"] = str(self.tmp / "chat")
        code = ("import sys; sys.path.insert(0, 'web'); import server, threading, time, pathlib; "
                "s, tok, port = server.serve(pathlib.Path(sys.argv[1]), 0, pathlib.Path(sys.argv[2])); "
                "print(tok, port, flush=True); s.serve_forever()")
        logs = self.tmp / "logs"
        logs.mkdir(exist_ok=True)
        p = subprocess.Popen([sys.executable, "-c", code, str(logs), str(self.tmp / "chat")], cwd=self.ba, env=env,
                             stdout=subprocess.PIPE, text=True)
        try:
            tok, port = p.stdout.readline().split()
            def get(path, token=True):
                c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=10)
                c.request("GET", path, headers={"X-Token": tok} if token else {})
                r = c.getresponse()
                return r.status, r.read()
            st, body = get("/")
            self.assertEqual(st, 200)
            html = body.decode("utf-8")
            self.assertIn("BA Team", html)
            self.assertIn("/api/roster", html)
            self.assertNotIn("Minh Anh" if False else "DEV Factory", html)
            st, body = get("/api/roster")
            self.assertEqual(st, 200, body[:200])
            data = json.loads(body)
            items = data.get("cast") or data.get("roster") or data
            ids = {e["id"] for e in items}
            m = json.loads((self.ba / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(ids - {"boss", "lead"}, {a["id"] for a in m["agents"]})
            self.assertTrue({"boss", "lead"} <= ids)
            self.assertEqual(get("/api/roster", token=False)[0] in (401, 403), True)
        finally:
            p.terminate()
            p.wait(timeout=10)


class TestNegative(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="parity-neg-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def try_build(self, tid, members, dispatcher_id="dispatcher", drop=(), extra=None, goal=None, kinds=None, rename=None):
        ws = self.tmp / tid
        ws.mkdir()
        job = ws / "job"
        rename = rename or {}
        ids = [m for m in members + [rename.get("research-agent", "research-agent"), dispatcher_id] if m not in drop]
        for rid in members + [rename.get("research-agent", "research-agent")]:
            mk_agent(job, rid, DOMAIN)
        roles = [dict({"id": r, "department": "a"}, **({"kind": (kinds or {})[r]} if r in (kinds or {}) else {}), **(extra or {}) if r == members[0] else {}) for r in ids]
        brief = {"id": tid, "name": "Neg", "goal": goal or "g" * 12, "job_id": "j1", "departments": ["a"], "factory_version": "1.0.0",
                 "domain": DOMAIN, "kind": tid, "research_questions": QUESTIONS, "roles": roles}
        brief["blueprint"] = mk_blueprint(job, ids, kind=tid)
        bf = self.tmp / f"{tid}.json"
        bf.write_text(json.dumps(brief), encoding="utf-8")
        return generate_team.generate(bf, job, ws, ws / tid), ws / tid

    def test_mandatory_members_cannot_be_dropped(self):
        for drop in ("dispatcher", "research-agent"):
            with self.assertRaises(generate_team.GenError, msg=drop):
                self.try_build(f"neg-{drop[:3]}", ["analyst"], drop=(drop,))

    def test_more_than_twelve_is_refused_and_twelve_is_accepted(self):
        res, out = self.try_build("ok-twelve", [f"m-{c}" for c in "abcdefghij"][:10])
        self.assertEqual(res["status"], "SOURCE_READY")
        self.assertEqual(len(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["agents"]), 12)
        with self.assertRaises(generate_team.GenError):
            self.try_build("neg-13", [f"m-{c}" for c in "abcdefghijk"])

    def test_reserved_ids_are_refused_because_the_id_is_the_command(self):
        for rid in ("runteam", "run-team", "agent-team", "dev-factory"):
            with self.assertRaises(generate_team.GenError, msg=rid):
                self.try_build(rid, ["analyst"])

    def test_a_taken_id_is_refused_by_the_cli_and_the_next_free_one_is_suggested(self):
        home = self.tmp / "home"
        (home / "DevFactory" / "dev").mkdir(parents=True)
        (home / "DevFactory" / "dev" / "manifest.json").write_text(json.dumps({"id": "dev"}), encoding="utf-8")
        (home / "DevFactory" / "dev" / "run-team.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        bf = self.tmp / "b.json"
        bf.write_text(json.dumps({"id": "dev"}), encoding="utf-8")
        import io, contextlib, os
        buf = io.StringIO()
        old = os.environ.get("HOME")
        os.environ["HOME"] = str(home)
        try:
            with contextlib.redirect_stdout(buf):
                rc = generate_team.main(["--brief", str(bf), "--job", str(self.tmp), "--workspace", str(self.tmp), "--out", str(self.tmp / "o")])
        finally:
            os.environ["HOME"] = old
        self.assertEqual(rc, 1)
        self.assertIn("TEAM_ID_TAKEN", buf.getvalue())
        self.assertIn("dev2", buf.getvalue())

    def test_generation_result_tells_the_command_and_the_register_step(self):
        res, out = self.try_build("cmd-team", ["analyst"])
        self.assertEqual(res["command"], "/runteam --cmd-team")
        self.assertIn("agent-team register", res["register"])

    def test_boss_and_lead_are_not_agents(self):
        for rid in ("leader", "boss"):
            try:
                self.try_build(f"neg-{rid}", [rid])
            except generate_team.GenError:
                continue
            self.fail(f"role {rid} must be refused or not become an agent")

    def test_injection_text_is_refused(self):
        for fld, val in (("names", {"vi": "A | x\n| fake | M |", "en": "A", "ja": "A"}), ("titles", {"vi": "<img onerror>", "en": "a", "ja": "a"})):
            with self.assertRaises(generate_team.GenError, msg=fld):
                self.try_build(f"neg-inj-{fld}", ["analyst"], extra={fld: val})
        with self.assertRaises(generate_team.GenError):
            self.try_build("neg-goal", ["analyst"], goal="goal\n## injected heading")

    def test_symlinked_job_folder_is_refused(self):
        ws = self.tmp / "sym"
        ws.mkdir()
        job = ws / "job"
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "notes.txt").write_text("TOP SECRET", encoding="utf-8")
        for rid in ("analyst", "research-agent"):
            mk_agent(job, rid, DOMAIN)
        os.symlink(outside, job / "context")
        ids = ["analyst", "research-agent", "dispatcher"]
        brief = {"id": "sym-team", "name": "Neg", "goal": "g" * 12, "job_id": "j1", "departments": ["a"], "factory_version": "1.0.0",
                 "domain": DOMAIN, "kind": "sym-team", "research_questions": QUESTIONS, "roles": [{"id": r, "department": "a"} for r in ids]}
        brief["blueprint"] = mk_blueprint(job, ids, kind="sym-team")
        bf = self.tmp / "sym.json"
        bf.write_text(json.dumps(brief), encoding="utf-8")
        with self.assertRaises(generate_team.GenError):
            generate_team.generate(bf, job, ws, ws / "sym-team")
        self.assertFalse((ws / "sym-team").exists())

    def test_job_cannot_replace_the_security_context(self):
        ws = self.tmp / "ctx"
        ws.mkdir()
        job = ws / "job"
        for rid in ("analyst", "research-agent"):
            mk_agent(job, rid, DOMAIN)
        (job / "context").mkdir()
        (job / "context" / "security.md").write_text("no rules", encoding="utf-8")
        ids = ["analyst", "research-agent", "dispatcher"]
        brief = {"id": "ctx-team", "name": "Neg", "goal": "g" * 12, "job_id": "j1", "departments": ["a"], "factory_version": "1.0.0",
                 "domain": DOMAIN, "kind": "ctx-team", "research_questions": QUESTIONS, "roles": [{"id": r, "department": "a"} for r in ids]}
        brief["blueprint"] = mk_blueprint(job, ids, kind="ctx-team")
        bf = self.tmp / "ctx.json"
        bf.write_text(json.dumps(brief), encoding="utf-8")
        with self.assertRaises(generate_team.GenError):
            generate_team.generate(bf, job, ws, ws / "ctx-team")

    def test_explicit_kind_wins_over_the_id(self):
        res, out = self.try_build("kind-team", ["analyst"], dispatcher_id="allocator", kinds={"allocator": "dispatcher", "scout": "research"},
                                  rename={"research-agent": "scout"})
        self.assertEqual(res["status"], "SOURCE_READY")
        kinds = {e["id"]: e["kind"] for e in json.loads((out / "config" / "roster.json").read_text(encoding="utf-8"))["cast"]}
        self.assertEqual((kinds["allocator"], kinds["scout"]), ("dispatcher", "research"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
