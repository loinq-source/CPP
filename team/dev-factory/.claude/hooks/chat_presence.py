#!/usr/bin/env python3
"""Chat presence: the team talks in the group chat (the Boss asked for it). A teammate says in the chat when it takes a task and when it is done.

PostToolUse (teammates only): the first tool call of a task (since the teammate's last idle) while it has said nothing in the chat
-> a reminder in the teammate's context (additionalContext, never a block): acknowledge the task in one line with `say`.
TeammateIdle: the teammate worked since its last idle but said nothing in the chat after its last tool call -> exit 2 once
(Claude Code keeps the teammate working and gives it the reason): report the result in one line with `say`.
Each reminder is given at most once per task, so it can never loop. State: <chat dir>/presence/<role>.json (one file per teammate,
so teammates never write the same file). Not a security control: on any error it lets everything through (exit 0)."""
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAY = "mcp__chat__say"


def _roles() -> tuple:
    """The teammates of this team (manifest.json agents[]); the Lead is the main session and has no agent entry."""
    try:
        m = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        return tuple(a["id"] for a in m.get("agents", []) if isinstance(a, dict) and isinstance(a.get("id"), str) and a.get("id") != "lead")
    except Exception:
        return ()


def _member(name) -> str | None:
    """A teammate's name is its role id, sometimes with a suffix (backend-engineer-2): map it to the role id."""
    if not isinstance(name, str):
        return None
    roles = sorted(_roles(), key=len, reverse=True)
    for r in roles:
        if name == r or name.startswith(r + "-"):
            return r
    return None


def _state_file(member: str) -> Path:
    base = Path(os.environ.get("AGENT_TEAM_CHAT_DIR") or ROOT / ".chat") / "presence"
    return base / (member + ".json")


def _load(member: str) -> dict:
    try:
        return json.loads(_state_file(member).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(member: str, st: dict) -> None:
    f = _state_file(member)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(st), encoding="utf-8")
    os.replace(tmp, f)


ACK = ("Chat: you started this task without a word in the group chat. Before going on, tell the room in one short line with "
       "`say` (member = {m}) that you took it and what you will do, in the team language (for example \"Dạ em nhận phần ..., xong em báo ạ\"). "
       "When you need something from a colleague or the Lead, also say it in the chat (`to` = their id). This is a reminder, not a block: carry on after it.")
DONE = ("Chat: you worked on this task but did not tell the room the result. Before you stop, say it in one short line with `say` "
        "(member = {m}): done / not done, and where the detail is (results/...). Then you may stop. This is a reminder, not a block.")


def main() -> int:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
        name = ev.get("hook_event_name")
        now = time.time()
        if name == "PostToolUse":
            m = _member(ev.get("agent_type"))
            if not m:
                return 0                        # the Lead (main session) or an unknown actor: nothing to do
            st = _load(m)
            st.setdefault("start", 0)
            if ev.get("tool_name") == SAY:
                st["said"] = now
                _save(m, st)
                return 0
            st["worked"] = now
            out = None
            if st.get("said", -1) < st["start"] and not st.get("ack"):
                st["ack"] = True
                out = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": ACK.format(m=m)}}
            _save(m, st)
            if out:
                sys.stdout.write(json.dumps(out))
            return 0
        if name == "TeammateIdle":
            m = _member(ev.get("teammate_name") or ev.get("agent_type"))
            if not m:
                return 0
            st = _load(m)
            worked, said, start = st.get("worked", -1), st.get("said", -1), st.get("start", 0)
            if worked > max(said, start) and not st.get("done"):
                st["done"] = True
                _save(m, st)
                sys.stderr.write(DONE.format(m=m))
                return 2
            _save(m, {"start": now})          # idle: the next work is a new task (a new acknowledgement and a new report)
            return 0
        return 0
    except Exception:
        return 0


if __name__ == "__main__":
    sys.exit(main())
