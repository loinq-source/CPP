"""Uninstall the Factory using the ownership ledger only (R06 §19.3). Keeps data/ and backups/ by default."""
from __future__ import annotations

import copy
import os
import shutil
from pathlib import Path

from .install import InstallError, NeedConfirm
from .registry import Ledger, Registry
from .security import check_install_target, under
from .utils import (INSTANCE_ID, Journal, Paths, atomic_write_json, instance_lock, new_txid, now_iso,
                    pid_alive, read_json, sha256_file)


STALE_NO_PID_SECONDS = 600


def _session_is_stale(d: dict) -> bool:
    """A record still saying RUNNING although its window was closed (the Manager never got to write STOPPED).
    With a pid: stale when that process is gone. Older records without a pid: stale when they are over 10 minutes old.
    A record with neither a pid nor a time is treated as running (the safe side)."""
    from datetime import datetime, timezone
    if d.get("pid") is not None:
        return not pid_alive(d.get("pid"))
    try:
        at = datetime.fromisoformat(str(d.get("at")))
    except ValueError:
        return False
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - at).total_seconds() > STALE_NO_PID_SECONDS


def active_sessions(paths: Paths) -> list[str]:
    """Sessions that are really running. A leftover record of a closed window is marked STOPPED (stale) so it never blocks update/uninstall."""
    out = []
    sdir = paths.data / "sessions"
    if sdir.is_dir():
        for f in sorted(sdir.glob("*.json")):
            d = read_json(f, {})
            if d.get("state") in ("STARTING", "RUNNING", "STOPPING"):
                if _session_is_stale(d):
                    atomic_write_json(f, {**d, "state": "STOPPED", "stale": True, "stale_at": now_iso()})
                else:
                    out.append(f.stem)
    return out


def _rm_tree(path: Path, root: Path) -> bool:
    if path.is_symlink() or not path.exists():
        return False
    if not under(path, root):
        raise InstallError("OUTSIDE_ROOT", f"refusing to delete outside Factory root: {path}")
    shutil.rmtree(path)
    return True


def plan_uninstall(paths: Paths, purge: bool) -> dict:
    led = Ledger(paths.ledger).load()
    remove, conflicts, unknown = [], [], []
    for ver, ent in led["releases"].items():
        rdir = paths.releases / ver
        for rel, sha in ent["files"].items():
            f = rdir / rel
            if not f.exists():
                continue
            (remove if sha256_file(f) == sha else conflicts).append(f.relative_to(paths.team).as_posix())
        if rdir.is_dir():
            known = set(ent["files"])
            for p in rdir.rglob("*"):
                if p.is_file() and p.relative_to(rdir).as_posix() not in known:
                    unknown.append(p.relative_to(paths.team).as_posix())
    shortcuts = {s: ("remove" if Path(s).exists() and sha256_file(Path(s)) == h else "keep")
                 for s, h in led.get("shortcuts", {}).items() if Path(s).exists()}
    return {
        "action": "uninstall", "team": "DEV Team - Team Builder", "scope": "USER/GLOBAL",
        "install_root": str(paths.team), "version": (read_json(paths.active_json, {}) or {}).get("version"),
        "remove_files": len(remove), "conflicts_kept": conflicts, "unrecognized_kept": unknown,
        "owned_trees": led.get("owned_trees", []) + ["models"], "shortcuts": shortcuts,
        "data_and_backups": "DELETE (purge)" if purge else "KEEP",
        "keeps": ["~/.claude settings/CLAUDE.md/agents/skills", "Manager + adapter", "generated Teams"],
    }


def uninstall_factory(home, *, purge=False, confirm=None, confirm_purge=None, environ=None) -> dict:
    paths = check_install_target(home, environ)
    reg = Registry(paths)
    inst = reg.get()
    if not inst or inst["state"] == "NOT_INSTALLED":
        return {"status": "NOT_INSTALLED"}
    busy = active_sessions(paths)
    if busy:
        raise InstallError("SESSION_ACTIVE", f"stop running session(s) first: {busy}")
    preview = plan_uninstall(paths, purge)
    if confirm is None:
        raise NeedConfirm("CONFIRM_REQUIRED", "explicit confirmation required")
    if not confirm(preview):
        return {"status": "CANCELLED", "preview": preview}
    if purge:
        if confirm_purge is None:
            raise NeedConfirm("PURGE_CONFIRM_REQUIRED", "purge needs a separate confirmation")
        if not confirm_purge({"action": "purge", "delete": [str(paths.data), str(paths.backups)]}):
            return {"status": "CANCELLED", "preview": preview}

    txid = new_txid()
    snapshot = copy.deepcopy(inst)
    kept: list[str] = []
    removed = 0
    with instance_lock(paths.lock_file, txid, "uninstall"):
        journal = Journal(paths.journal_file, txid, "uninstall")
        reg.update("UNINSTALLING", "uninstall started")
        try:
            ledf = Ledger(paths.ledger)
            led = ledf.load()
            for ver, ent in list(led["releases"].items()):
                rdir = paths.releases / ver
                left = False
                for rel, sha in ent["files"].items():
                    f = rdir / rel
                    if not f.exists():
                        continue
                    if sha256_file(f) != sha:
                        kept.append(f.relative_to(paths.team).as_posix())
                        left = True
                        continue
                    f.unlink()
                    removed += 1
                if rdir.is_dir():
                    for d in sorted((p for p in rdir.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
                        if not any(d.iterdir()):
                            d.rmdir()
                    if not any(rdir.iterdir()):
                        rdir.rmdir()
                    else:
                        left = True
                if not left:
                    del led["releases"][ver]
            for t in led.get("owned_trees", []) + ["models"]:
                p = paths.team / t
                if _rm_tree(p, paths.team):
                    removed += 1
            led["owned_trees"] = []
            for s, h in list(led.get("shortcuts", {}).items()):
                sp = Path(s)
                if sp.exists() and sha256_file(sp) == h:
                    sp.unlink()
                    del led["shortcuts"][s]
                elif sp.exists():
                    kept.append(s)
                else:
                    del led["shortcuts"][s]
            if paths.active_json.exists():
                paths.active_json.unlink()
            for d in (paths.releases, paths.runtime, paths.profiles):
                if d.is_dir() and not any(d.iterdir()):
                    d.rmdir()
            if purge:
                for d in (paths.data, paths.backups):
                    _rm_tree(d, paths.team)
            if not led["releases"] and not kept:
                if paths.ledger.exists():
                    paths.ledger.unlink()
            else:
                ledf.save(led)
            retained = paths.data.exists() or paths.backups.exists()
            reg.update("NOT_INSTALLED", "uninstalled" + (" + purge" if purge else ""),
                       data_retained=bool(retained), active_release=None, version=inst.get("version"))
            journal.commit()
        except BaseException:
            journal.data["status"] = "failed"
            atomic_write_json(paths.journal_file, journal.data)
            reg.update("ERROR", "uninstall failed part-way; re-run uninstall or repair")
            raise
    return {"status": "NOT_INSTALLED", "removed_items": removed, "kept": kept,
            "data_retained": retained, "purged": purge}
