"""Update/Repair/Uninstall/Open menus. They call the persistent Manager CLI (same logic, no second implementation)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def manager_dir(home: Path | None = None) -> Path:
    return (home or Path.home()) / ".claude" / "agent-team" / "manager"


def manager_cli(home: Path | None = None) -> Path:
    return manager_dir(home) / "bin" / ("agent-team.cmd" if sys.platform == "win32" else "agent-team")


def call(args: list[str], home: Path | None = None, out=print, S: dict | None = None) -> int:
    cli = manager_cli(home)
    if not cli.is_file():
        out((S or {}).get("mgr_run_setup", "Manager is not installed. Run Setup first."))
        return 1
    # stdin/stdout are inherited so the Manager can ask for confirmation itself.
    if sys.platform == "win32":
        return subprocess.call(["cmd.exe", "/c", str(cli), *args])
    return subprocess.call(["bash", str(cli), *args])


def refresh_manager(home: Path | None = None, out=print, S: dict | None = None) -> bool:
    """Bring the installed Manager up to the version in THIS package before it is asked to update, repair or remove anything.
    Without this an old Manager (installed long ago) runs the old logic: it refuses same-version updates and can leave sessions stuck.
    Files the user changed are kept. Quiet when the Manager is not installed. Returns True when it ran."""
    if not manager_cli(home).is_file():
        return False
    from CPP.manager.install import install_manager
    from CPP.manager.security import check_install_target
    from CPP.manager.utils import Journal, instance_lock, new_txid, recover_stale_journal
    paths = check_install_target(home or Path.home())
    recover_stale_journal(paths)
    txid = new_txid()
    with instance_lock(paths.lock_file, txid, "refresh-manager"):
        journal = Journal(paths.journal_file, txid, "refresh-manager")
        try:
            res = install_manager(paths, journal)
            journal.commit()
        except BaseException:
            journal.rollback(paths.root)
            raise
    if res.get("conflicts"):
        out((S or {}).get("mgr_kept_note", "(Manager files you changed were kept: {files})").format(files=res["conflicts"]))
    return True


def update(root: Path, **kw) -> int:
    refresh_manager(kw.get("home"), kw.get("out", print), kw.get("S"))
    return call(["update", "dev-factory", "--bundle", str(root / "bundles" / "dev-factory"),
                 "--lock", str(root / "bundle.lock.json"), *(["--allow-unsigned"] if kw.get("allow_unsigned") else [])],
                kw.get("home"), kw.get("out", print), kw.get("S"))


def repair(root: Path, **kw) -> int:
    refresh_manager(kw.get("home"), kw.get("out", print), kw.get("S"))
    return call(["repair", "dev-factory", "--bundle", str(root / "bundles" / "dev-factory"),
                 "--lock", str(root / "bundle.lock.json"), *(["--allow-unsigned"] if kw.get("allow_unsigned") else [])],
                kw.get("home"), kw.get("out", print), kw.get("S"))


def factory_state(home: Path | None = None) -> str | None:
    try:
        from CPP.manager.registry import Registry
        from CPP.manager.security import check_install_target
        inst = Registry(check_install_target(home or Path.home())).get()
        return inst["state"] if inst else None
    except Exception:
        return None


def open_factory(workspace: str | None, **kw) -> int:
    """Open the team. The Manager asks the one question (may this team access the whole computer? Enter = yes) when the team is not READY;
    nothing is asked here."""
    refresh_manager(kw.get("home"), kw.get("out", print), kw.get("S"))   # an old installed Manager would run old logic (e.g. refuse an older project copy)
    return call(["start", "dev-factory", *(["--workspace", workspace] if workspace else [])], kw.get("home"), kw.get("out", print), kw.get("S"))


def save_language(locale: str, home: Path | None = None, out=print, S=None) -> bool:
    """Store the chosen language with the installed team (Manager messages and the team's own language)."""
    try:
        from CPP.manager.cli import LANGS, set_locale
        ok = set_locale(home or Path.home(), locale)
    except Exception:
        ok = False
    if S:
        out(S["language_saved"].format(name=LANGS[locale]) if ok else S["language_not_installed"])
    return ok


def update_installer(out=print, inp=input, home: Path | None = None, S: dict | None = None) -> int:
    S = S or {}
    """Refresh the installed Manager (the persistent tool) from THIS package. Files the user modified are never overwritten."""
    from CPP.manager.install import install_manager
    from CPP.manager.security import check_install_target
    from CPP.manager.utils import Journal, instance_lock, new_txid, recover_stale_journal
    paths = check_install_target(home or Path.home())
    if not manager_cli(home).is_file():
        out(S.get("mgr_none", "Manager is not installed. Install the DEV Team first."))
        return 1
    out(S["mgr_refresh"].format(path=paths.manager) if "mgr_refresh" in S else "This refreshes the installed Manager (" + str(paths.manager) + ") with the version in this package.\n"
        "Files you changed yourself are kept. The DEV Team itself is not touched.")
    recover_stale_journal(paths)
    txid = new_txid()
    with instance_lock(paths.lock_file, txid, "update-installer"):
        journal = Journal(paths.journal_file, txid, "update-installer")
        try:
            res = install_manager(paths, journal)
            journal.commit()
        except BaseException:
            journal.rollback(paths.root)
            raise
    out(S.get("mgr_done", "Manager updated.") + ((S.get("mgr_kept", " Kept (modified/unowned): {files}").format(files=res["conflicts"])) if res["conflicts"] else ""))
    return 0


def remove_installer(root: Path, out=print, inp=input, home: Path | None = None, S: dict | None = None) -> int:
    S = S or {}
    """Delete this Setup folder only. The Manager and the installed DEV Team are NOT touched."""
    import shutil
    import subprocess
    root = root.resolve()
    h = (home or Path.home()).resolve()
    claude = h / ".claude"
    if root in (h, claude) or claude in root.parents or len(root.parts) <= 2 or not (root / "install.sh").is_file() \
            or not (root / "setup").is_dir():
        out(S.get("rm_refuse", "Refusing to remove {path}").format(path=root))
        return 1
    out(S.get("rm_info", "This will delete the installer folder:\n  {path}\nThe Manager and the installed DEV Team are NOT touched.").format(path=root))
    if inp(S.get("rm_ask", "Delete this installer folder? [y/N] ")).strip().lower() not in ("y", "yes", "c", "co", "có", "はい"):
        out(S.get("cancelled", "Cancelled."))
        return 1
    if sys.platform == "win32":   # a running folder cannot be deleted on Windows: a detached helper does it after we exit
        ps = f"Start-Sleep -Seconds 2; Remove-Item -LiteralPath '{str(root).replace(chr(39), chr(39) * 2)}' -Recurse -Force"
        subprocess.Popen(["powershell.exe", "-NoProfile", "-Command", ps], creationflags=0x00000008 | 0x00000200,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        out(S.get("rm_soon", "The installer folder will be removed in a moment. Close this window."))
    else:
        import os
        os.chdir(h)
        shutil.rmtree(root)
        out(S.get("rm_done", "Installer folder removed."))
    return 0


def ensure_claude_folder(S: dict, out=print, home: Path | None = None) -> bool:
    """Finds the user's .claude folder by itself (no window, no question): it is always <home>/.claude, because the Manager and the team are
    installed under it. Already there: it is used as it is. Not there yet (Claude Code never ran): the empty base folder is created.
    Refused, with the reason, when the target is unsafe (a symlink, CLAUDE_CONFIG_DIR pointing elsewhere, a file named .claude...)."""
    from CPP.manager.security import check_install_target
    from CPP.manager.utils import ManagerError
    mine = (home or Path.home()).resolve()
    claude = mine / ".claude"
    try:
        check_install_target(mine)
        if claude.is_dir():
            out(S["claude_found"].format(path=str(claude)))
        elif claude.exists():
            raise ManagerError("CLAUDE_DIR_NOT_DIR", f"{claude} exists and is not a folder")
        else:
            claude.mkdir()
            out(S["claude_created"].format(path=str(claude)))
    except (ManagerError, OSError) as e:
        out(S["claude_bad"].format(path=str(claude), reason=getattr(e, "message", None) or str(e)))
        return False
    return True
