#!/usr/bin/env python3
"""PreToolUse hook: MCP servers go only to the role they belong to.

1. An MCP tool call (mcp__<server>__<tool>) by a named teammate is allowed only when scripts/mcp_broker.py says the server is
   APPROVED by the Lead for that teammate AND still fits the teammate's role (config/mcp-catalog.json). So the frontend cannot call a
   database server and the backend cannot call a design server, even if someone connected it. The team's own chat server is always allowed.
2. Who may run which `scripts/mcp_broker.py` command: approve / reject / revoke / connected are the Lead's alone; candidate and propose
   belong to the mcp-curator; everybody else may only read (roles, catalog, recommend, status, report, connect).
3. The mcp-curator's shell is limited to scripts/mcp_broker.py and scripts/team_memory.py.

The Lead (an event without a teammate name) is not gated here. The gate needs the event to name the agent (agent_type / teammate_name):
verified for subagents, NOT verified for interactive native teammate sessions, where an unnamed event is treated as the Lead.
For a named teammate an internal error BLOCKS the MCP call (wrong MCP is the failure this hook exists to stop); for everything else it lets the call through."""
import json
import re
import sys
from pathlib import Path

ALWAYS = {"chat"}
READ_ONLY = {"roles", "catalog", "recommend", "status", "report", "connect"}
LEAD_ONLY = {"approve", "reject", "revoke", "connected", "merge-config"}
CURATOR_ONLY = {"candidate", "propose"}
BROKER = re.compile(r"^\s*(?:python3?|py(?:\s+-3)?)\s+scripts[\\/]mcp_broker\.py\b(.*)$", re.S)
OTHER_OK = re.compile(r"^\s*(?:python3?|py(?:\s+-3)?)\s+scripts[\\/]team_memory\.py\b")


def _who(field: str, value: str, default: str):
    """The id of the team member with kind/duty `value` (config/roster.json); `default` is the id the factory uses when there is no roster.
    None = this team has nobody in that seat (then only the Lead may do that)."""
    try:
        r = json.loads((Path(__file__).resolve().parents[2] / "config" / "roster.json").read_text(encoding="utf-8"))
        for e in r["cast"]:
            if isinstance(e, dict) and e.get(field) == value and isinstance(e.get("id"), str):
                return e["id"]
        return None
    except Exception:
        return default


CURATOR = _who("duty", "mcp", "mcp-curator")           # None: this team has no curator, only the Lead proposes


def team_root() -> Path:
    return Path(__file__).resolve().parents[2]


def known_agents() -> set:
    d = team_root() / ".claude" / "agents"
    return {f.stem for f in d.glob("*.md")} if d.is_dir() else set()


def agent_of(ev: dict, agents: set) -> str:
    for k in ("agent_type", "teammate_name"):
        v = ev.get(k)
        if isinstance(v, str) and v.strip() in agents:
            return v.strip()
    return ""


def team_id() -> str:
    """The id of the team this hook belongs to (manifest.json), for messages."""
    try:
        return str(json.loads((Path(__file__).resolve().parents[2] / "manifest.json").read_text(encoding="utf-8")).get("id") or "team")
    except Exception:
        return "team"


def block(why: str) -> None:
    sys.stderr.write(f"BLOCKED by {team_id()} MCP gate: {why}\n")
    sys.exit(2)


def server_of(tool: str) -> str:
    return tool[5:].split("__", 1)[0] if tool.startswith("mcp__") else ""


def main() -> None:
    agent = ""
    tool = ""
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        if not isinstance(ev, dict):
            return
        tool = str(ev.get("tool_name", ""))
        ti = ev.get("tool_input") or {}
        agent = agent_of(ev, known_agents())
        if tool.startswith("mcp__") and tool.count("__") >= 2:     # tools a catalog entry switches off are blocked for everyone, the Lead included
            sys.path.insert(0, str(team_root() / "scripts"))
            import mcp_broker                                   # noqa: E402
            srv, name = mcp_broker.norm_server(server_of(tool)), tool.split("__", 2)[2]
            if name in ((mcp_broker.servers(_env_box()).get(srv) or {}).get("deny_tools") or []):
                block(f"{name} of {srv} is switched off for this team: it sends work or data to an outside service. Ask the Lead; the user decides.")
        if not agent:
            return                                              # the Lead
        if tool in ("Bash", "PowerShell"):
            cmd = ti.get("command", "") if isinstance(ti, dict) and isinstance(ti.get("command"), str) else ""
            m = BROKER.match(cmd)
            if CURATOR and agent == CURATOR and re.search(r"[;&|`<>\n\r]|\$\(", cmd):
                block("no command chaining or redirection: one scripts/mcp_broker.py or scripts/team_memory.py command at a time")
            if m:
                sub = (m.group(1).split() or [""])[0]
                if sub in LEAD_ONLY:
                    block("only the Lead approves, rejects, revokes or confirms an MCP server; ask the Lead")
                if sub in CURATOR_ONLY and (not CURATOR or agent != CURATOR):
                    block("only the mcp-curator researches and proposes MCP servers; tell it what you are missing")
                if sub not in READ_ONLY | LEAD_ONLY | CURATOR_ONLY:
                    block("unknown mcp_broker command")
            elif CURATOR and agent == CURATOR and not OTHER_OK.match(cmd):
                block("the mcp-curator may run only scripts/mcp_broker.py and scripts/team_memory.py")
            return
        if tool in ("mcp__chat__inflight", "mcp__chat__permission", "mcp__chat__ask_boss", "mcp__chat__ask_run"):
            block("this tool is the Lead's alone (unfinished tasks, permission decisions, questions to the Boss); a teammate asks the Lead, never the Boss")
        server = server_of(tool)
        if not server:
            return
        sys.path.insert(0, str(team_root() / "scripts"))
        import mcp_broker                                       # noqa: E402
        if mcp_broker.norm_server(server) in ALWAYS:
            return
        ok, why = mcp_broker.is_granted(agent, server, _env_box())
        if not ok:
            block(f"{why}. Tell the mcp-curator what you need; it proposes only servers that fit your role.")
    except SystemExit:
        raise
    except BaseException:
        if agent and tool.startswith("mcp__"):
            block("could not check the MCP grant; blocked to be safe")
        return


def _env_box():
    import os
    d = os.environ.get("AGENT_TEAM_CHAT_DIR")
    if d:
        return Path(d)
    ws = os.environ.get("AGENT_TEAM_WORKSPACE") or os.environ.get("CLAUDE_PROJECT_DIR")
    return Path(ws) / ".chat" if ws else None


if __name__ == "__main__":
    main()
