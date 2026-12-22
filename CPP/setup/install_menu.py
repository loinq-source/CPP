"""Setup DEV Team menu: preview -> Confirm/Back/Cancel -> transactional install via the Manager code."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from CPP.manager.install import InstallError, NeedConfirm, install_factory
from CPP.manager.utils import ManagerError


PREVIEW_KEYS = (("team", "pv_team"), ("version", "pv_version"), ("scope", "pv_scope"), ("install_root", "pv_root"), ("manager", "pv_manager"),
                ("files", "pv_files"), ("signature", "pv_signature"), ("locale", "pv_locale"), ("shortcut", "pv_shortcut"))


def render_preview(preview: dict, S: dict) -> str:
    """The install preview as readable lines in the chosen language (not raw JSON)."""
    vals = {"UNSIGNED_ALLOWED": S.get("sig_unsigned"), "USER / GLOBAL (fixed; registry value: public)": S.get("scope_val")}
    lines = [f"  {S.get(k, key)}: {vals.get(str(preview[key])) or preview[key]}" for key, k in PREVIEW_KEYS if key in preview and preview[key] not in (None, "")]
    if preview.get("will_not_touch"):
        nt = {"existing agents/skills": S.get("nt_agents"), "credentials": S.get("nt_cred")}
        lines.append(f"  {S.get('pv_not_touch', 'Will not touch')}: " + ", ".join(nt.get(x) or x for x in preview["will_not_touch"]))
    return "\n".join(lines)


def check_line(c: dict, S: dict, locale: str) -> str:
    """A not-PASSED health check in the chosen language; an unknown check falls back to the Manager's own text."""
    tpl = S.get(f"ck_{c['id']}_{c['status']}")
    status = S.get(f"st_{c['status']}", c["status"])
    if tpl:
        return f"  - {tpl.format(lang=locale, cmd='./run-team.sh ' + ('voice-ja' if locale == 'ja' else 'voice-vi'))} [{status}]"
    return f"  - {c['id']}: {status} ({c['evidence']})"


WARNINGS = ((r"previous data kept at (.+)", "w_data"), (r"manager files kept .*?: (.+)", "w_manager"),
            (r"adapter skill name conflict.*", "w_adapter"), (r"shortcut (.+?) exists and is not owned.*", "w_shortcut"))


def warning_line(w: str, S: dict) -> str:
    for pat, key in WARNINGS:
        m = re.fullmatch(pat, w)
        if m and key in S:
            return "  ! " + S[key].format(x=m.group(1) if m.groups() else "")
    return f"  ! {w}"


def run(root: Path, locale: str, S: dict, inp=input, out=print, home: Path | None = None) -> dict | None:
    real_home = home is None      # a real run (not a test with a temporary home): the voice step may start a program
    home = home or Path.home()
    allow_unsigned = True      # no signing step (decided by the user); digests are still verified

    def confirm(preview: dict) -> bool:
        out(S["setup_title"])
        out(render_preview(preview, S))
        return True            # no question here: the single consent is asked when the team starts

    data_policy = None
    while True:
        try:
            r = install_factory(root / "bundles" / "dev-factory", root / "bundle.lock.json", home,
                                allow_unsigned=allow_unsigned, confirm=confirm, locale=locale,
                                data_policy=data_policy, allow_network=False, log=lambda m: out("  … " + S.get("log_" + m, m)))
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
        from CPP.manager.install import remember_setup_source
        from CPP.manager.security import check_install_target
        remember_setup_source(check_install_target(home), root)
    except Exception:
        pass
    if r["status"] == "ALREADY_INSTALLED":
        out(S["already_installed"].format(version=r["version"], state=r["state"]))
    out(f"{S['result']}: {r['status']}")
    for c in r.get("checks", []):
        if c["status"] != "PASSED":
            out(check_line(c, S, locale))
    for w in r.get("warnings", []):
        out(warning_line(w, S))
    from CPP.manager.install import desktop_folder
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
    from CPP.manager.install import refresh_voice_check, voice_check
    from CPP.manager.security import check_install_target
    from CPP.manager.utils import find_bash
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
