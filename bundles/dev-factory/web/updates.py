"""Is there a newer team build or a newer installer? For the bell on the team page. Read-only; nothing is installed from here.

Team: the installer folder the Manager remembers holds a build (bundle.lock.json) whose digest differs from the installed release.
Installer: that folder is a git checkout that is behind its upstream (`git fetch` at most every 30 minutes, in the background, never
asking for a password; AGENT_TEAM_NO_UPDATE_CHECK=1 turns the network part off). Only versions and a count leave this module, never paths.
Each team sees only its own updates: both notices need the installer folder to ship a build of THIS team (bundle.lock.json lists its id); an update of
another team (the DEV Factory for the LPO team, say) is never announced on this team's page."""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

FETCH_EVERY = 1800
_lock = threading.Lock()
_fetched: dict[str, float] = {}


def _read(p: Path):
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _git(root: Path, *args: str, timeout: int = 25):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="echo", GCM_INTERACTIVE="never")
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _fetch_later(root: Path) -> None:
    key = str(root)
    with _lock:
        if time.time() - _fetched.get(key, 0) < FETCH_EVERY:
            return
        _fetched[key] = time.time()
    threading.Thread(target=lambda: _git(root, "fetch", "--quiet", timeout=60), daemon=True).start()


def _team_id() -> str:
    """This team's id, from manifest.json (one level above web/)."""
    try:
        return str(json.loads((Path(__file__).resolve().parents[1] / "manifest.json").read_text(encoding="utf-8")).get("id") or "")
    except (OSError, ValueError):
        return ""


def state(home: Path | None = None) -> dict:
    home = Path(home or Path.home())
    team_id = _team_id()
    team_dir = home / ".claude" / "agent-team" / "teams" / team_id
    active = _read(team_dir / "active.json")
    src = _read(team_dir / "data" / "config" / "setup-source.json").get("root")
    out = {"team": None, "installer": None, "t": int(time.time())}
    root = Path(src) if isinstance(src, str) and src else None
    if not root or not root.is_dir():
        return out
    lock = _read(root / "bundle.lock.json")
    newest = next((b for b in lock.get("bundles", []) if isinstance(b, dict) and b.get("id") == team_id), None)
    if not newest:
        return out          # this installer folder does not ship THIS team: its updates (and its git history) belong to another team, never shown here
    if newest and active.get("digest") and newest.get("digest") != active["digest"]:
        out["team"] = {"installed": str(active.get("version", "")), "available": str(newest.get("version", ""))}
    if (root / ".git").exists():
        if os.environ.get("AGENT_TEAM_NO_UPDATE_CHECK") != "1":
            _fetch_later(root)
        behind = _git(root, "rev-list", "--count", "HEAD..@{u}", timeout=10)
        if behind and behind.isdigit() and int(behind) > 0:
            out["installer"] = {"behind": int(behind)}
    return out
