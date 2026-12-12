"""AGENT TEAM SETUP menu. Never installs anything before an explicit Confirm."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from setup import install_menu, uninstall_menu, update_menu  # noqa: E402
from setup.language import choose_locale, load_strings  # noqa: E402


def main(inp=input, out=print, home: Path | None = None, install_only: bool = False) -> int:   # install_only: tests only
    locale = choose_locale(inp, out)
    S = load_strings(ROOT, locale)
    allow_unsigned = os.environ.get("AGENT_TEAM_ALLOW_UNSIGNED") == "1"
    if not allow_unsigned:
        # No signing trust root exists yet, so every bundle is unsigned: ask once, default No, nothing is bypassed silently.
        try:
            if inp(S["unsigned_consent_prompt"]).strip().lower() in ("y", "yes", "c", "có", "はい"):
                allow_unsigned = True
                os.environ["AGENT_TEAM_ALLOW_UNSIGNED"] = "1"
        except (EOFError, KeyboardInterrupt):
            out(S["bye"])
            return 130
    if install_only:   # install.sh / install.ps1: go straight to the install preview, no management menu
        r = install_menu.run(ROOT, locale, S, inp, out, home)
        return 0 if r is not None else 1
    if home is None and not install_only and os.environ.get("AGENT_TEAM_NO_DIALOG") != "1":
        if not update_menu.confirm_claude_folder(S, inp, out):
            out(S["cancelled"])
            return 1
    while True:
        out(S["menu"])
        try:
            c = inp("> ").strip()
        except (EOFError, KeyboardInterrupt):
            out(S["bye"])
            return 130
        if c == "0":
            out(S["bye"])
            return 0
        if c == "1":
            install_menu.run(ROOT, locale, S, inp, out, home)
        elif c == "2":
            update_menu.open_factory(None, home=home, out=out, inp=inp, S=S)
        elif c == "3":
            out(S["update_menu"])
            u = inp("> ").strip()
            if u == "1":
                update_menu.update(ROOT, home=home, out=out, allow_unsigned=allow_unsigned)
            elif u == "2":
                update_menu.update_installer(out, inp, home)
            elif u != "0":
                out(S["invalid"])
        elif c == "4":
            update_menu.repair(ROOT, home=home, out=out, allow_unsigned=allow_unsigned)
        elif c == "5":
            uninstall_menu.run(ROOT, S, inp, out, home)
        else:
            out(S["invalid"])


if __name__ == "__main__":
    try:
        sys.exit(main(install_only="--install" in sys.argv[1:]))
    except KeyboardInterrupt:
        print()
        sys.exit(130)
