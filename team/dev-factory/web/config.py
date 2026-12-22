#!/usr/bin/env python3
"""Per-agent settings: which Skills and MCP servers each agent may use. Stdlib only.

Where it is stored: <chat dir>/config.json (the workspace .chat folder), NEVER inside the release (.claude/ is the team itself).
What it holds: only what the user switched OFF (default = everything the agent owns is on):
  {"skills": {"<agent>": ["<skill>", ...]}, "mcp_agents": {"<agent>": ["<server>", ...]}, "mcp_off": ["<server>", ...]}
How it is enforced: the PreToolUse hook .claude/hooks/guard_config.py reads this file on every Skill / mcp__ tool call, so a switch
takes effect on the next call, no restart. A switch can only turn things OFF: a Skill outside an agent's own role cannot be turned
ON here (R06: teammates only use their role's Skills). The `chat` MCP server of the Lead and `run-team` stay on (the team cannot work without them).
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEAD = "lead"
LOCKED_SKILLS = {"run-team"}          # the Lead's own process
LOCKED_MCP = {"chat"}                 # the Lead listens to the user through it


def _fm(text: str) -> dict:
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    out: dict = {}
    for line in (m.group(1).splitlines() if m else []):
        k, _, v = line.partition(":")
        if _:
            out[k.strip()] = v.strip()
    return out


def skills_of_agent(root: Path, agent: str) -> list[str]:
    f = root / ".claude" / "agents" / f"{agent}.md"
    if not f.is_file():
        return []
    return [s.strip() for s in _fm(f.read_text(encoding="utf-8")).get("skills", "").split(",") if s.strip()]


def all_skills(root: Path) -> list[str]:
    d = root / ".claude" / "skills"
    return sorted(p.parent.name for p in d.glob("*/SKILL.md")) if d.is_dir() else []


def teammates(root: Path) -> list[str]:
    d = root / ".claude" / "agents"
    return sorted(p.stem for p in d.glob("*.md")) if d.is_dir() else []


def mcp_servers(chat_dir: Path) -> list[str]:
    """Servers configured for THIS session: the generated <chat dir>/mcp.json (only names are read, never commands or env values)."""
    f = chat_dir / "mcp.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        names = sorted(k for k in (d.get("mcpServers") or {}) if isinstance(k, str))
    except (OSError, ValueError, AttributeError):
        names = []
    return names or ["chat"]


def loaded_servers(chat_dir: Path, fallback=None) -> set[str]:
    """Servers the Lead's Claude Code session LOADED at its latest start: run-team.sh copies mcp.json to mcp.loaded.json each time it starts Claude Code (also after
    the page's Restart team). The page's server keeps running across those restarts, so this is read again at every request."""
    try:
        d = json.loads((chat_dir / "mcp.loaded.json").read_text(encoding="utf-8"))
        return {k for k in (d.get("mcpServers") or {}) if isinstance(k, str)} | {"chat"}
    except (OSError, ValueError, AttributeError):
        return set(fallback or ())


def load(chat_dir: Path) -> dict:
    try:
        d = json.loads((chat_dir / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    def lists(v):
        return {k: [x for x in xs if isinstance(x, str)] for k, xs in v.items() if isinstance(k, str) and isinstance(xs, list)} if isinstance(v, dict) else {}
    return {"skills": lists(d.get("skills")), "mcp_agents": lists(d.get("mcp_agents")),
            "mcp_off": [x for x in d.get("mcp_off", []) if isinstance(x, str)] if isinstance(d.get("mcp_off"), list) else []}


def _save(chat_dir: Path, cfg: dict) -> None:
    chat_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=chat_dir, prefix=".config-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, chat_dir / "config.json")
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def servers_of_agent(root: Path, chat_dir: Path, agent: str, servers: list[str]) -> list[str]:
    """The MCP servers one agent can switch: the Lead sees all; a teammate only `chat` and the servers the broker granted to its role
    (a design server never shows up for the backend, a database server never for the frontend)."""
    if agent == LEAD:
        return servers
    try:
        import mcp_broker
        return [m for m in servers if m in LOCKED_MCP or mcp_broker.is_granted(agent, m, chat_dir, root)[0]]
    except Exception:
        return [m for m in servers if m in LOCKED_MCP]       # cannot tell: show nothing extra


def inventory(root: Path, chat_dir: Path) -> dict:
    cfg = load(chat_dir)
    servers = mcp_servers(chat_dir)
    agents = []
    for a in [LEAD] + teammates(root):
        own = all_skills(root) if a == LEAD else skills_of_agent(root, a)
        off_s, off_m = set(cfg["skills"].get(a, [])), set(cfg["mcp_agents"].get(a, []))
        agents.append({
            "id": a, "kind": "lead" if a == LEAD else "teammate",
            "skills": [{"name": s, "enabled": s not in off_s, "locked": a == LEAD and s in LOCKED_SKILLS} for s in own],
            "mcp": [{"server": m, "enabled": m not in off_m and m not in cfg["mcp_off"],
                     "locked": a == LEAD and m in LOCKED_MCP} for m in servers_of_agent(root, chat_dir, a, servers)]})
    return {"agents": agents,
            "mcp": [{"server": m, "configured": True, "enabled": m not in cfg["mcp_off"], "locked": m in LOCKED_MCP} for m in servers],
            "enforced_by": "hook guard_config.py (next tool call)"}


class ConfigError(ValueError):
    pass


def _toggle(lst: list, name: str, enabled: bool) -> list:
    s = set(lst)
    (s.discard if enabled else s.add)(name)
    return sorted(s)


def apply(root: Path, chat_dir: Path, req: dict) -> dict:
    """req: {"kind": "skill", "agent", "skill", "enabled"} | {"kind": "mcp", "agent", "server", "enabled"} | {"kind": "mcp_global", "server", "enabled"}.
    Unknown agent/skill/server, a locked item, or a Skill outside the agent's own role are refused (ConfigError)."""
    if not isinstance(req, dict) or not isinstance(req.get("enabled"), bool):
        raise ConfigError("enabled must be true or false")
    kind, enabled = req.get("kind"), req["enabled"]
    cfg = load(chat_dir)
    inv = inventory(root, chat_dir)
    if kind == "skill":
        agent, skill = req.get("agent"), req.get("skill")
        a = next((x for x in inv["agents"] if x["id"] == agent), None)
        s = next((x for x in (a["skills"] if a else []) if x["name"] == skill), None)
        if not s:
            raise ConfigError("unknown agent or skill, or the Skill is outside this agent's role")
        if s["locked"]:
            raise ConfigError("this Skill is required and cannot be turned off")
        cfg["skills"][agent] = _toggle(cfg["skills"].get(agent, []), skill, enabled)
    elif kind == "mcp":
        agent, server = req.get("agent"), req.get("server")
        a = next((x for x in inv["agents"] if x["id"] == agent), None)
        m = next((x for x in (a["mcp"] if a else []) if x["server"] == server), None)
        if not m:
            raise ConfigError("unknown agent or MCP server")
        if m["locked"]:
            raise ConfigError("this MCP server is required by this agent and cannot be turned off")
        cfg["mcp_agents"][agent] = _toggle(cfg["mcp_agents"].get(agent, []), server, enabled)
    elif kind == "mcp_global":
        server = req.get("server")
        if server not in mcp_servers(chat_dir):
            raise ConfigError("unknown MCP server")
        if server in LOCKED_MCP:
            raise ConfigError("this MCP server is required and cannot be turned off")
        cfg["mcp_off"] = _toggle(cfg["mcp_off"], server, enabled)
    else:
        raise ConfigError("unknown kind")
    cfg = {"skills": {k: v for k, v in cfg["skills"].items() if v}, "mcp_agents": {k: v for k, v in cfg["mcp_agents"].items() if v},
           "mcp_off": cfg["mcp_off"]}
    _save(chat_dir, cfg)
    return inventory(root, chat_dir)
