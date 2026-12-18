#!/usr/bin/env python3
"""Static validator for a factory / generated-team source tree (stdlib only).

Static validation only: it never executes code from the tree and never reads the
content of secret-looking files (it only reports that they exist).
Exit code: 0 = no errors, 1 = errors, 2 = usage/IO problem.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
from pathlib import Path

REQUIRED_SKILL_SECTIONS = [
    "## Khi dùng", "## Khi không dùng", "## Đầu vào bắt buộc", "## Các bước",
    "## Đầu ra", "## Xử lý lỗi", "## Hỏi / xin phép",
]
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SECRET_NAMES = re.compile(
    r"(^\.env(\..*)?$|\.env$|\.pem$|\.key$|\.p12$|\.pfx$|\.kdbx$|^id_rsa$|^id_ed25519$|^\.npmrc$|^\.pypirc$)",
    re.IGNORECASE,
)
SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__"}
LEAD_TEST_DIR = "_lead"
# Only unambiguous leftovers; the word "placeholder" itself is legitimate prose in skills about validation.
PLACEHOLDER_RE = re.compile(r"(\bTODO\b|\bFIXME\b|EXAMPLE-ONLY|lorem ipsum|https?://example\.(com|org))", re.IGNORECASE)


def parse_frontmatter(text: str):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            data = {}
            for ln in lines[1:i]:
                if not ln.strip() or ln.lstrip().startswith("#"):
                    continue
                if ":" not in ln:
                    return None, text
                k, v = ln.split(":", 1)
                data[k.strip()] = v.strip().strip('"').strip("'")
            return data, "\n".join(lines[i + 1:])
    return None, text


class Report:
    def __init__(self):
        self.errors, self.warnings, self.checks = [], [], 0

    def check(self, ok: bool, code: str, msg: str, path: str = "") -> bool:
        self.checks += 1
        if not ok:
            self.errors.append({"code": code, "message": msg, "path": path})
        return ok

    def warn(self, code: str, msg: str, path: str = ""):
        self.warnings.append({"code": code, "message": msg, "path": path})

    def as_dict(self):
        return {"static": "FAILED" if self.errors else "PASSED", "runtime": "NOT_RUN",
                "checks": self.checks, "errors": self.errors, "warnings": self.warnings}


def scan_files(root: Path, rep: Report) -> list[Path]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dp = Path(dirpath)
        keep = []
        for d in dirnames:
            if (dp / d).is_symlink():
                rep.check(False, "SYMLINK", "symlink not allowed", (dp / d).relative_to(root).as_posix())
            elif d not in SKIP_DIRS:
                keep.append(d)
        dirnames[:] = keep
        for f in filenames:
            p = dp / f
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                rep.check(False, "SYMLINK", "symlink not allowed", rel)
            elif SECRET_NAMES.search(f):
                rep.check(False, "SECRET_FILE", "secret-like file name in source", rel)
            else:
                out.append(p)
    return out


def load_json(path: Path, rep: Report, code: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        rep.check(False, code, "file missing", path.name)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        rep.check(False, code, f"invalid JSON: {e}", path.name)
    return None


def validate_skill(sd: Path, root: Path, rep: Report, seen: dict, owner: str):
    rel = sd.relative_to(root).as_posix()
    md = sd / "SKILL.md"
    if not rep.check(md.is_file(), "SKILL_MISSING", "SKILL.md missing", rel):
        return
    fm, body = parse_frontmatter(md.read_text(encoding="utf-8"))
    if not rep.check(fm is not None, "SKILL_FRONTMATTER", "missing/invalid frontmatter", rel + "/SKILL.md"):
        return
    sid = sd.name
    rep.check(ID_RE.match(sid) is not None, "SKILL_ID", "skill dir must be kebab-case", rel)
    rep.check(fm.get("name") == sid, "SKILL_NAME", f"name must equal dir name '{sid}'", rel + "/SKILL.md")
    desc = fm.get("description", "")
    rep.check(40 <= len(desc) <= 500, "SKILL_DESC", "description must be 40..500 chars", rel + "/SKILL.md")
    extra = set(fm) - {"name", "description"}
    if extra:
        rep.warn("SKILL_EXTRA_FIELDS", f"unverified frontmatter fields: {sorted(extra)}", rel + "/SKILL.md")
    for sec in REQUIRED_SKILL_SECTIONS:
        rep.check(sec in body, "SKILL_SECTION", f"missing section '{sec}'", rel + "/SKILL.md")
    if PLACEHOLDER_RE.search(body):
        rep.check(False, "PLACEHOLDER", "placeholder/fake endpoint text in skill", rel + "/SKILL.md")
    if sid in seen:
        rep.check(False, "SKILL_DUP", f"duplicate skill id (also in {seen[sid]})", rel)
    else:
        seen[sid] = owner
    tdir = root / "tests" / "skills" / owner / sid
    cj = tdir / "cases.json"
    if rep.check(cj.is_file(), "SKILL_TESTS", "cases.json missing", tdir.relative_to(root).as_posix()):
        cases = load_json(cj, rep, "SKILL_TESTS_JSON")
        if isinstance(cases, list):
            kinds = {c.get("kind") for c in cases if isinstance(c, dict)}
            rep.check(len(cases) >= 3, "SKILL_TESTS_COUNT", "need >= 3 cases", cj.relative_to(root).as_posix())
            rep.check({"positive", "negative"} <= kinds, "SKILL_TESTS_KINDS",
                      "need positive and negative cases", cj.relative_to(root).as_posix())
            for c in cases:
                st = c.get("status") if isinstance(c, dict) else None
                rep.check(st in ("NOT_RUN", "PASSED", "FAILED", "BLOCKED"), "SKILL_TESTS_STATUS",
                          f"bad status {st!r}", cj.relative_to(root).as_posix())
        else:
            rep.check(False, "SKILL_TESTS_JSON", "cases.json must be a list", cj.relative_to(root).as_posix())
    rep.check((tdir / "expected-results.md").is_file(), "SKILL_TESTS", "expected-results.md missing",
              tdir.relative_to(root).as_posix())


LEAD_ENTRY_SKILL = "run-team"
AGENT_FIELDS = {"name", "description", "tools", "skills", "model", "color"}


def validate_settings(root: Path, rep: Report) -> None:
    p = root / ".claude" / "team.settings.json"
    s = load_json(p, rep, "SETTINGS")
    if not isinstance(s, dict):
        return
    rel = ".claude/team.settings.json"
    rep.check((s.get("env") or {}).get("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS") == "1", "SETTINGS_TEAMS",
              "env must enable CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1", rel)
    perms = s.get("permissions") or {}
    deny = perms.get("deny") or []
    factory = (load_json(root / "manifest.json", rep, "MANIFEST") or {}).get("kind") == "factory"
    for needle in ("Bash(sudo *)", "Bash(git push *)", "Edit(./.claude/**)", "Read(./.env)"):
        # the factory opens .claude/skills (config/allowed_paths.json) and so denies the other parts of .claude one by one; a generated team keeps the whole-folder rule
        narrowed = factory and needle == "Edit(./.claude/**)" and all(x in deny for x in ("Edit(./.claude/hooks/**)", "Edit(./.claude/agents/**)", "Edit(./.claude/team.settings.json)"))
        rep.check(needle in deny or narrowed, "SETTINGS_DENY", f"permissions.deny must contain {needle}", rel)
    rep.check(factory or not (root / "config" / "allowed_paths.json").exists(), "SETTINGS_OPEN_PATHS", "only the factory may open extra paths (config/allowed_paths.json)", rel)
    allow = " ".join(perms.get("allow") or [])
    rep.check("Bash(*)" not in (perms.get("allow") or []) and "bypassPermissions" not in json.dumps(s),
              "SETTINGS_BYPASS", "no blanket Bash allow and no bypassPermissions", rel)
    rep.check(not any(a.startswith(("Read(//", "Edit(//", "Write(//")) for a in (perms.get("allow") or [])),
              "SETTINGS_ALLOW_ABS", "allow rules must stay inside the project (no // absolute paths)", rel)
    sl = s.get("statusLine")
    if sl is not None:
        mt = re.search(r"\.claude/hooks/([A-Za-z0-9_]+\.py)", str((sl or {}).get("command", "")))
        rep.check(mt is not None and (root / ".claude" / "hooks" / mt.group(1)).is_file(), "SETTINGS_STATUSLINE",
                  "statusLine command must run a script in .claude/hooks", rel)
    hooks = s.get("hooks") or {}
    for ev in ("PreToolUse", "TaskCompleted", "TeammateIdle"):
        rep.check(bool(hooks.get(ev)), "SETTINGS_HOOKS", f"hooks.{ev} missing", rel)
    for ev in hooks.values():
        for m in ev:
            for h in m.get("hooks", []):
                cmd = h.get("command", "")
                mt = re.search(r"(?:\.claude/hooks|web)/([A-Za-z0-9_]+\.py)", cmd)
                rep.check(mt is not None and ((root / ".claude" / "hooks" / mt.group(1)).is_file() or (root / "web" / mt.group(1)).is_file()), "SETTINGS_HOOK_FILE",
                          f"hook script missing: {cmd[:80]}", rel)


MAX_MEMBERS = 12
AGENT_KINDS = ("dispatcher", "research", "member")


def check_roster(root: Path, ids: list, rep: Report) -> None:
    """config/roster.json is the single source of the cast: its members must be exactly the manifest agents (= the agent files)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import roster as roster_mod
    for p in roster_mod.validate(roster_mod.load(root), [i for i in ids if isinstance(i, str)], MAX_MEMBERS):
        rep.check(False, "ROSTER", p, "config/roster.json")
    rep.checks += 1


