"""Shared helpers for team hooks. SECOND LAYER ONLY: hooks are not a security boundary
(Claude Code docs: use the permission system / OS sandbox for hard enforcement).
Contract: any internal error => exit 2 (fail closed), never silently allow."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

SECRET_NAME_RE = re.compile(
    r"(^\.env(\..*)?$|\.env$|\.pem$|\.key$|\.p12$|\.pfx$|\.kdbx$|^id_rsa$|^id_ed25519$|^\.npmrc$|^\.pypirc$)",
    re.IGNORECASE)
SENSITIVE_DIRS = {".ssh", ".aws", ".kube", ".gnupg", "keychains", ".claude"}


def deny(reason: str) -> None:
    sys.stderr.write(f"BLOCKED by dev-factory policy: {reason}\n")
    sys.exit(2)


def read_event() -> dict:
    try:
        ev = json.load(sys.stdin)
    except Exception:
        deny("hook could not parse the tool event (fail closed)")
    if not isinstance(ev, dict):
        deny("malformed tool event (fail closed)")
    return ev


def workspace() -> Path:
    ws = os.environ.get("AGENT_TEAM_WORKSPACE", "")
    if not ws:
        if "--plugin-mode" in sys.argv[1:]:
            # Installed as a Claude Code plugin: hooks load in EVERY session once enabled. Outside a Factory
            # session (no approved workspace exported by the launcher) they must not touch other work.
            sys.exit(0)
        deny("AGENT_TEAM_WORKSPACE is not set; refusing to run without an approved workspace")
    p = Path(os.path.realpath(ws))
    if not p.is_dir():
        deny("approved workspace does not exist")
    home = Path(os.path.realpath(Path.home()))
    if p == home or home not in p.parents:
        deny("workspace must be inside the user's home and not the home itself")
    return p


def norm(p: Path) -> str:
    return os.path.normcase(str(p))


def inside(child: Path, root: Path) -> bool:
    c, r = norm(child), norm(root)
    return c == r or c.startswith(r + os.sep)


def resolve(raw: str, ws: Path) -> Path:
    p = Path(os.path.expanduser(raw))
    if not p.is_absolute():
        p = ws / p
    return Path(os.path.realpath(p))


def path_problem(raw: str, ws: Path) -> str | None:
    """Return a human reason if the path must be denied, else None."""
    if not raw:
        return None
    p = resolve(raw, ws)
    if not inside(p, ws):
        return "path is outside the approved workspace"
    parts = {x.lower() for x in p.parts}
    if parts & SENSITIVE_DIRS:
        return "credential or ~/.claude directory"
    if SECRET_NAME_RE.search(p.name):
        return "secret-like file name"
    return None


def dir_has_secret(d: Path, cap: int = 20000) -> bool:
    n = 0
    for dp, dns, fns in os.walk(d, followlinks=False):
        dns[:] = [x for x in dns if x not in {".git", "node_modules", ".venv"}]
        for name in fns + dns:
            n += 1
            if n > cap:
                return True  # too large to prove clean => fail closed
            if SECRET_NAME_RE.search(name) or name.lower() in SENSITIVE_DIRS:
                return True
    return False
