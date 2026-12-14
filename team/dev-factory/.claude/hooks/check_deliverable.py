#!/usr/bin/env python3
"""Quality gate. Runs on TaskCompleted and TeammateIdle (exit 2 sends the reason back to the teammate, which keeps working).

A teammate that stops must leave `results/<teammate>.md` with a `## Evidence` and a `## Not done` section, so no
claim is left without a source and nothing unfinished is hidden. After MAX_RETURNS the work is let through so a run
never hangs. This is a quality gate, not a security control: on any uncertainty it lets the work through (exit 0).
Fields used: teammate_name / agent_type / agent_id (TaskCompleted documents teammate_name; TeammateIdle's payload is
not documented -> unknown name means no check).
"""
import json
import os
import re
import sys
from pathlib import Path

def _roles() -> tuple:
    """The members of this team: manifest.json agents[] (the single source), so a generated team needs no edit here."""
    try:
        m = json.loads((Path(__file__).resolve().parents[2] / "manifest.json").read_text(encoding="utf-8"))
        ids = tuple(a["id"] for a in m.get("agents", []) if isinstance(a, dict) and isinstance(a.get("id"), str))
        if ids:
            return ids
    except Exception:
        pass
    return ()


ROLES = _roles()
MAX_RETURNS = 3


def close_grants(name: str, why: str) -> None:
    """The task is over (or the teammate stopped): close the capabilities the dispatcher opened for it, so it cannot keep acting."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
        import team_dispatch
        team_dispatch.close_cap(name, None, why)
    except Exception:
        pass


def main() -> None:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        name = next((ev[k] for k in ("teammate_name", "agent_type", "agent_id") if isinstance(ev.get(k), str) and ev[k] in ROLES), None)
        if not name:
            return
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
        report = root / "results" / f"{name}.md"
        problems = []
        if not report.is_file():
            problems.append(f"results/{name}.md is missing")
        else:
            text = report.read_text(encoding="utf-8")
            if not re.search(r"^## Evidence\b", text, re.M | re.I):
                problems.append("the report needs a '## Evidence' section (sources, logs, file names); write 'none yet' if there is none")
            if not re.search(r"^## Not done\b", text, re.M | re.I):
                problems.append("the report needs a '## Not done' section; write 'None' if nothing is left")
        counter = root / "results" / ".gate" / f"{name}.count"
        if not problems:
            if counter.exists():
                counter.unlink()
            close_grants(name, "task completed")
            return
        n = int(counter.read_text()) if counter.exists() else 0
        if n >= MAX_RETURNS:
            close_grants(name, "task ended (report weak)")
            return  # let it through; the lead sees the report is weak
        counter.parent.mkdir(parents=True, exist_ok=True)
        counter.write_text(str(n + 1))
        sys.stderr.write("Quality gate: " + "; ".join(problems) + f" (return {n + 1}/{MAX_RETURNS}).\n")
        sys.exit(2)
    except SystemExit:
        raise
    except Exception:
        return  # a broken gate must never block the team


if __name__ == "__main__":
    main()
