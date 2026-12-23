#!/usr/bin/env python3
"""PermissionRequest hook: shows the permission dialog of a team session on the chat page too, and uses the user's click there as the answer.

When Claude Code is about to ask "allow this?" in the terminal, this hook files the request (tool, who asks, a short masked summary: never file contents) in
<chat dir>/permissions/ and waits for the user to press Allow or Deny on the page (web/permissions.py). It only waits while the page is open; otherwise, or when
nobody answers in time, it prints nothing and the terminal dialog appears exactly as before.

What this hook can never do: lift a block. The guards (PreToolUse hooks and the deny rules of team.settings.json) run before a permission is asked, and a
request that reaches this hook is one the rules left to the user. Any error here ends the hook silently (the terminal dialog is the fallback); an answer is
only ever the user's own click."""
import json
import os
import sys
from pathlib import Path

WAIT_SECONDS = 110.0      # keep below the hook timeout in team.settings.json


def main() -> None:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        if not isinstance(ev, dict):
            return
        chat_dir = os.environ.get("AGENT_TEAM_CHAT_DIR")
        if not chat_dir:
            return
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "web"))
        import permissions
        b = Path(chat_dir)
        agent = (ev.get("agent_type") or "").strip()
        tool, tool_input = ev.get("tool_name") or "tool", ev.get("tool_input")
        pol = permissions.policy(b)
        if not agent and pol["lead_full"] and permissions.lead_own(b, tool, tool_input) == "allow":
            sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}))      # the Boss gave the Lead full permission
            return
        route = "lead" if agent else "user"      # the Boss approves only the Lead: a teammate's question always goes to the Lead
        if route == "user" and not permissions.page_is_open(b):
            return
        rid = permissions.create(b, tool, tool_input, agent or "lead", str(ev.get("session_id") or ""), route)
        decision = permissions.wait(b, rid, WAIT_SECONDS)
        if decision == "allow":
            out = {"behavior": "allow"}
        elif decision == "deny":
            by = (permissions.answer_record(b, rid) or {}).get("by")
            reason = " ".join(str((permissions.answer_record(b, rid) or {}).get("reason") or "").split())[:300]
            msg = (f"The Lead refused this request: {reason} Do not retry it or a detour; use the way the Lead named, or ask the Lead." if by == "lead" else
                   "The Boss said No on the team page. Do not retry the same thing or a detour: think of another way inside the rules and the task, and carry on; "
                   "only if there is none, ask the Boss one short question with ask_boss.")
            out = {"behavior": "deny", "message": msg, "interrupt": False}
        else:
            return
        sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": out}}))
    except Exception:
        return      # never answer by accident: the terminal dialog stays the fallback


if __name__ == "__main__":
    main()
