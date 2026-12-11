"""Update/Repair/Uninstall/Open menus. They call the persistent Manager CLI (same logic, no second implementation)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def manager_dir(home: Path | None = None) -> Path:
    return (home or Path.home()) / ".claude" / "agent-team" / "manager"


def manager_cli(home: Path | None = None) -> Path:
    return manager_dir(home) / "bin" / ("agent-team.cmd" if sys.platform == "win32" else "agent-team")


def call(args: list[str], home: Path | None = None, out=print) -> int:
    cli = manager_cli(home)
    if not cli.is_file():
        out("Manager is not installed. Run Setup first.")
        return 1
    # stdin/stdout are inherited so the Manager can ask for confirmation itself.
    if sys.platform == "win32":
        return subprocess.call(["cmd.exe", "/c", str(cli), *args])
    return subprocess.call(["bash", str(cli), *args])


def update(root: Path, **kw) -> int:
    return call(["update", "dev-factory", "--bundle", str(root / "bundles" / "dev-factory"),
                 "--lock", str(root / "bundle.lock.json"), *(["--allow-unsigned"] if kw.get("allow_unsigned") else [])],
                kw.get("home"), kw.get("out", print))


def repair(root: Path, **kw) -> int:
    return call(["repair", "dev-factory", "--bundle", str(root / "bundles" / "dev-factory"),
                 "--lock", str(root / "bundle.lock.json"), *(["--allow-unsigned"] if kw.get("allow_unsigned") else [])],
                kw.get("home"), kw.get("out", print))


def factory_state(home: Path | None = None) -> str | None:
    try:
        from manager.registry import Registry
        from manager.security import check_install_target
        inst = Registry(check_install_target(home or Path.home())).get()
        return inst["state"] if inst else None
    except Exception:
        return None


def open_factory(workspace: str, **kw) -> int:
    out, inp, S = kw.get("out", print), kw.get("inp", input), kw.get("S")
    extra: list[str] = []
    state = factory_state(kw.get("home"))
    if state in ("CONFIG_REQUIRED", "BLOCKED") and S:
        # Not READY (strict isolation unverified): offer a clearly labelled trial run. State is never changed.
        out(S["trial_warning"])
        if inp(S["trial_prompt"]).strip().lower() not in ("y", "yes", "c", "có", "はい"):
            out(S["cancelled"])
            return 1
        extra = ["--trial-unverified"]
    return call(["start", "dev-factory", "--workspace", workspace, *extra], kw.get("home"), out)
