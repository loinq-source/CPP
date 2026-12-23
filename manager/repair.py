"""Repair the pinned release: restore MISSING files only; modified files are conflicts and are kept."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from .bundle import verify_bundle
from .install import (InstallError, NeedConfirm, _mkdirs, compile_profile, default_checks, derive_state,
                      prepare_runtime, write_hook_settings)
from .registry import Ledger, Registry
from .security import check_install_target
from .utils import (Journal, atomic_write_json, instance_lock, new_txid, read_json, recover_stale_journal,
                    sha256_file)


def inspect_release(home, environ=None) -> dict:
    paths = check_install_target(home, environ)
    active = read_json(paths.active_json)
    if not active:
        raise InstallError("NOT_INSTALLED", "no active release")
    led = Ledger(paths.ledger).load()
    ent = led["releases"][active["version"]]
    rdir = paths.releases / active["version"]
    missing, modified = [], []
    for rel, sha in ent["files"].items():
        f = rdir / rel
        if not f.exists():
            missing.append(rel)
        elif sha256_file(f) != sha:
            modified.append(rel)
    return {"version": active["version"], "missing": missing, "modified": modified,
            "stale_lock": paths.lock_file.exists(), "runtime_missing": not (paths.runtime / ent["release_key"] / ".venv").exists()}


def repair_factory(home, bundle_root, lock_path, *, confirm=None, allow_unsigned=False, checks=None,
                   locale="vi", clear_stale_lock=False, allow_network=False, environ=None) -> dict:
    paths = check_install_target(home, environ)
    reg = Registry(paths)
    report = inspect_release(home, environ)
    if report["stale_lock"]:
        if not clear_stale_lock:
            return {"status": "STALE_LOCK", "report": report,
                    "hint": "a previous operation left a lock; re-run with explicit stale-lock confirmation"}
        paths.lock_file.unlink()
    recover_stale_journal(paths)
    if not (report["missing"] or report["runtime_missing"] or report["modified"]):
        from .install import refresh_claude_checks
        state = refresh_claude_checks(paths, locale)      # the files are intact; the Claude Code checks may have changed since the install
        return {"status": "HEALTHY", "report": report, **({"state": state} if state else {})}
    led = Ledger(paths.ledger).load()
    ent = led["releases"][report["version"]]
    info = verify_bundle(bundle_root, lock_path, allow_unsigned=allow_unsigned)
    if info["digest"] != ent["digest"]:
        raise InstallError("BUNDLE_MISMATCH", "repair bundle is not the pinned release; use update instead")
    preview = {"action": "repair", "restore": report["missing"], "runtime": report["runtime_missing"],
               "conflicts_kept": report["modified"]}
    if confirm is None:
        raise NeedConfirm("CONFIRM_REQUIRED", "explicit confirmation required")
    if not confirm(preview):
        return {"status": "CANCELLED", "preview": preview}
    txid = new_txid()
    rdir = paths.releases / report["version"]
    with instance_lock(paths.lock_file, txid, "repair"):
        journal = Journal(paths.journal_file, txid, "repair")
        try:
            for rel in report["missing"]:
                dst = rdir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(bundle_root) / rel, dst)
                if sha256_file(dst) != ent["files"][rel]:
                    dst.unlink()
                    raise InstallError("COPY_VERIFY", rel)
                if rel.endswith(".sh"):
                    os.chmod(dst, 0o755)
            runtime = prepare_runtime(paths, journal, rdir, ent["release_key"], allow_network)
            inv = compile_profile(rdir, report["version"], ent["digest"])
            _mkdirs(journal, paths.root, paths.profiles / ent["release_key"])
            atomic_write_json(paths.profiles / ent["release_key"] / "inventory.json", inv)
            write_hook_settings(paths, rdir, ent["release_key"], runtime)
            ctx = {"paths": paths, "release_dir": rdir, "runtime_dir": runtime, "inventory": inv,
                   "locale": locale, "info": info}
            results = (checks or default_checks)(ctx)
            state = derive_state(results)
            reg.update(state, "repair", checks=results)
            journal.commit()
        except BaseException:
            journal.data["status"] = "failed"
            atomic_write_json(paths.journal_file, journal.data)
            raise
    return {"status": state, "restored": report["missing"], "conflicts_kept": report["modified"]}
