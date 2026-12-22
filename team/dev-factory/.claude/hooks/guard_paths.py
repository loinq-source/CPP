#!/usr/bin/env python3
"""PreToolUse hook for Read/Write/Edit/MultiEdit/NotebookEdit/Glob/Grep.
Denies: paths outside the approved workspace, ~/.claude, credential dirs, secret-like names,
and searches (Grep/Glob) over directories that contain secret-like files.
Exit 2 = block (documented). Any internal error also exits 2."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import SECRET_NAME_RE, SENSITIVE_DIRS, agent_name, deny, guard_problem, dir_has_secret, in_allowed_place, inside, own_skill_file, path_problem, read_event, resolve, workspace  # noqa: E402

PATH_KEYS = ("file_path", "notebook_path", "path")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
# A glob that names secret files explicitly (Glob only lists names; content reads are blocked by the path check).
EXPLICIT_SECRET_PATTERN = re.compile(
    r"\.env|\.pem\b|\.key\b|\.p12\b|\.pfx\b|\.kdbx\b|id_rsa|id_ed25519|\.npmrc|\.pypirc", re.IGNORECASE)


def main():
    try:
        ev = read_event()
        ws = workspace()
        tool = ev.get("tool_name", "")
        ti = ev.get("tool_input") or {}
        if not isinstance(ti, dict):
            deny("malformed tool_input")
        for k in PATH_KEYS:
            v = ti.get(k)
            if isinstance(v, str):
                if tool == "Read" and k == "file_path" and own_skill_file(v, ws):
                    continue
                why = path_problem(v, ws, write=tool in WRITE_TOOLS) or guard_problem(v, ws, agent_name(ev))
                if why:
                    deny(f"{tool}: {why}")
        if tool in ("Glob", "Grep"):
            base = ti.get("path") or str(ws)
            bp = resolve(base, ws)
            for pat in (ti.get("pattern") if tool == "Glob" else None, ti.get("glob")):
                if isinstance(pat, str):
                    if ".." in re.split(r"[\\/]", pat) or re.match(r"^([\\/]|~|[A-Za-z]:)", pat):
                        deny(f"{tool}: pattern escapes the workspace")
                    if EXPLICIT_SECRET_PATTERN.search(pat) or any(d in pat.lower() for d in SENSITIVE_DIRS if not (in_allowed_place(bp, ws) and d == ".claude")):
                        deny(f"{tool}: pattern targets secret/credential files")
            if bp.is_dir() and tool == "Grep" and dir_has_secret(bp):
                deny("Grep: directory contains secret-like files; search specific files instead")
        sys.exit(0)
    except SystemExit:
        raise
    except BaseException as e:  # fail closed
        deny(f"internal hook error ({type(e).__name__}); failing closed")


if __name__ == "__main__":
    main()