BLUEPRINT_HEADING = re.compile(r"(?m)^##[ \t]*([0-9]+)[.)]")
FACTORY_ONLY = ("skill-engineer", "team-architect", "backend-engineer", "frontend-engineer", "qa-validator", "release-engineer",
                "staff-creator", "mcp-curator", "team-brief", "team-architecture", "team-orchestration", "team-packaging",
                "agent-authoring", "role-skill-design", "skill-authoring", "runtime-integration", "agent-skill-validation",
                "team-ui-development")
STATIC_SKILLS = ("work-dispatch", "cost-and-access", "run-team")     # copied from the factory on purpose: not clone-checked
CLONE_LIMIT = 0.5                                                      # shingle Jaccard against any factory skill
STOP = {"team", "with", "from", "that", "this", "your", "have", "will", "into", "dịch", "cho", "của", "và", "các", "những", "trong", "service"}


def blueprint_problems(text: str, role_ids: list) -> list:
    """Problems of a blueprint (8 numbered sections in order; the role table of section 2 equals the brief's roles). Empty = fine."""
    out = []
    marks = [(int(m.group(1)), m.start()) for m in BLUEPRINT_HEADING.finditer(text)]
    if [n for n, _ in marks] != list(range(1, 9)):
        return [f"blueprint must have exactly sections 1..8 in order (found {[n for n, _ in marks]})"]
    sec2 = text[marks[1][1]:marks[2][1]]
    ids = []
    for ln in sec2.splitlines():
        if not ln.strip().startswith("|"):
            continue
        cell = ln.strip().strip("|").split("|")[0].strip().strip("`").strip()
        if not cell or set(cell) <= set("-: ") or cell.lower() in ("id", "role", "role id"):
            continue
        ids.append(cell)
    if sorted(ids) != sorted(role_ids):
        out.append(f"blueprint section 2 role table {sorted(ids)} differs from the brief roles {sorted(role_ids)}")
    return out


