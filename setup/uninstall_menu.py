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
            from .update_menu import factory_state, refresh_manager
            if factory_state(home) in (None, "NOT_INSTALLED"):
                out(S.get("uninstall_none", "DEV Team is not installed, nothing to remove."))
                continue
            refresh_manager(home, out, S)          # the installed Manager may be old: use the logic of this package
            yes = ("y", "yes", "c", "co", "có", "はい")
            if inp(S["uninstall_ask"]).strip().lower() not in yes:
                out(S["uninstall_cancel"])
                return 1
            purge = inp(S["purge_prompt"]).strip().lower() in yes
            return call(["uninstall", "dev-factory", "--yes", *(["--purge"] if purge else [])], home, out, S)
        if c == "2":
            from .update_menu import remove_installer
            return remove_installer(root, out, inp, home, S)
        out(S["invalid"])
