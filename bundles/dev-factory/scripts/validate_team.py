#!/usr/bin/env python3
"""Static validator for a dev-factory / generated-team source tree (stdlib only).

Static validation only: it never executes code from the tree and never reads the
content of secret-looking files (it only reports that they exist).
Exit code: 0 = no errors, 1 = errors, 2 = usage/IO problem.
"""
from __future__ import annotations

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


def validate(root: Path) -> Report:
    rep = Report()
    root = root.resolve()
    if not rep.check(root.is_dir(), "ROOT", "source path is not a directory", str(root)):
        return rep
    scan_files(root, rep)
    rep.check((root / "CLAUDE.md").is_file(), "LEAD_CLAUDE_MD", "CLAUDE.md (Main Session) missing")
    rep.check((root / "config" / "team-lead.md").is_file(), "LEAD_CONFIG", "config/team-lead.md missing")
    rep.check((root / "runteam.sh").is_file(), "ENTRYPOINT", "runteam.sh missing")

    agents_dir = root / "agents"
    agent_dirs = sorted(d for d in agents_dir.iterdir() if d.is_dir() and not d.is_symlink()) if agents_dir.is_dir() else []
    rep.check(agents_dir.is_dir(), "AGENTS_DIR", "agents/ missing")
    for d in agent_dirs:
        rep.check("leader" not in d.name.lower(), "LEADER_FORBIDDEN", "agents/*leader* is forbidden", f"agents/{d.name}")

    manifest = load_json(root / "manifest.json", rep, "MANIFEST")
    ids: list[str] = []
    if isinstance(manifest, dict):
        tl = manifest.get("team_lead") or {}
        rep.check(tl.get("kind") == "main-session", "MANIFEST_LEAD", "team_lead.kind must be 'main-session'")
        rep.check(tl.get("instructions") == "CLAUDE.md", "MANIFEST_LEAD", "team_lead.instructions must be CLAUDE.md")
        rep.check(tl.get("config") == "config/team-lead.md", "MANIFEST_LEAD", "team_lead.config must be config/team-lead.md")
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
                rep.check(isinstance(a, dict) and a.get("path") == f"agents/{aid}", "MANIFEST_PATH",
                          "agent path must be agents/<id>", aid)
            rep.check(len(set(ids)) == len(ids), "MANIFEST_DUP", "duplicate agent id")
        if manifest.get("kind") == "factory":
            expected = {"research-agent", "skill-engineer", "team-architect", "backend-engineer",
                        "frontend-engineer", "qa-validator", "release-engineer"}
            rep.check(manifest.get("id") == "dev-factory" and set(ids) == expected and len(ids) == 7,
                      "FACTORY_ROLES", "factory must have exactly the 7 defined teammates")
        diff = sorted(set(ids) ^ {d.name for d in agent_dirs})
        rep.check(not diff, "MANIFEST_DIRS", f"manifest agents and agents/ differ: {diff}")
        v = manifest.get("validation") or {}
        rep.check(v.get("runtime") in (None, "NOT_RUN", "PASSED", "FAILED"), "MANIFEST_VALIDATION", "bad validation.runtime")

    seen: dict[str, str] = {}
    for d in agent_dirs:
        rel = f"agents/{d.name}"
        rep.check(ID_RE.match(d.name) is not None, "AGENT_ID", "agent dir must be kebab-case", rel)
        md = d / "AGENT.md"
        if not rep.check(md.is_file(), "AGENT_MISSING", "AGENT.md missing", rel):
            continue
        fm, _ = parse_frontmatter(md.read_text(encoding="utf-8"))
        if rep.check(fm is not None, "AGENT_FRONTMATTER", "missing/invalid frontmatter", rel + "/AGENT.md"):
            rep.check(fm.get("name") == d.name, "AGENT_NAME", f"name must equal '{d.name}'", rel + "/AGENT.md")
            rep.check(len(fm.get("description", "")) >= 40, "AGENT_DESC", "description missing/short", rel + "/AGENT.md")
            extra = set(fm) - {"name", "description"}
            if extra:
                rep.warn("AGENT_EXTRA_FIELDS", f"unverified frontmatter fields: {sorted(extra)}", rel + "/AGENT.md")
        sk = d / "skills"
        if sk.is_dir():
            for sd in sorted(x for x in sk.iterdir() if x.is_dir() and not x.is_symlink()):
                validate_skill(sd, root, rep, seen, d.name)
        else:
            rep.warn("AGENT_NO_SKILLS", "agent has no skills/ directory", rel)

    lead = root / "skills"
    if lead.is_dir():
        for sd in sorted(x for x in lead.iterdir() if x.is_dir() and not x.is_symlink()):
            validate_skill(sd, root, rep, seen, LEAD_TEST_DIR)
    return rep


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: validate_team.py <source-path>", file=sys.stderr)
        return 2
    root = Path(argv[1])
    if not root.exists():
        print(f"not found: {root}", file=sys.stderr)
        return 2
    rep = validate(root)
    print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=2))
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
