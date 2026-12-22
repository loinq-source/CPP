#!/usr/bin/env python3
"""PreToolUse hook for Agent / Task: a teammate is created with the model the dispatcher recorded for it (scripts/team_dispatch.py model ...).

Reading, scanning, lookups, summaries and formatting are pinned to the lowest model (haiku) by config/model-policy.json, but only the plan said so: the Lead could still
create such a teammate on a bigger model. When a model was recorded for the teammate and the call asks for another one, the call is refused with the model to use.
Nothing recorded, or `inherit` recorded, means no opinion. Not a security guard: any error lets the call through."""
import json
import os
import sys
from pathlib import Path

TIERS = ("haiku", "sonnet", "opus")


def main() -> None:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        if ev.get("tool_name") not in ("Agent", "Task"):
            return
        ti = ev.get("tool_input") or {}
        agent = ti.get("subagent_type") or ti.get("name")
        if not isinstance(agent, str):
            return
        chat = os.environ.get("AGENT_TEAM_CHAT_DIR") or str(Path(__file__).resolve().parents[2] / ".chat")
        rec = (json.loads((Path(chat) / "dispatch.json").read_text(encoding="utf-8")).get("models") or {}).get(agent)
        tier = rec.get("tier") if isinstance(rec, dict) else None
        if tier not in TIERS:
            return
        given = str(ti.get("model") or "").lower()
        if given != tier:
            sys.stderr.write(f"MODEL PLAN: the dispatcher recorded '{tier}' for {agent} ({rec.get('kind')}: {rec.get('task')}). Create it with model '{tier}'"
                             + (f" (you asked for '{given}')" if given else " (you gave none)") + ". To use another model, have the dispatcher record it first: python3 scripts/team_dispatch.py model ...\n")
            sys.exit(2)
    except SystemExit:
        raise
    except Exception:
        return


if __name__ == "__main__":
    main()
