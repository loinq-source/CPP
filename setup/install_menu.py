"""Setup DEV Team menu: preview -> Confirm/Back/Cancel -> transactional install via the Manager code."""
from __future__ import annotations

import json
import os
from pathlib import Path

from manager.install import InstallError, NeedConfirm, install_factory
from manager.utils import ManagerError


def run(root: Path, locale: str, S: dict, inp=input, out=print, home: Path | None = None) -> dict | None:
    home = home or Path.home()
    allow_unsigned = os.environ.get("AGENT_TEAM_ALLOW_UNSIGNED") == "1"
    if allow_unsigned:
        out(S["unsigned_warning"])

    def confirm(preview: dict) -> bool:
        out(S["setup_title"])
        out(json.dumps(preview, ensure_ascii=False, indent=2))
        while True:
            c = inp(S["confirm_prompt"]).strip().lower()
            if c in ("c", "confirm"):
                return True
            if c in ("b", "back", "x", "cancel"):
                return False
            out(S["invalid"])

    data_policy = None
    while True:
        try:
            r = install_factory(root / "bundles" / "dev-factory", root / "bundle.lock.json", home,
                                allow_unsigned=allow_unsigned, confirm=confirm, locale=locale,
                                data_policy=data_policy, allow_network=False, log=lambda m: out(f"  … {m}"))
        except NeedConfirm as e:
            if e.code == "DATA_RETAINED":
                c = inp(S["data_retained_prompt"]).strip().lower()
                if c in ("r", "reuse"):
                    data_policy = "reuse"
                    continue
                if c in ("s", "separate"):
                    data_policy = "separate"
                    continue
                out(S["cancelled"])
                return None
            out(f"{e.code}: {e.message}")
            return None
        except ManagerError as e:
            out(f"{S['error']}: {e.code} — {e.message}")
            return None
        break
    try:   # let the Manage shortcut find this Setup folder later (Update/Repair); only a path is stored
        from manager.install import remember_setup_source
        from manager.security import check_install_target
        remember_setup_source(check_install_target(home), root)
    except Exception:
        pass
    if r["status"] == "ALREADY_INSTALLED":
        out(S["already_installed"].format(version=r["version"], state=r["state"]))
    out(f"{S['result']}: {r['status']}")
    for c in r.get("checks", []):
        if c["status"] != "PASSED":
            out(f"  - {c['id']}: {c['status']} ({c['evidence']})")
    for w in r.get("warnings", []):
        out(f"  ! {w}")
    from manager.install import desktop_folder
    desk = desktop_folder(home or Path.home())
    made = [p for p in (r.get("preview", {}) or {}).get("shortcuts", []) if Path(p).is_file()] or \
        [str(p) for n in ("RunTeamDevFactory", "ManageDevFactory", "VersionDevFactory")
         for p in desk.glob(n + ".*") if p.is_file()]
    if made:
        out(S["shortcuts_made"] + "\n" + "\n".join(f"  - {Path(p).name}" for p in made))
    return r
