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


def team_id() -> str:
    """The id of the team this hook belongs to (manifest.json), for messages."""
    try:
        return str(json.loads((Path(__file__).resolve().parents[2] / "manifest.json").read_text(encoding="utf-8")).get("id") or "team")
    except Exception:
        return "team"


def deny(reason: str) -> None:
    sys.stderr.write(f"BLOCKED by {team_id()} policy: {reason}\n")
    sys.exit(2)


def read_event() -> dict:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        deny("hook could not parse the tool event (fail closed)")
    if not isinstance(ev, dict):
        deny("malformed tool event (fail closed)")
    return ev


def workspace() -> Path:
    ws = os.environ.get("AGENT_TEAM_WORKSPACE", "")
    if not ws:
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


def own_skill_file(raw: str, ws: Path) -> bool:
    """True only for <workspace>/.claude/skills/<name>/SKILL.md read in place: a regular file, no link anywhere on the way.
    The global /run-team skill sends the Lead to read its own process file; nothing else under .claude becomes readable."""
    try:
        p = resolve(raw, ws)
        rel = p.relative_to(ws.resolve())
        if len(rel.parts) != 4 or rel.parts[:2] != (".claude", "skills") or rel.parts[3] != "SKILL.md":
            return False
        walk = ws.resolve()
        for part in rel.parts:
            walk = walk / part
            if walk.is_symlink():
                return False
        return walk.is_file()
    except (ValueError, OSError):
        return False


def _open_paths_config() -> dict:
    try:
        return json.loads((Path(__file__).resolve().parents[2] / "config" / "allowed_paths.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def _home_dirs(items) -> list:
    """Folders of the user's home named in config/allowed_paths.json (resolved, links followed): never the home itself or a top folder of it."""
    out = []
    home = Path(os.path.realpath(Path.home()))
    for x in items or []:
        if isinstance(x, str) and x.strip():
            r = Path(os.path.realpath(os.path.expanduser(x)))
            if r != home and home in r.parents and r.parent != home:
                out.append(r)
    return out


def allowed_places(ws: Path) -> list:
    """The folders config/allowed_paths.json opens on top of the workspace (resolved, links followed): extra roots in the user's home and folders of the
    workspace's own .claude (skills). No file = none (the strict default: generated teams do not have it)."""
    try:
        c = _open_paths_config()
        out = _home_dirs(c.get("extra_roots"))
        for x in c.get("workspace_open") or []:
            if isinstance(x, str) and x.strip() and ".." not in Path(x).parts and not Path(x).is_absolute():
                out.append(Path(os.path.realpath(ws / x)))
        return out
    except Exception:
        return []


def closed_places() -> list:
    """Folders inside an opened root that stay shut (config/allowed_paths.json "closed"): the installer's launch and admin skills, skills that are not the team's."""
    try:
        return _home_dirs(_open_paths_config().get("closed"))
    except Exception:
        return []


def read_only_places() -> list:
    """Folders inside an opened root that may be read but never written (config/allowed_paths.json "read_only")."""
    try:
        return _home_dirs(_open_paths_config().get("read_only"))
    except Exception:
        return []


def in_read_only_place(p: Path) -> bool:
    return any(inside(p, r) for r in read_only_places())


def in_allowed_place(p: Path, ws: Path) -> bool:
    """Inside an opened folder, but never inside this team's own folder in an extra root (<root>/<team id>): the team does not rewrite its running copy;
    never inside a closed folder either."""
    own = team_id()
    if any(inside(p, c) for c in closed_places()):
        return False
    for r in allowed_places(ws):
        if inside(p, r) and not inside(p, r / own):
            return True
    return False


def path_problem(raw: str, ws: Path, write: bool = False) -> str | None:
    """Return a human reason if the path must be denied, else None. write=True: the tool changes the file (Write, Edit, ...)."""
    if not raw:
        return None
    p = resolve(raw, ws)
    if in_allowed_place(p, ws):
        if write and in_read_only_place(p):
            return "this folder is read-only for the team (config/allowed_paths.json read_only)"          # an opened folder (config/allowed_paths.json): only the secret-like names stay blocked
        return "secret-like file name" if SECRET_NAME_RE.search(p.name) else None
    if not inside(p, ws):
        return "path is outside the approved workspace"
    parts = {x.lower() for x in p.parts}
    bad = parts & SENSITIVE_DIRS
    if bad and inside(p, Path(os.path.realpath(ws / "results"))):      # the sources of the teams being built (results/jobs/<job>/.claude/agents, ...) are data, not this team's own .claude
        bad -= {".claude"}
    if bad:
        return "credential or ~/.claude directory"
    if SECRET_NAME_RE.search(p.name):
        return "secret-like file name"
    return None


def _glob_re(g: str):
    """A workspace-relative glob: `**` crosses folders, `*` and `?` stay inside one; a glob without a slash matches the file name anywhere."""
    g = g.strip().replace("\\", "/")
    while g.startswith("./"):
        g = g[2:]
    g = g.lstrip("/")
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif g.startswith("**", i):
            out += ".*"
            i += 2
        elif g[i] == "*":
            out += "[^/]*"
            i += 1
        elif g[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(g[i])
            i += 1
    return re.compile(("" if "/" in g else "(?:.*/)?") + out + "$", re.IGNORECASE)


def guard_globs(agent: str) -> list:
    """Deny globs of this team's config/guards.json for `agent` (its own list plus the "*" list). Absent or unreadable = none (the floor stays)."""
    try:
        g = json.loads((Path(__file__).resolve().parents[2] / "config" / "guards.json").read_text(encoding="utf-8"))
        roles = g.get("roles") or {}
        return [x for x in list(roles.get("*") or []) + list(roles.get(agent) or []) if isinstance(x, str) and x.strip()]
    except Exception:
        return []


def agent_name(ev: dict) -> str:
    for k in ("agent_type", "teammate_name"):
        v = ev.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def guard_problem(raw: str, ws: Path, agent: str) -> str | None:
    """A role guard (domain-specific dangerous files, config/guards.json) on top of path_problem: a human reason or None."""
    if not raw:
        return None
    globs = guard_globs(agent)
    if not globs:
        return None
    p = resolve(raw, ws)
    if not inside(p, ws):
        return None
    rel = p.relative_to(ws).as_posix()
    for g in globs:
        if _glob_re(g).match(rel):
            return f"blocked by the role guard '{g}' for {agent or 'the Lead'}"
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
