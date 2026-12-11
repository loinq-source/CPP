#!/usr/bin/env python3
"""Generate the Claude Code PLUGIN + local MARKETPLACE for DEV Factory from team/dev-factory (never hand-edit the output).

Facts used (code.claude.com/docs plugins-reference, read 2026-12-12; re-verify per Claude Code version):
- manifest .claude-plugin/plugin.json (only `name` required); agents/<name>.md; skills/<name>/SKILL.md; hooks/hooks.json
  with a top-level "hooks" key and ${CLAUDE_PLUGIN_ROOT}; marketplace .claude-plugin/marketplace.json.
- A plugin cannot ship CLAUDE.md or set the main-session agent -> the Lead's instructions ship as the skill `team-lead`.
- Plugin hooks load in every session while the plugin is enabled -> our hooks run with --plugin-mode (no-op outside a
  Factory session that exported AGENT_TEAM_WORKSPACE).
- Plugin agents ignore permissionMode/hooks/mcpServers, and skills are not per-agent ACL: the role boundaries here are
  instructions, NOT enforcement.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "team" / "dev-factory"
MARKET = "dev-factory-marketplace"
PLUGIN = "dev-factory"


def frontmatter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text.replace("\r\n", "\n"), re.S)
    if not m:
        raise SystemExit("missing frontmatter")
    fm = {}
    for ln in m.group(1).splitlines():
        k, _, v = ln.partition(":")
        fm[k.strip()] = v.strip()
    return fm, m.group(2)


def write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")


def build(out: Path, python_cmd: str) -> dict:
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    plug = out / "plugins" / PLUGIN
    if out.exists():
        shutil.rmtree(out)
    plug.mkdir(parents=True)

    write(plug / ".claude-plugin" / "plugin.json", json.dumps({
        "name": PLUGIN,
        "version": manifest["version"],
        "description": "DEV Factory: a Team Lead playbook plus 7 teammates and 11 skills that design and package new agent Teams.",
        "author": {"name": "DEV Factory"},
        "keywords": ["agent-team", "factory"],
    }, indent=2, ensure_ascii=False) + "\n")

    # 7 teammates -> agents/<id>.md (frontmatter name+description only; body unchanged)
    ids = [a["id"] for a in manifest["agents"]]
    for aid in ids:
        text = (SRC / "agents" / aid / "AGENT.md").read_text(encoding="utf-8")
        fm, body = frontmatter(text)
        assert fm["name"] == aid, aid
        write(plug / "agents" / f"{aid}.md", f"---\nname: {aid}\ndescription: {fm['description']}\n---\n{body}")

    # 11 skills (lead + role skills) -> skills/<id>/SKILL.md
    skills = []
    for f in sorted((SRC / "skills").glob("*/SKILL.md")) + sorted((SRC / "agents").glob("*/skills/*/SKILL.md")):
        write(plug / "skills" / f.parent.name / "SKILL.md", f.read_text(encoding="utf-8"))
        skills.append(f.parent.name)

    # The Lead is the Main Session, not an Agent: its instructions become a skill.
    lead_fm = ("---\nname: team-lead\ndescription: Start here. Instructions for the Main Session acting as DEV Factory Team Lead "
               "(orchestrates the 7 teammates, applies the security and deletion rules, reports honestly). "
               "Use at the beginning of any DEV Factory session.\n---\n\n")
    write(plug / "skills" / "team-lead" / "SKILL.md",
          lead_fm
          + "> This session is the Team Lead (Main Session). It is not an Agent and there is no `leader` agent.\n"
          + "> Reference folders (`workflows/`, `standards/`, `rules/`, `mcp/`) are in the plugin directory (CLAUDE_PLUGIN_ROOT).\n\n"
          + (SRC / "CLAUDE.md").read_text(encoding="utf-8").replace("\r\n", "\n") + "\n---\n\n"
          + (SRC / "config" / "team-lead.md").read_text(encoding="utf-8").replace("\r\n", "\n"))

    for d in ("workflows", "standards", "rules", "mcp", "docs"):
        if (SRC / d).is_dir():
            for f in sorted((SRC / d).rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts:
                    write(plug / d / f.relative_to(SRC / d), f.read_text(encoding="utf-8"))

    # Hooks: second layer only; run in --plugin-mode so they never touch non-Factory sessions.
    for f in sorted((SRC / "hooks" / "team").glob("*.py")):
        write(plug / "hooks" / f.name, f.read_text(encoding="utf-8"))
    hk = lambda script: {"type": "command", "command": f'{python_cmd} "${{CLAUDE_PLUGIN_ROOT}}/hooks/{script}" --plugin-mode'}
    write(plug / "hooks" / "hooks.json", json.dumps({"hooks": {
        "PreToolUse": [
            {"matcher": "Read|Write|Edit|MultiEdit|NotebookEdit|Glob|Grep", "hooks": [hk("guard_paths.py")]},
            {"matcher": "Bash|PowerShell", "hooks": [hk("guard_bash.py")]}],
        "PostToolUse": [{"matcher": "*", "hooks": [hk("audit_log.py")]}],
    }}, indent=2) + "\n")

    write(plug / "README.md",
          "# DEV Factory plugin (generated)\n\nGenerated by `packaging/build_plugin.py`; do not edit.\n\n"
          "Install: `claude plugin marketplace add loinq-source/CPP` then `claude plugin install dev-factory@dev-factory-marketplace`\n"
          "(or `/plugin install dev-factory --marketplace loinq-source/CPP`).\n\n"
          "Start a session, then run `/dev-factory:team-lead`. Teammates: `dev-factory:<agent>`.\n\n"
          "Limits: plugin agents ignore permissionMode/hooks/mcpServers; skills are visible to all agents (role isolation is by "
          "instruction only); hooks are a second layer and only act when `AGENT_TEAM_WORKSPACE` is exported; no sandbox is "
          "configured by a plugin. Never READY-verified: see docs/SECURITY.md in the repository.\n")

    write(out / ".claude-plugin" / "marketplace.json", json.dumps({
        "name": MARKET,
        "owner": {"name": "DEV Factory"},
        "description": "DEV Factory: builds new agent Teams (Team Lead playbook, 7 teammates, 11 skills).",
        "plugins": [{"name": PLUGIN, "source": f"./plugins/{PLUGIN}",
                     "description": "DEV Factory team builder (7 teammates, 11 skills).", "version": manifest["version"]}],
    }, indent=2, ensure_ascii=False) + "\n")
    if out.resolve() == (ROOT / "marketplace").resolve():
        # Repo-root marketplace so `claude plugin marketplace add <owner>/<repo>` works from GitHub.
        write(ROOT / ".claude-plugin" / "marketplace.json", json.dumps({
            "name": MARKET,
            "owner": {"name": "DEV Factory"},
            "description": "DEV Factory: builds new agent Teams (Team Lead playbook, 7 teammates, 11 skills).",
            "plugins": [{"name": PLUGIN, "source": f"./marketplace/plugins/{PLUGIN}",
                         "description": "DEV Factory team builder (7 teammates, 11 skills).",
                         "version": manifest["version"]}],
        }, indent=2, ensure_ascii=False) + "\n")
    return {"plugin": PLUGIN, "version": manifest["version"], "agents": len(ids), "skills": len(skills) + 1,
            "out": str(out)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "marketplace"))
    ap.add_argument("--python", default="python3", help="interpreter name hooks call (python3 on macOS/Linux, python on Windows)")
    a = ap.parse_args()
    print(json.dumps(build(Path(a.out), a.python), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
