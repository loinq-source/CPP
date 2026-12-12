#!/usr/bin/env python3
"""Assemble a generated-team source tree from a Team brief and the job's authored artifacts.

It never invents agents or skills: every role in the brief must already have
<job>/.claude/agents/<role>.md (produced by research-agent / skill-engineer). It only adds the
structural files (manifest, Lead instructions, entrypoint, docs, diagrams) and refuses to
publish the result unless validate_team passes.

  generate_team.py --brief brief.json --job <job-dir> --workspace <approved-ws> --out <team-dir>
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
FACTORY_ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import generate_diagrams  # noqa: E402
import validate_team  # noqa: E402

ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SECRET = validate_team.SECRET_NAMES
COPY_DIRS = [".claude/agents", ".claude/skills", "research", "workflows", "context", "mcp", "tests",
             "docs/roles", "docs/skill-briefs"]


class GenError(Exception):
    pass


def load_brief(path: Path) -> dict:
    try:
        b = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise GenError(f"brief unreadable: {e}")
    for k in ("id", "name", "goal", "roles", "job_id"):
        if not b.get(k):
            raise GenError(f"brief missing '{k}'")
    if not ID_RE.match(b["id"]) or b["id"] == "dev-factory":
        raise GenError("brief.id must be kebab-case and not 'dev-factory'")
    b.setdefault("version", "0.1.0")
    b.setdefault("departments", [])
    b.setdefault("factory_version", "unknown")
    if not VER_RE.match(b["version"]):
        raise GenError("brief.version must be MAJOR.MINOR.PATCH")
    seen = set()
    for r in b["roles"]:
        rid = r.get("id", "")
        if not ID_RE.match(rid) or "leader" in rid:
            raise GenError(f"invalid role id: {rid!r}")
        if rid in seen:
            raise GenError(f"duplicate role id: {rid}")
        seen.add(rid)
        if r.get("department") and r["department"] not in b["departments"]:
            raise GenError(f"role {rid}: department {r['department']!r} not in brief.departments")
    return b


def real(p: Path) -> Path:
    return Path(os.path.realpath(p))


def copy_tree_safe(src: Path, dst: Path) -> None:
    for dirpath, dirnames, filenames in os.walk(src, followlinks=False):
        dp = Path(dirpath)
        for d in dirnames:
            if (dp / d).is_symlink():
                raise GenError(f"symlink in job: {(dp / d).relative_to(src)}")
        for f in filenames:
            p = dp / f
            rel = p.relative_to(src)
            if p.is_symlink():
                raise GenError(f"symlink in job: {rel}")
            if SECRET.search(f):
                raise GenError(f"secret-like file in job: {rel}")
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst / rel)


def tmpl(fname: str, /, **kw) -> str:
    return Template((FACTORY_ROOT / "templates" / "team" / fname).read_text(encoding="utf-8")).substitute(**kw)


def write(path: Path, text: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    if mode:
        os.chmod(path, mode)


def generate(brief_path: Path, job: Path, workspace: Path, out: Path) -> dict:
    brief = load_brief(brief_path)
    ws, job, out_abs = real(workspace), real(job), real(out.parent) / out.name
    if not ws.is_dir():
        raise GenError("workspace does not exist")
    if ws not in out_abs.parents:
        raise GenError("output must be inside the approved workspace")
    if job != ws and ws not in job.parents:
        raise GenError("job directory must be inside the approved workspace")
    if out_abs.exists() and (not out_abs.is_dir() or any(out_abs.iterdir())):
        raise GenError("output directory exists and is not empty (refusing to overwrite)")
    missing = [r["id"] for r in brief["roles"] if not (job / ".claude" / "agents" / f"{r['id']}.md").is_file()]
    if missing:
        raise GenError(f"roles without authored .claude/agents/<role>.md (not fabricated): {missing}")
    extra = sorted(f.stem for f in (job / ".claude" / "agents").glob("*.md")) if (job / ".claude" / "agents").is_dir() else []
    unknown = sorted(set(extra) - {r["id"] for r in brief["roles"]})
    if unknown:
        raise GenError(f"job has agents not in the brief: {unknown}")

    build = Path(tempfile.mkdtemp(prefix=out_abs.name + ".building-", dir=str(out_abs.parent)))
    try:
        for d in COPY_DIRS:
            if (job / d).is_dir():
                copy_tree_safe(job / d, build / d)
        roles_list = "\n".join(
            f"- `{r['id']}`" + (f" ({r['department']})" if r.get("department") else "") for r in brief["roles"])
        ctx = dict(id=brief["id"], name=brief["name"], goal=brief["goal"], roles_list=roles_list,
                   departments=", ".join(brief["departments"]) or "(none)")
        write(build / "CLAUDE.md", tmpl("CLAUDE.md.tmpl", **ctx))
        write(build / ".claude" / "skills" / "run-team" / "SKILL.md", tmpl("team-lead.md.tmpl", **ctx))
        # A generated team has no dispatcher to open capabilities, so the capability gate (guard_grants.py) is not part of it.
        st = json.loads((FACTORY_ROOT / ".claude" / "team.settings.json").read_text(encoding="utf-8"))
        st["hooks"]["PreToolUse"] = [m for m in st["hooks"]["PreToolUse"] if "guard_grants.py" not in json.dumps(m) and "guard_mcp.py" not in json.dumps(m)]
        st["permissions"]["allow"] = [x for x in st["permissions"]["allow"] if "mcp_broker" not in x]   # the MCP role gate knows only the factory's roles
        write(build / ".claude" / "team.settings.json", json.dumps(st, ensure_ascii=False, indent=2) + "\n")
        for sc in ("team_memory.py", "team_dispatch.py"):                      # the copied chat page imports them
            write(build / "scripts" / sc, (FACTORY_ROOT / "scripts" / sc).read_text(encoding="utf-8"))
        write(build / "config" / "model-policy.json", (FACTORY_ROOT / "config" / "model-policy.json").read_text(encoding="utf-8"))
        for hk in ("_common.py", "guard_paths.py", "guard_bash.py", "guard_config.py", "audit_log.py", "check_deliverable.py"):
            write(build / ".claude" / "hooks" / hk, (FACTORY_ROOT / ".claude" / "hooks" / hk).read_text(encoding="utf-8"))
        for wf in ("chat.py", "server.py", "config.py", "static/index.html"):   # localhost chat page; the team settings reference web/chat.py
            write(build / "web" / wf, (FACTORY_ROOT / "web" / wf).read_text(encoding="utf-8"))
        for lg in ("vi", "en", "ja"):
            write(build / ".claude" / "languages" / f"{lg}.md", (FACTORY_ROOT / ".claude" / "languages" / f"{lg}.md").read_text(encoding="utf-8"))
        write(build / "README.md", tmpl("README.md.tmpl", **ctx))
        write(build / ".gitignore", tmpl("gitignore.tmpl", **ctx))
        write(build / "run-team.sh", (FACTORY_ROOT / "templates" / "team" / "run-team.sh").read_text(encoding="utf-8"), 0o755)
        manifest = {
            "schema_version": 1, "id": brief["id"], "version": brief["version"], "kind": "generated-team",
            "provenance": {"created_by_team": "dev-factory", "factory_version": brief["factory_version"],
                           "job_id": brief["job_id"]},
            "entrypoint": "run-team.sh", "departments": brief["departments"],
            "team_lead": {"kind": "main-session", "instructions": "CLAUDE.md", "skill": ".claude/skills/run-team/SKILL.md"},
            "agents": [{"id": r["id"], "role": "member", "department": r.get("department", ""),
                        "path": f".claude/agents/{r['id']}.md"} for r in brief["roles"]],
            "validation": {"static": "NOT_RUN", "runtime": "NOT_RUN"}, "release_status": "UNPUBLISHED",
        }
        write(build / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        write(build / "version.json", json.dumps({"id": brief["id"], "version": brief["version"], "commit": None}, indent=2) + "\n")
        write(build / "CHANGELOG.md", f"# Changelog\n\n## {brief['version']} (unreleased)\n- Generated by dev-factory job {brief['job_id']}.\n")
        write(build / "docs" / "TEAM_OVERVIEW.md", f"# {brief['name']}\n\n{brief['goal']}\n")
        write(build / "docs" / "TEAM_STRUCTURE.md", "# Structure\n\n" + roles_list + "\n")
        write(build / "docs" / "TEAM_WORKFLOW.md", "# Workflow\n\nSee `workflows/` (authored by team-architect).\n")
        write(build / "docs" / "TEAM_PERMISSIONS.md",
              "# Permissions\n\nLead may invoke all Skills of this Team; each member only its own. "
              "See `docs/diagrams/permissions.mmd`.\n")
        write(build / "docs" / "VALIDATION_REPORT.md",
              "# Validation report\n\n- static: see `scripts/validate_team.py` output\n- runtime: NOT_RUN\n")
        (build / "scripts").mkdir(exist_ok=True)
        for s in ("validate_team.py", "generate_diagrams.py"):  # materialized copies, no link back to the Factory
            shutil.copyfile(HERE / s, build / "scripts" / s)
        out_dir = build / "docs" / "diagrams"
        out_dir.mkdir(parents=True, exist_ok=True)
        for n, t in generate_diagrams.render(build).items():
            write(out_dir / n, t)
        (build / "tests" / "agents").mkdir(parents=True, exist_ok=True)
        (build / "tests" / "integration").mkdir(parents=True, exist_ok=True)
        rep = validate_team.validate(build)
        result = rep.as_dict()
        if rep.errors:
            raise GenError("generated team failed static validation: " +
                           "; ".join(f"{e['code']}@{e['path']}" for e in rep.errors[:8]))
        manifest["validation"]["static"] = "PASSED"
        write(build / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        if out_abs.exists():
            out_abs.rmdir()
        build.rename(out_abs)
        return {"status": "SOURCE_READY", "out": str(out_abs), "static": "PASSED", "runtime": "NOT_RUN",
                "warnings": result["warnings"], "agents": [r["id"] for r in brief["roles"]]}
    except BaseException:
        shutil.rmtree(build, ignore_errors=True)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        print(json.dumps(generate(Path(a.brief), Path(a.job), Path(a.workspace), Path(a.out)), ensure_ascii=False, indent=2))
    except GenError as e:
        print(json.dumps({"status": "BLOCKED", "reason": str(e)}, ensure_ascii=False, indent=2))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
