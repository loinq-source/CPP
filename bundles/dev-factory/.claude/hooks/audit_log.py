#!/usr/bin/env python3
"""PostToolUse audit hook. Writes one JSON line per tool call to $AGENT_TEAM_LOG_DIR/tool-audit.jsonl.
Never records file contents, command arguments, or tool output; only tool name, actor, and a redacted target.
For agent-to-agent messages (SendMessage) and dispatches (Agent/Task) it also records "peer": the recipient's NAME only (a plain identifier; never the message), so the web page can draw who works with whom.
Non-blocking by design (logging is not enforcement)."""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    try:
        d = os.environ.get("AGENT_TEAM_LOG_DIR")
        if not d:
            return
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        ti = ev.get("tool_input") or {}
        target = None
        for k in ("file_path", "notebook_path", "path"):
            if isinstance(ti.get(k), str):
                target = os.path.basename(ti[k])  # basename only
                break
        if target is None and isinstance(ti.get("command"), str):
            parts = ti["command"].strip().split()
            target = parts[0] if parts else None  # argv[0] only, no arguments
        peer = None
        if ev.get("tool_name") == "SendMessage":
            peer = ti.get("to") or ti.get("recipient")
        elif ev.get("tool_name") in ("Agent", "Task"):
            peer = ti.get("subagent_type")
        if not (isinstance(peer, str) and re.fullmatch(r"[A-Za-z0-9_. -]{1,64}", peer)):
            peer = None
        rec = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tool": ev.get("tool_name"),
               "agent_id": ev.get("agent_id"), "agent_type": ev.get("agent_type"),
               "session_id": ev.get("session_id"), "target": target}
        if peer:
            rec["peer"] = peer
        p = Path(d)
        p.mkdir(parents=True, exist_ok=True)
        with open(p / "tool-audit.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        return  # never break the session because of logging


if __name__ == "__main__":
    main()
