#!/usr/bin/env python3
"""PreToolUse hook for Skill and mcp__* tools: enforces the per-agent settings the user chose on the web page
(<chat dir>/config.json, written by web/config.py) and the role rule "a teammate only uses its own role's Skills".

Block = exit 2 with the reason on stderr (documented). This is a preference/role layer, not a secrecy control:
a missing or unreadable config means "nothing switched off" (allow); the path/bash guards stay fail-closed on their own.
The Lead is the main session (no agent_type in the event); teammates carry agent_type = their agent file name."""
import json
import os
import re
import sys
from pathlib import Path

LOCKED_MCP = {"chat"}          # the Lead listens to the user through it
LOCKED_SKILLS = {"run-team"}


def chat_dir() -> Path:
    d = os.environ.get("AGENT_TEAM_CHAT_DIR")
    if d:
        return Path(d)
    ws = os.environ.get("AGENT_TEAM_WORKSPACE") or os.environ.get("CLAUDE_PROJECT_DIR") or "."
    return Path(ws) / ".chat"


def team_root() -> Path:
    return Path(__file__).resolve().parents[2]


def own_skills(agent: str) -> list:
    f = team_root() / ".claude" / "agents" / f"{agent}.md"
    if not re.fullmatch(r"[a-z0-9-]+", agent) or not f.is_file():
        return None            # unknown agent: nothing to compare with, allow
    m = re.match(r"^---\r?\n(.*?)\r?\n---", f.read_text(encoding="utf-8"), re.S)
    for line in (m.group(1).splitlines() if m else []):
        k, _, v = line.partition(":")
        if k.strip() == "skills":
            return [s.strip() for s in v.split(",") if s.strip()]
    return []


def team_id() -> str:
    """The id of the team this hook belongs to (manifest.json), for messages."""
    try:
        return str(json.loads((Path(__file__).resolve().parents[2] / "manifest.json").read_text(encoding="utf-8")).get("id") or "team")
    except Exception:
        return "team"


def block(why: str) -> None:
    sys.stderr.write(f"BLOCKED by {team_id()} settings: {why}\n")
    sys.exit(2)


def main():
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        tool = ev.get("tool_name", "") if isinstance(ev, dict) else ""
        ti = (ev.get("tool_input") or {}) if isinstance(ev, dict) else {}
        agent = ((ev.get("agent_type") or "").strip() if isinstance(ev, dict) else "") or "lead"
        try:
            cfg = json.loads((chat_dir() / "config.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cfg = {}
        if not isinstance(cfg, dict):
            cfg = {}
        if tool == "Skill":
            name = str(ti.get("skill") or "").strip()
            if not name:
                return
            if name not in LOCKED_SKILLS and name in ((cfg.get("skills") or {}).get(agent) or []):
                block(f"the Skill '{name}' is switched off for '{agent}' (agent settings on the team web page)")
            if agent != "lead":
                own = own_skills(agent)
                if own is not None and name not in own:
                    block(f"'{name}' is not one of the Skills of role '{agent}' (own: {', '.join(own) or 'none'})")
        elif tool.startswith("mcp__"):
            parts = tool.split("__")
            server = parts[1] if len(parts) > 2 else ""
            if server and not (agent == "lead" and server in LOCKED_MCP):
                if server in (cfg.get("mcp_off") or []):
                    block(f"the MCP server '{server}' is switched off (agent settings on the team web page)")
                if server in ((cfg.get("mcp_agents") or {}).get(agent) or []):
                    block(f"the MCP server '{server}' is switched off for '{agent}' (agent settings on the team web page)")
    except SystemExit:
        raise
    except BaseException:
        return                  # preference layer: an internal error never blocks work


if __name__ == "__main__":
    main()
