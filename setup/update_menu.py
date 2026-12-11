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


def open_factory(workspace: str, **kw) -> int:
    return call(["start", "dev-factory", "--workspace", workspace], kw.get("home"), kw.get("out", print))
