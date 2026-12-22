"""Rollback to the previous release (kept side by side). Preview + confirm; never touches data/."""
from __future__ import annotations

from .install import InstallError, NeedConfirm
from .registry import Ledger, Registry
from .security import check_install_target
from .uninstall import active_sessions
from .update import evaluate_release
from .utils import Journal, atomic_write_json, instance_lock, new_txid, read_json


def rollback_factory(home, *, confirm=None, checks=None, locale="vi", environ=None) -> dict:
    paths = check_install_target(home, environ)
    reg = Registry(paths)
    inst = reg.get()
    active = read_json(paths.active_json)
    if not inst or inst["state"] not in ("READY", "CONFIG_REQUIRED", "ERROR") or not active:
        raise InstallError("NOT_ROLLBACKABLE", "no active release to roll back from")
    prev = active.get("previous")
    if not prev:
        raise InstallError("NO_PREVIOUS", "no previous release recorded")
    if active_sessions(paths):
        raise InstallError("SESSION_ACTIVE", "stop running sessions first")
    led = Ledger(paths.ledger).load()
    entry = led["releases"].get(prev["version"])
    if not entry or not (paths.releases / prev["version"]).is_dir():
        raise InstallError("PREVIOUS_MISSING", f"previous release {prev['version']} is not available")
    preview = {"action": "rollback", "from": active["version"], "to": prev["version"],
               "data": "unchanged (data/ and backups/ are not modified)"}
    if confirm is None:
        raise NeedConfirm("CONFIRM_REQUIRED", "explicit confirmation required")
    if not confirm(preview):
        return {"status": "CANCELLED", "preview": preview}
    txid = new_txid()
    with instance_lock(paths.lock_file, txid, "rollback"):
        journal = Journal(paths.journal_file, txid, "rollback")
        state, results = evaluate_release(paths, prev["version"], entry, locale, checks)
        atomic_write_json(paths.active_json, {
            "version": prev["version"], "release_key": entry["release_key"], "digest": entry["digest"],
            "previous": {"version": active["version"], "release_key": active["release_key"]}})
        reg.update(state, f"rolled back {active['version']} -> {prev['version']}", version=prev["version"],
                   active_release=entry["release_key"], checks=results)
        journal.commit()
    return {"status": state, "from": active["version"], "to": prev["version"]}
