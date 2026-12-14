#!/usr/bin/env python3
"""PreToolUse hook: per-teammate capability gate (the "hooks the dispatcher opens and closes").

A teammate may always read (Read/Grep/Glob) and write its own report (results/<role>.md) and memory notes (results/memory/inbox/).
Writing files (write), running commands (bash) and the web (web) are CLOSED until the Lead has approved and the dispatcher has opened them
for a task (scripts/team_dispatch.py). They close again when the task completes (check_deliverable.py) or when they expire.
The dispatcher itself may write results/ and run only scripts/team_dispatch.py and scripts/team_memory.py. The Lead (main session, no agent_type) is
never gated here, except that only the Lead may run `team_dispatch.py approve`, and only the Lead or the dispatcher may open/close/set models.

This is a least-privilege layer, not the secrecy control: the path/bash guards (P0) stay fail-closed on their own and cannot be opened.
Here an internal error lets the call through (like guard_config.py); an identified teammate with a closed capability is blocked (exit 2).
The gate needs the event to name the agent (agent_type / teammate_name). Verified for subagents; for interactive native teammate sessions the field is
NOT verified: an event without a name is treated as the Lead."""
import json
import os
import re
import sys
from pathlib import Path

CAP_OF = {"Write": "write", "Edit": "write", "MultiEdit": "write", "NotebookEdit": "write",
          "Bash": "bash", "PowerShell": "bash", "WebSearch": "web", "WebFetch": "web"}
READ_ONLY_CMDS = {"models", "suggest", "status", "report"}
LEAD_ONLY_CMDS = {"approve"}
SCRIPTS = re.compile(r"^\s*(?:python3?|py(?:\s+-3)?)\s+scripts[\\/](team_dispatch|team_memory|mcp_broker|staff_profiles)\.py\b(.*)$", re.S)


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


DISPATCHER = _who("kind", "dispatcher", "dispatcher")
STAFF = _who("duty", "staff", "staff-creator")
CURATOR = _who("duty", "mcp", "mcp-curator")


def team_root() -> Path:
    return Path(__file__).resolve().parents[2]


def known_agents() -> set:
    d = team_root() / ".claude" / "agents"
    return {f.stem for f in d.glob("*.md")} if d.is_dir() else set()


def chat_dir() -> Path:
    d = os.environ.get("AGENT_TEAM_CHAT_DIR")
    if d:
        return Path(d)
    ws = os.environ.get("AGENT_TEAM_WORKSPACE") or os.environ.get("CLAUDE_PROJECT_DIR") or "."
    return Path(ws) / ".chat"


def team_id() -> str:
    """The id of the team this hook belongs to (manifest.json), for messages."""
    try:
        return str(json.loads((Path(__file__).resolve().parents[2] / "manifest.json").read_text(encoding="utf-8")).get("id") or "team")
    except Exception:
        return "team"


def block(why: str) -> None:
    sys.stderr.write(f"BLOCKED by {team_id()} capability gate: {why}\n")
    sys.exit(2)


def agent_of(ev: dict, agents: set) -> str:
    for k in ("agent_type", "teammate_name"):
        v = ev.get(k)
        if isinstance(v, str) and v.strip() in agents:
            return v.strip()
    return ""


def own_paths_ok(agent: str, raw: str) -> bool:
    """Writes every teammate may always make: its own report and its memory notes."""
    p = raw.replace("\\", "/")
    ws = (os.environ.get("AGENT_TEAM_WORKSPACE") or "").replace("\\", "/").rstrip("/")
    if ws and p.lower().startswith(ws.lower() + "/"):
        p = p[len(ws) + 1:]
    p = p.lstrip("./")
    return p == f"results/{agent}.md" or (p.startswith("results/memory/inbox/") and ".." not in p.split("/"))


def main() -> None:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        if not isinstance(ev, dict):
            return
        tool = ev.get("tool_name", "")
        ti = ev.get("tool_input") or {}
        agents = known_agents()
        agent = agent_of(ev, agents)
        cmd = ti.get("command", "") if isinstance(ti, dict) and isinstance(ti.get("command"), str) else ""
        m = SCRIPTS.match(cmd) if tool in ("Bash", "PowerShell") else None
        if m and m.group(1) == "team_dispatch":
            sub = (m.group(2).split() or [""])[0]
            if sub in LEAD_ONLY_CMDS and agent:
                block("only the Lead can approve a capability; ask the Lead (the dispatcher opens it afterwards)")
            if sub not in READ_ONLY_CMDS and sub not in LEAD_ONLY_CMDS and agent and agent != DISPATCHER:
                block("only the dispatcher (or the Lead) sets models and opens or closes capabilities")
        if not agent:
            return                                  # the Lead: not gated here
        cap = CAP_OF.get(tool)
        if not cap:
            return
        if agent == DISPATCHER:
            if cap == "bash" and not (m and (m.group(1) == "team_dispatch" or m.group(1) == "team_memory")):
                block("the dispatcher may run only scripts/team_dispatch.py and scripts/team_memory.py")
            return
        if m and m.group(1) == "staff_profiles" and agent and agent != STAFF:
            block("only the staff-creator (or the Lead) edits staff profiles")
        if STAFF and agent == STAFF and cap == "bash":
            if re.search(r"[;&|`<>\n\r]|\$\(", cmd):
                block("no command chaining or redirection: one scripts/staff_profiles.py or scripts/team_memory.py command at a time")
            if m and m.group(1) in ("staff_profiles", "team_memory"):
                return                                  # its own tools; the script itself refuses configuration fields
            block("the staff-creator may run only scripts/staff_profiles.py and scripts/team_memory.py")
        if CURATOR and agent == CURATOR and cap == "bash":
            if m and m.group(1) in ("mcp_broker", "team_memory"):
                return                                  # its own tools; guard_mcp.py decides which broker subcommands
            block("the mcp-curator may run only scripts/mcp_broker.py and scripts/team_memory.py")
        if cap == "write" and isinstance(ti, dict):
            for k in ("file_path", "notebook_path", "path"):
                if isinstance(ti.get(k), str) and own_paths_ok(agent, ti[k]):
                    return
        sys.path.insert(0, str(team_root() / "scripts"))
        import team_dispatch                                          # noqa: E402
        if not team_dispatch.is_open(agent, cap, chat_dir()):
            block(f"the '{cap}' capability is closed for '{agent}'. Tell the Lead what you need and why; "
                  f"the Lead approves and the dispatcher opens it for this task (it closes again when the task completes).")
    except SystemExit:
        raise
    except BaseException:
        return


if __name__ == "__main__":
    main()
