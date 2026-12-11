"""Uninstall submenu. Factory removal and Setup removal are independent operations."""
from __future__ import annotations

import sys
from pathlib import Path

from .update_menu import call


def run(root: Path, S: dict, inp=input, out=print, home: Path | None = None) -> int:
    while True:
        out(S["uninstall_menu"])
        c = inp("> ").strip()
        if c == "0":
            return 0
        if c == "1":
            purge = inp(S["purge_prompt"]).strip().lower() == "purge"
            return call(["uninstall", "dev-factory", *(["--purge"] if purge else [])], home, out)
        if c == "2":
            out(S["remove_setup_hint"].format(path=str(root / "scripts" / ("remove_setup.ps1" if sys.platform == "win32" else "remove_setup.sh"))))
            return 0
        if c == "3":
            out(S["not_supported_yet"])
            continue
        out(S["invalid"])
