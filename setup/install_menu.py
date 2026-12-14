"""Setup DEV Team menu: preview -> Confirm/Back/Cancel -> transactional install via the Manager code."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from manager.install import InstallError, NeedConfirm, install_factory
from manager.utils import ManagerError


def run(root: Path, locale: str, S: dict, inp=input, out=print, home: Path | None = None) -> dict | None:
    real_home = home is None      # a real run (not a test with a temporary home): the voice step may start a program
    home = home or Path.home()
    allow_unsigned = True      # no signing step (decided by the user); digests are still verified

    def confirm(preview: dict) -> bool:
        out(S["setup_title"])
        out(json.dumps(preview, ensure_ascii=False, indent=2))
        return True            # no question here: the single consent is asked when the team starts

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
        [str(p) for n in ("RunTeam",)
         for p in desk.glob(n + ".*") if p.is_file()]
    if made:
        out(S["shortcuts_made"] + "\n" + "\n".join(f"  - {Path(p).name}" for p in made))
    if r["status"] in ("READY", "CONFIG_REQUIRED", "ALREADY_INSTALLED") and real_home and os.environ.get("AGENT_TEAM_SKIP_VOICE") != "1":
        voice_step(root, locale, S, out, home)
    return r


def voice_step(root: Path, locale: str, S: dict, out=print, home: Path | None = None) -> bool:
    """After the team is installed: set up its voice for the chosen language by running the team's own `run-team.sh voice-vi|voice-ja`.
    vi and en use the local VieNeu-TTS (it lists what it downloads and asks once); ja checks the VOICEVOX you run. Optional: a voice that is
    not set up never fails the install, and the one command to do it later is printed. Returns True when the voice is registered."""
    from manager.install import refresh_voice_check, voice_check
    from manager.security import check_install_target
    from manager.utils import find_bash
    paths = check_install_target(home or Path.home())
    kind = "voice-ja" if locale == "ja" else "voice-vi"
    later = S["voice_later"].format(cmd=f"bash bundles/dev-factory/run-team.sh --{locale} {kind}")
    if voice_check(paths.models, locale)["status"] == "PASSED":
        out(S["voice_have"])
        return True
    script, bash = root / "bundles" / "dev-factory" / "run-team.sh", find_bash()
    if not script.is_file() or not bash:
        out(later)
        return False
    out(S["voice_step"])
    try:
        rc = subprocess.call([bash, script.as_posix(), f"--{locale}", kind])    # stdin/stdout inherited: its own question can be answered
    except OSError:
        rc = 1
    if rc == 0:
        refresh_voice_check(paths, locale)
        out(S["voice_done"])
        return True
    out(later)
    return False
