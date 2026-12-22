"""Update, with staging + gates + rollback (R06 §19.2). Never hot-swaps a running release."""
from __future__ import annotations

import copy
import shutil
from pathlib import Path

from .bundle import verify_bundle
from .install import (InstallError, NeedConfirm, _mkdirs, commit_release, compile_profile, default_checks,
                      derive_state, prepare_runtime, release_key, write_hook_settings)
from .registry import Ledger, Registry
from .security import check_install_target
from .uninstall import active_sessions
from .utils import (Journal, atomic_write_json, instance_lock, new_txid, now_iso, read_json, recover_stale_journal)

RANK = {"ERROR": 1, "CONFIG_REQUIRED": 2, "READY": 3}


def _ver(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


def _refresh_same_version(bundle_root, lock_path, home, info, cur, confirm, allow_unsigned, checks, locale, allow_network, environ) -> dict:
    """The package has the SAME version number but different content (the version is kept at 1.0.0 on purpose): replace the team
    files by uninstall (keeps data/, backups/, generated Teams, user-modified files) + install with the data reused."""
    from .install import install_factory
    from .uninstall import uninstall_factory
    preview = {"action": "update", "from": cur, "to": info["version"], "note": "same version, different content: files are replaced, data is kept",
               "signature": info["signature"], "keeps": ["data/", "backups/", "generated Teams", "~/.claude config"]}
    if confirm is None:
        raise NeedConfirm("CONFIRM_REQUIRED", "explicit confirmation required")
    if not confirm(preview):
        return {"status": "CANCELLED", "preview": preview}
    uninstall_factory(home, purge=False, confirm=lambda p: True, confirm_purge=None, environ=environ)
    r = install_factory(bundle_root, lock_path, home, allow_unsigned=allow_unsigned, confirm=lambda p: True, data_policy="reuse",
                        checks=checks, locale=locale, environ=environ, allow_network=allow_network)
    return {"status": r.get("status"), "from": cur, "to": info["version"], "checks": r.get("checks", []), "refreshed": True}


def evaluate_release(paths, version: str, entry: dict, locale: str, checks=None) -> tuple[str, list]:
    rel_dir = paths.releases / version
    key = entry["release_key"]
    inv = read_json(paths.profiles / key / "inventory.json") or compile_profile(rel_dir, version, entry["digest"])
    ctx = {"paths": paths, "release_dir": rel_dir, "runtime_dir": paths.runtime / key, "inventory": inv,
           "locale": locale, "info": {"digest": entry["digest"]}}
    results = (checks or default_checks)(ctx)
    return derive_state(results), results


def update_factory(bundle_root, lock_path, home, *, confirm=None, allow_unsigned=False, checks=None,
                   locale="vi", allow_network=False, environ=None) -> dict:
    paths = check_install_target(home, environ)
    reg = Registry(paths)
    recover_stale_journal(paths)
    inst = reg.get()
    if not inst or inst["state"] not in ("READY", "CONFIG_REQUIRED"):
        raise InstallError("NOT_UPDATABLE", "Factory must be READY or CONFIG_REQUIRED to update")
    busy = active_sessions(paths)
    if busy:
        raise InstallError("SESSION_ACTIVE", f"stop or checkpoint running session(s) first: {busy}")
    info = verify_bundle(bundle_root, lock_path, allow_unsigned=allow_unsigned)
    cur = inst["version"]
    if _ver(info["version"]) < _ver(cur):
        raise InstallError("NOT_NEWER", f"target {info['version']} is older than installed {cur} (no downgrade)")
    if _ver(info["version"]) == _ver(cur):
        if (read_json(paths.active_json) or {}).get("digest") == info["digest"]:
            raise InstallError("NOT_NEWER", f"target {info['version']} is identical to the installed team (already up to date)")
        return _refresh_same_version(bundle_root, lock_path, home, info, cur, confirm, allow_unsigned, checks, locale, allow_network, environ)
    ledf = Ledger(paths.ledger)
    led = ledf.load()
    old_files = led["releases"][cur]["files"]
    new_files = info["files"]
    preview = {
        "action": "update", "from": cur, "to": info["version"], "install_root": str(paths.team),
        "added": sorted(set(new_files) - set(old_files)), "removed": sorted(set(old_files) - set(new_files)),
        "changed": sorted(k for k in new_files if k in old_files and new_files[k] != old_files[k]),
        "signature": info["signature"], "keeps": ["data/", "backups/", "generated Teams", "~/.claude config"],
    }
    if confirm is None:
        raise NeedConfirm("CONFIRM_REQUIRED", "explicit confirmation required")
    if not confirm(preview):
        return {"status": "CANCELLED", "preview": preview}

    txid = new_txid()
    snapshot = copy.deepcopy(inst)
    old_active = read_json(paths.active_json)
    led_before = copy.deepcopy(led)
    with instance_lock(paths.lock_file, txid, "update"):
        journal = Journal(paths.journal_file, txid, "update")
        reg.update("UPDATING", f"{cur} -> {info['version']}")
        try:
            bdir = paths.backups / f"pre-update-{cur}-{txid}"
            _mkdirs(journal, paths.root, bdir)
            if (paths.data / "config").is_dir():
                shutil.copytree(paths.data / "config", bdir / "config")
            rel_dir = commit_release(paths, journal, Path(bundle_root), info)
            key = release_key(info["version"], info["digest"])
            rdir = prepare_runtime(paths, journal, rel_dir, key, allow_network)
            inv = compile_profile(rel_dir, info["version"], info["digest"])
            _mkdirs(journal, paths.root, paths.profiles / key)
            atomic_write_json(paths.profiles / key / "inventory.json", inv)
            write_hook_settings(paths, rel_dir, key, rdir)
            ctx = {"paths": paths, "release_dir": rel_dir, "runtime_dir": rdir, "inventory": inv,
                   "locale": locale, "info": info}
            results = (checks or default_checks)(ctx)
            state = derive_state(results)
            if RANK[state] < RANK[inst["state"]]:
                raise InstallError("GATE_FAILED", f"new release would be {state}, worse than current {inst['state']}")
            led["releases"][info["version"]] = {"digest": info["digest"], "files": info["files"],
                                                "installed_at": now_iso(), "release_key": key}
            led["owned_trees"] = sorted(set(led.get("owned_trees", [])) | {f"runtime/{key}", f"profiles/{key}"})
            ledf.save(led)
            atomic_write_json(paths.active_json, {"version": info["version"], "release_key": key,
                                                  "digest": info["digest"],
                                                  "previous": {"version": cur, "release_key": old_active["release_key"]}})
            reg.update(state, f"updated to {info['version']}", version=info["version"], active_release=key,
                       previous_release=cur, checks=results)
            journal.commit()
        except BaseException:
            journal.rollback(paths.root)
            ledf.save(led_before)
            if old_active:
                atomic_write_json(paths.active_json, old_active)
            reg.restore(snapshot)
            raise
    return {"status": state, "from": cur, "to": info["version"], "checks": results}
