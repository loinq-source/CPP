#!/usr/bin/env python3
"""The build of a team: which files make the team itself (not its work), and their digests (stdlib only).

A team built by the team builder carries build-lock.json: {"id", "version", "built_at", "files": {path: sha256}, "digest"}. The update notice of that
team compares the build it runs with the newest build the Factory published (by default in ~/.claude/agent-team/teams/<id>), so each team is told
only about its own new builds. The team's work never counts as part of the build: the chat (.chat), results/, the product source (project/),
virtual environments, caches, backups, git data and the files the operating system drops in folders."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

LOCK = "build-lock.json"
SKIP_DIRS = {".chat", "results", "project", ".venv", "venv", "node_modules", "__pycache__", ".backups", ".git", ".pytest_cache"}
OS_JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}
MAX_FILES = 5000


def _skip(rel: Path) -> bool:
    return any(p in SKIP_DIRS for p in rel.parts[:-1]) or rel.parts[0] in SKIP_DIRS or rel.name in OS_JUNK or rel.name.startswith("._") \
        or rel.name == LOCK or rel.suffix == ".pyc"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()


def tree(folder: Path) -> dict:
    """path -> sha256 of every file of the team itself (no links followed, capped)."""
    folder = Path(folder)
    out = {}
    for dp, dns, fns in os.walk(folder, followlinks=False):
        rel_dir = Path(dp).relative_to(folder)
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not (Path(dp) / d).is_symlink())
        for n in sorted(fns):
            rel = rel_dir / n
            p = Path(dp) / n
            if _skip(rel) or p.is_symlink() or not p.is_file():
                continue
            out[rel.as_posix()] = sha256(p)
            if len(out) >= MAX_FILES:
                return out
    return out


def digest(files: dict) -> str:
    return hashlib.sha256("".join(f"{k} {files[k]}\n" for k in sorted(files)).encode()).hexdigest()


def write_lock(folder: Path, team_id: str, version: str, built_at: str) -> dict:
    files = tree(folder)
    lock = {"id": team_id, "version": version, "built_at": built_at, "files": files, "digest": digest(files)}
    (Path(folder) / LOCK).write_text(json.dumps(lock, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return lock


def read_lock(folder: Path) -> dict | None:
    try:
        d = json.loads((Path(folder) / LOCK).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("files"), dict) else None
    except (OSError, ValueError):
        return None


def build_of(folder: Path) -> dict:
    """{"version", "files", "digest"} of a folder: its build-lock.json when present, else computed from its files."""
    lock = read_lock(folder)
    if lock:
        return lock
    files = tree(folder)
    ver = ""
    try:
        ver = str(json.loads((Path(folder) / "version.json").read_text(encoding="utf-8")).get("version") or "")
    except (OSError, ValueError, AttributeError):
        pass
    return {"version": ver, "files": files, "digest": digest(files)}


def _newer(a: Path, b: Path) -> bool:
    try:
        return a.stat().st_mtime > b.stat().st_mtime + 1
    except OSError:
        return False


def changes(running: Path, source: Path) -> dict:
    """What an update from `source` would change in `running`: files to add, files to replace, files the new build no longer has.
    Only the files of the team itself are compared (see SKIP_DIRS), and only in one direction: a file counts when the published build is NEWER
    (its build-lock.json says it was built later, or, without locks, the file itself changed later). A team that was maintained in place after
    the last publish is never offered an older build."""
    running, source = Path(running), Path(source)
    new = build_of(source)
    cur = tree(running)
    old = read_lock(running)
    nl, ol = read_lock(source), old
    if nl and ol and nl.get("built_at") and ol.get("built_at"):
        if str(nl["built_at"]) <= str(ol["built_at"]):
            return {"add": [], "replace": [], "gone": [], "version": new.get("version", ""), "digest": new.get("digest", "")}
        newer = lambda k: True
    else:
        newer = lambda k: _newer(source / k, running / k)
    add = sorted(k for k in new["files"] if k not in cur)
    rep = sorted(k for k in new["files"] if k in cur and cur[k] != new["files"][k] and newer(k))
    gone = sorted(k for k in (old or {}).get("files", {}) if k not in new["files"] and k in cur) if nl and ol else []
    if not rep and not gone and add and not (nl and ol):
        add = [k for k in add if _newer(source / k, running)]      # without locks, a file the running team does not have counts only if it is recent
    return {"add": add, "replace": rep, "gone": gone, "version": new.get("version", ""), "digest": new.get("digest", "")}


if __name__ == "__main__":      # python3 web/team_build.py stamp <team folder>: publish a new build of that team (its notice compares with this)
    import sys
    from datetime import datetime, timezone
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "stamp" and (Path(a[1]) / "manifest.json").is_file():
        m = json.loads((Path(a[1]) / "manifest.json").read_text(encoding="utf-8"))
        lk = write_lock(Path(a[1]), str(m.get("id") or ""), str(m.get("version") or ""), datetime.now(timezone.utc).isoformat(timespec="seconds"))
        print(json.dumps({"id": lk["id"], "version": lk["version"], "built_at": lk["built_at"], "files": len(lk["files"])}))
        sys.exit(0)
    sys.exit("usage: team_build.py stamp <team folder with manifest.json>")