def domain_terms(brief: dict) -> set:
    toks = re.findall(r"[^\W_]{4,}", str(brief.get("domain", "")).lower())
    return {t for t in toks if t not in STOP} | {str(x).lower() for x in brief.get("domain_terms", []) if isinstance(x, str) and x.strip()}


def _shingles(text: str) -> set:
    w = re.findall(r"\w+", text.lower())
    return {" ".join(w[i:i + 3]) for i in range(max(len(w) - 2, 0))}


def similarity(a: str, b: str) -> float:
    x, y = _shingles(a), _shingles(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def check_sources(root: Path, rep: Report) -> None:
    files = sorted((root / "research").glob("*/sources.json")) if (root / "research").is_dir() else []
    rep.check(bool(files), "GEN_SOURCES", "research/<id>/sources.json is required (the research member's dated sources)", "research")
    today = datetime.date.today() + datetime.timedelta(days=1)
    for f in files:
        rel = f.relative_to(root).as_posix()
        data = load_json(f, rep, "GEN_SOURCES")
        items = data.get("sources") if isinstance(data, dict) else data
        if not rep.check(isinstance(items, list) and items, "GEN_SOURCES", "sources.json must be a non-empty list (or {sources: [...]})", rel):
            continue
        for i, it in enumerate(items):
            ok = isinstance(it, dict) and re.match(r"^https?://\S+$", str(it.get("url", ""))) and str(it.get("provider", "")).strip() != ""
            acc = None
            try:
                acc = datetime.date.fromisoformat(str(it.get("accessed", ""))) if isinstance(it, dict) else None
            except ValueError:
                acc = None
            ok = ok and acc is not None and acc <= today
            ok = ok and (it.get("claims") or it.get("status") == "unreachable")
            rep.check(bool(ok), "GEN_SOURCES", f"source #{i}: needs url (http/https), provider, accessed (YYYY-MM-DD, not in the future) and claims", rel)


def check_guards(root: Path, ids: set, rep: Report) -> None:
    g = load_json(root / "config" / "guards.json", rep, "GEN_GUARDS")
    roles = g.get("roles") if isinstance(g, dict) else None
    if not rep.check(isinstance(roles, dict), "GEN_GUARDS", "config/guards.json needs a 'roles' object", "config/guards.json"):
        return
    for k, v in roles.items():
        rep.check(k == "*" or k in ids, "GEN_GUARDS", f"guards role {k!r} is not an agent of this team", "config/guards.json")
        rep.check(isinstance(v, list) and all(isinstance(x, str) and x.strip() and ".." not in x.split("/") and not x.startswith(("/", "~")) for x in v),
                  "GEN_GUARDS", f"guards for {k!r} must be relative globs", "config/guards.json")


def check_domain(root: Path, manifest: dict, brief: dict, factory, rep: Report) -> None:
    """Domain understanding: the role skills speak about THIS team's domain, are not clones of the factory's, and carry no factory leftovers."""
    terms = domain_terms(brief)
    agents = [a for a in manifest.get("agents", []) if isinstance(a, dict)]
    ids = {a.get("id") for a in agents}
    sk_root = root / ".claude" / "skills"
    owned: dict[str, str] = {}
    for a in agents:
        f = root / ".claude" / "agents" / f"{a.get('id')}.md"
        fm, body = parse_frontmatter(f.read_text(encoding="utf-8")) if f.is_file() else (None, "")
        if fm is None:
            continue
        for sid in [x.strip() for x in fm.get("skills", "").split(",") if x.strip()]:
            owned[sid] = a.get("id")
        if a.get("kind") != "dispatcher":
            low = (fm.get("description", "") + body).lower()
            rep.check(any(t in low for t in terms) or not terms, "GEN_DOMAIN", f"agent {a.get('id')} never mentions the team's domain terms", f".claude/agents/{f.name}")
    leak = [w for w in FACTORY_ONLY if w not in ids]
    fskills = {}
    if factory and (Path(factory) / ".claude" / "skills").is_dir():
        for d in sorted((Path(factory) / ".claude" / "skills").iterdir()):
            if (d / "SKILL.md").is_file() and d.name not in STATIC_SKILLS:
                fskills[d.name] = (d / "SKILL.md").read_text(encoding="utf-8")
    for d in sorted(sk_root.iterdir()) if sk_root.is_dir() else []:
        md = d / "SKILL.md"
        if d.name in STATIC_SKILLS or not md.is_file():
            continue
        tx = md.read_text(encoding="utf-8")
        rel = f".claude/skills/{d.name}/SKILL.md"
        if owned.get(d.name) is not None and terms:
            rep.check(any(t in tx.lower() for t in terms), "GEN_DOMAIN", f"skill {d.name} mentions none of the domain terms {sorted(terms)[:6]}", rel)
        for fname, ftx in fskills.items():
            sim = similarity(tx, ftx)
            rep.check(sim < CLONE_LIMIT, "GEN_CLONE", f"skill {d.name} is a near copy of factory skill {fname} (similarity {sim:.2f} >= {CLONE_LIMIT})", rel)
        hit = [w for w in leak if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", tx)]
        rep.check(not hit, "GEN_LEAK", f"skill {d.name} names factory-only members or skills: {hit}", rel)
    for a in agents:
        if a.get("kind") == "dispatcher":
            continue
        f = root / ".claude" / "agents" / f"{a.get('id')}.md"
        if f.is_file():
            tx = f.read_text(encoding="utf-8")
            hit = [w for w in leak if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", tx)]
            rep.check(not hit, "GEN_LEAK", f"agent {a.get('id')} names factory-only members or skills: {hit}", f".claude/agents/{f.name}")


def validate_generated(root: Path, manifest: dict, rep: Report, factory=None) -> None:
    """Checks that only a generated team must pass: the mandatory members and the shared team platform (voice, page, gate, entry)."""
    agents = [a for a in manifest.get("agents", []) if isinstance(a, dict)]
    kinds = [a.get("kind") for a in agents]
    for a in agents:
        rep.check(a.get("kind") in AGENT_KINDS, "GEN_KIND", f"agent kind must be one of {AGENT_KINDS}", str(a.get("id")))
    for need in ("dispatcher", "research"):
        rep.check(kinds.count(need) == 1, "GEN_MANDATORY", f"exactly one agent of kind '{need}' is mandatory", "manifest.json")
    rep.check(len(agents) <= MAX_MEMBERS, "GEN_SIZE", f"team size limit is {MAX_MEMBERS} members", "manifest.json")
    for lg in ("vi", "en", "ja"):
        rep.check((root / ".claude" / "languages" / f"{lg}.md").is_file(), "GEN_LANGUAGE", f"language file {lg}.md missing", ".claude/languages")
    s = load_json(root / ".claude" / "team.settings.json", rep, "SETTINGS")
    wired = "guard_grants.py" in json.dumps(s) if isinstance(s, dict) else False
    rep.check(wired and (root / ".claude" / "hooks" / "guard_grants.py").is_file(), "GEN_GRANTS",
              "guard_grants.py must be wired in team.settings.json and present", ".claude/team.settings.json")
    for rel in ("voice/voice_vi.py", "voice/voice_ja.py", "web/server.py", "web/chat.py", "web/static/index.html",
                "scripts/team_dispatch.py", "scripts/team_memory.py"):
        rep.check((root / rel).is_file(), "GEN_PLATFORM", "file of the shared team platform is missing", rel)
    cat = load_json(root / "config" / "mcp-catalog.json", rep, "MCP_CATALOG")
    if isinstance(cat, dict):
        ids = {a.get("id") for a in agents}
        rep.check(set(cat.get("roles", {})) == ids, "GEN_MCP_ROLES", "config/mcp-catalog.json roles must be exactly this team's agents", "config/mcp-catalog.json")
    vc = load_json(root / "voice" / "cast.json", rep, "GEN_VOICE_CAST")
    if isinstance(vc, dict):
        want = {a.get("id") for a in agents} | {"lead"}
        for key in ("vi", "ja_core", "ja_app"):
            have = set(vc.get(key, {})) if isinstance(vc.get(key), dict) else set()
            rep.check(want <= have, "GEN_VOICE_CAST", f"voice/cast.json '{key}' needs a voice for the Lead and every agent", "voice/cast.json")
    bj = load_json(root / "docs" / "brief.json", rep, "GEN_BRIEF")
    if isinstance(bj, dict):
        rep.check(bool(str(bj.get("domain", "")).strip()) and isinstance(bj.get("research_questions"), list) and len(bj["research_questions"]) >= 3,
                  "GEN_BRIEF", "docs/brief.json needs a domain and at least 3 research_questions", "docs/brief.json")
        check_domain(root, manifest, bj, factory, rep)
    ids = {a.get("id") for a in agents}
    bp = root / "docs" / "blueprint.md"
    if rep.check(bp.is_file(), "GEN_BLUEPRINT", "docs/blueprint.md (the approved blueprint) is missing", "docs/blueprint.md"):
        for pr in blueprint_problems(bp.read_text(encoding="utf-8"), [i for i in ids if isinstance(i, str)]):
            rep.check(False, "GEN_BLUEPRINT", pr, "docs/blueprint.md")
    check_sources(root, rep)
    check_guards(root, ids, rep)
    rs = root / "run-team.sh"
    rep.check(rs.is_file() and os.access(rs, os.X_OK), "GEN_ENTRY_EXEC", "run-team.sh must be executable", "run-team.sh")


def validate(root: Path, factory=None) -> Report:
    rep = Report()
    root = root.resolve()
    if not rep.check(root.is_dir(), "ROOT", "source path is not a directory", str(root)):
        return rep
    scan_files(root, rep)
    claude = root / ".claude"
    rep.check((root / "CLAUDE.md").is_file(), "LEAD_CLAUDE_MD", "CLAUDE.md (Main Session) missing")
    rep.check((root / "run-team.sh").is_file(), "ENTRYPOINT", "run-team.sh missing")
    run_skill = claude / "skills" / LEAD_ENTRY_SKILL / "SKILL.md"
    if rep.check(run_skill.is_file(), "LEAD_SKILL", ".claude/skills/run-team/SKILL.md missing"):
        fm, _ = parse_frontmatter(run_skill.read_text(encoding="utf-8"))
        rep.check(fm is not None and fm.get("name") == LEAD_ENTRY_SKILL and fm.get("disable-model-invocation") == "true",
                  "LEAD_SKILL_FM", "run-team needs name: run-team and disable-model-invocation: true",
                  ".claude/skills/run-team/SKILL.md")
    validate_settings(root, rep)
    rep.check((claude / "languages").is_dir() and any((claude / "languages").glob("*.md")), "LANGUAGES",
              ".claude/languages/*.md missing")

    agents_dir = claude / "agents"
    rep.check(agents_dir.is_dir(), "AGENTS_DIR", ".claude/agents missing")
    agent_files = sorted(f for f in agents_dir.glob("*.md") if f.is_file() and not f.is_symlink()) if agents_dir.is_dir() else []
    for f in agent_files:
        rep.check("leader" not in f.stem.lower(), "LEADER_FORBIDDEN", "agents/*leader* is forbidden", f".claude/agents/{f.name}")

    manifest = load_json(root / "manifest.json", rep, "MANIFEST")
    ids: list[str] = []
    if isinstance(manifest, dict):
        tl = manifest.get("team_lead") or {}
        rep.check(tl.get("kind") == "main-session", "MANIFEST_LEAD", "team_lead.kind must be 'main-session'")
        rep.check(tl.get("instructions") == "CLAUDE.md", "MANIFEST_LEAD", "team_lead.instructions must be CLAUDE.md")
        rep.check(tl.get("skill") == ".claude/skills/run-team/SKILL.md", "MANIFEST_LEAD",
                  "team_lead.skill must be .claude/skills/run-team/SKILL.md")
        rep.check(manifest.get("entrypoint") == "run-team.sh", "MANIFEST_ENTRY", "entrypoint must be run-team.sh")
        rep.check(manifest.get("kind") in ("factory", "generated-team"), "MANIFEST_KIND", "kind must be factory|generated-team")
        agents = manifest.get("agents")
        if rep.check(isinstance(agents, list) and agents, "MANIFEST_AGENTS", "agents must be a non-empty list"):
            for a in agents:
                aid = a.get("id", "") if isinstance(a, dict) else ""
                ids.append(aid)
                rep.check(ID_RE.match(aid) is not None, "MANIFEST_ID", "agent id must be kebab-case", aid)
                rep.check("leader" not in aid.lower(), "LEADER_FORBIDDEN", "leader in manifest.agents", aid)
                rep.check(isinstance(a, dict) and a.get("role") in ("teammate", "member"), "MANIFEST_ROLE",
                          "agent role must be teammate/member", aid)
                rep.check(isinstance(a, dict) and a.get("path") == f".claude/agents/{aid}.md", "MANIFEST_PATH",
                          "agent path must be .claude/agents/<id>.md", aid)
            rep.check(len(set(ids)) == len(ids), "MANIFEST_DUP", "duplicate agent id")
        if manifest.get("kind") == "factory":
            expected = {"research-agent", "skill-engineer", "team-architect", "backend-engineer",
                        "frontend-engineer", "qa-validator", "release-engineer", "dispatcher", "mcp-curator", "staff-creator"}
            rep.check(set(ids) == expected and len(ids) == 10,
                      "FACTORY_ROLES", "factory must have exactly the 10 defined teammates (7 specialists + the dispatcher + the mcp-curator + the staff-creator, added by the user's decision)")
        check_roster(root, ids, rep)
        if manifest.get("kind") == "generated-team":
            validate_generated(root, manifest, rep, factory)
        diff = sorted(set(ids) ^ {f.stem for f in agent_files})
        rep.check(not diff, "MANIFEST_DIRS", f"manifest agents and .claude/agents differ: {diff}")
        v = manifest.get("validation") or {}
        rep.check(v.get("runtime") in (None, "NOT_RUN", "PASSED", "FAILED"), "MANIFEST_VALIDATION", "bad validation.runtime")

    skills_dir = claude / "skills"
    skill_dirs = {d.name: d for d in sorted(skills_dir.iterdir()) if d.is_dir() and not d.is_symlink()} if skills_dir.is_dir() else {}
    owner_of: dict[str, str] = {}
    for f in agent_files:
        rel = f".claude/agents/{f.name}"
        rep.check(ID_RE.match(f.stem) is not None, "AGENT_ID", "agent file must be kebab-case", rel)
        fm, _ = parse_frontmatter(f.read_text(encoding="utf-8"))
        if not rep.check(fm is not None, "AGENT_FRONTMATTER", "missing/invalid frontmatter", rel):
            continue
        rep.check(fm.get("name") == f.stem, "AGENT_NAME", f"name must equal '{f.stem}'", rel)
        rep.check(len(fm.get("description", "")) >= 40, "AGENT_DESC", "description missing/short", rel)
        tools = [t.strip() for t in fm.get("tools", "").split(",") if t.strip()]
        rep.check(bool(tools) and "*" not in fm.get("tools", ""), "AGENT_TOOLS",
                  "tools must be an explicit allowlist (omitting it inherits everything)", rel)
        rep.check("Agent" not in tools and "Task" not in tools, "AGENT_NESTED", "teammates must not get a tool that spawns agents", rel)
        extra = set(fm) - AGENT_FIELDS
        if extra:
            rep.warn("AGENT_EXTRA_FIELDS", f"unverified frontmatter fields: {sorted(extra)}", rel)
        for s in [x.strip() for x in fm.get("skills", "").split(",") if x.strip()]:
            if rep.check(s in skill_dirs, "AGENT_SKILL_MISSING", f"skill '{s}' not found in .claude/skills", rel):
                rep.check(s not in owner_of, "SKILL_SHARED", f"skill '{s}' assigned to two agents", rel)
                owner_of.setdefault(s, f.stem)
        if not fm.get("skills"):
            rep.warn("AGENT_NO_SKILLS", "agent lists no skills", rel)

    seen: dict[str, str] = {}
    for sid, sd in skill_dirs.items():
        if sid == LEAD_ENTRY_SKILL:
            continue
        validate_skill(sd, root, rep, seen, owner_of.get(sid, LEAD_TEST_DIR))
    return rep


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print("usage: validate_team.py <source-path> [<factory-path>]", file=sys.stderr)
        return 2
    root = Path(argv[1])
    if not root.exists():
        print(f"not found: {root}", file=sys.stderr)
        return 2
    rep = validate(root, Path(argv[2]) if len(argv) == 3 else None)
    print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=2))
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
