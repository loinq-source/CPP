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
        route = "lead" if agent and pol["approver"] == "lead" else "user"
        if route == "user" and not permissions.page_is_open(b):
            return
        rid = permissions.create(b, tool, tool_input, agent or "lead", str(ev.get("session_id") or ""), route)
        decision = permissions.wait(b, rid, WAIT_SECONDS)
        if decision == "allow":
            out = {"behavior": "allow"}
        elif decision == "deny":
            out = {"behavior": "deny", "message": "The Boss refused this request on the team page.", "interrupt": False}
        else:
            return
        sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": out}}))
    except Exception:
        return      # never answer by accident: the terminal dialog stays the fallback


if __name__ == "__main__":
    main()
