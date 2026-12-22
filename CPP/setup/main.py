"""AGENT TEAM SETUP menu. Never installs anything before an explicit Confirm."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from CPP.setup import install_menu, uninstall_menu
from CPP.setup import update_menu  # noqa: E402
from CPP.setup.language import choose_locale, load_strings  # noqa: E402


def main(inp=input, out=print, home: Path | None = None, install_only: bool = False) -> int:   # install_only: tests only
    from CPP.manager.cli import _utf8_console
    _utf8_console()          # a legacy Windows console code page must not crash Vietnamese/Japanese text
    locale = choose_locale(inp, out)
    S = load_strings(ROOT, locale)
    # No signing trust root exists yet, so bundles are unsigned by design. The user decided not to be asked: integrity is still
    # checked by file digests against bundle.lock.json, and the install preview shows "signature: UNSIGNED_ALLOWED".
    allow_unsigned = True
    os.environ["AGENT_TEAM_ALLOW_UNSIGNED"] = "1"
    update_menu.save_language(locale, home=home)        # the language chosen here is also the installed team's language (silent; no team yet = nothing stored)
    if install_only:   # install.sh / install.ps1: go straight to the install preview, no management menu
        r = install_menu.run(ROOT, locale, S, inp, out, home)
        return 0 if r is not None else 1
    if home is None and not install_only:        # a real run: find (or create) ~/.claude by itself, nothing to choose
        if not update_menu.ensure_claude_folder(S, out):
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
                update_menu.update(ROOT, home=home, out=out, allow_unsigned=allow_unsigned, S=S)
            elif u == "2":
                update_menu.update_installer(out, inp, home, S)
            elif u != "0":
                out(S["invalid"])
        elif c == "4":
            update_menu.repair(ROOT, home=home, out=out, allow_unsigned=allow_unsigned, S=S)
        elif c == "5":
            uninstall_menu.run(ROOT, S, inp, out, home)
        elif c == "6":
            locale = choose_locale(inp, out)        # the same choice as at the start; it is remembered for the Manager and the team
            S = load_strings(ROOT, locale)
            update_menu.save_language(locale, home=home, out=out, S=S)
        else:
            out(S["invalid"])


if __name__ == "__main__":
    try:
        sys.exit(main(install_only="--install" in sys.argv[1:]))
    except KeyboardInterrupt:
        print()
        sys.exit(130)
