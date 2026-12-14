"""Start the Factory through the Manager (RunTeam). Checks only; never installs anything (SET-12)."""
from __future__ import annotations

import os
import shutil
import secrets
import subprocess
from pathlib import Path

from .install import InstallError
from .registry import Ledger, Registry
from .security import check_install_target, validate_workspace
from .utils import atomic_write_json, find_bash, new_txid, now_iso, read_json, sha256_file

CRITICAL = ("run-team.sh", "manifest.json", "CLAUDE.md", ".claude/team.settings.json",
            ".claude/skills/run-team/SKILL.md", ".claude/hooks/guard_paths.py", ".claude/hooks/guard_bash.py", ".claude/hooks/guard_config.py", "web/chat.py", "web/server.py", "web/config.py")
TEAM_DIR_NAME = "dev-factory"
SKIP_COPY = {".git", "__pycache__", "node_modules", ".venv"}


def materialize_team(rdir: Path, ws: Path, ent_files: dict) -> Path:
    """Bring the verified release into the approved workspace as a project folder (CCP style).
    Never overwrites: an existing folder is reused only if its critical files equal the release."""
    dst = ws / TEAM_DIR_NAME
    if dst.exists():
        if dst.is_symlink() or not dst.is_dir():
            raise InstallError("TEAM_DIR_INVALID", f"{dst} is not a plain directory")
        for rel in CRITICAL:
            f = dst / rel
            if not f.is_file() or sha256_file(f) != ent_files[rel]:
                raise InstallError("TEAM_DIR_MODIFIED", f"{dst} differs from the release ({rel}); move it away or use a different workspace")
        return dst
    tmp = ws / f".{TEAM_DIR_NAME}.copying"
    if tmp.exists():
        raise InstallError("TEAM_DIR_BUSY", f"{tmp} exists; remove it yourself (never deleted automatically)")
    for rel, h in ent_files.items():
        src = rdir / rel
        if not src.is_file() or sha256_file(src) != h:
            raise InstallError("RELEASE_MODIFIED", f"release file changed or missing: {rel}; run repair")
        target = tmp / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
    tmp.rename(dst)
    return dst


TRIAL_STATES = ("CONFIG_REQUIRED", "BLOCKED")


def start_factory(home, workspace, *, runner=None, environ=None, trial: bool = False) -> int:
    paths = check_install_target(home, environ)
    inst = Registry(paths).get()
    if trial and inst and inst["state"] in TRIAL_STATES:
        pass  # trial run: state stays honest (never changed to READY); the one question was already answered by the caller
    elif not inst or inst["state"] != "READY":
        state = inst["state"] if inst else "NOT_INSTALLED"
        bad = [f"{c['id']}={c['status']}" for c in (inst or {}).get("checks", [])
               if c.get("required") and c["status"] != "PASSED"]
        raise InstallError("NOT_READY", f"Factory state is {state}; unmet required checks: {bad or 'n/a'}")
    ws = validate_workspace(workspace, paths.home)
    active = read_json(paths.active_json)
    ent = Ledger(paths.ledger).load()["releases"][active["version"]]
    rdir = paths.releases / active["version"]
    for rel in CRITICAL:
        f = rdir / rel
        if not f.is_file() or sha256_file(f) != ent["files"][rel]:
            raise InstallError("RELEASE_MODIFIED", f"critical file changed or missing: {rel}. The installed team is outdated or damaged: click the RunTeam shortcut again (it updates itself without questions when the installer folder has a newer build), or run install.ps1 / install.sh and choose update; if it says up to date, choose repair.")
    sid = new_txid()
    spath = paths.data / "sessions" / f"{sid}.json"
    atomic_write_json(spath, {"id": sid, "state": "STARTING", "workspace": str(ws), "at": now_iso(), "pid": os.getpid()})
    env = dict(os.environ if environ is None else environ)
    if not trial:
        env["AGENT_TEAM_MANAGER_TOKEN"] = secrets.token_hex(16)
        env.pop("AGENT_TEAM_CONSENTED", None)
    else:
        env.pop("AGENT_TEAM_MANAGER_TOKEN", None)
        env["AGENT_TEAM_CONSENTED"] = "1"      # the caller already asked the one question (or the user passed --trial-unverified): run-team.sh must not ask again
    env["AGENT_TEAM_WORKSPACE"] = str(ws)
    team_dir = materialize_team(rdir, ws, ent["files"])
    env["CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"] = "1"
    env["AGENT_TEAM_LOG_DIR"] = str(paths.data / "logs")
    bash = find_bash(env)
    if runner is None and not bash:
        raise InstallError("BASH_MISSING", "Git for Windows bash was not found (set AGENT_TEAM_BASH to its bash.exe); "
                                           "the WSL launcher in System32 is not used")
    lang = (inst or {}).get("locale")       # the language chosen in the installer is the team's language (the page can still switch it)
    cmd = [bash or "bash", (team_dir / "run-team.sh").as_posix()] + ([f"--{lang}"] if lang in ("vi", "en", "ja") else []) + \
        (["--accept-unverified-isolation"] if trial else [])
    run = runner or (lambda c, e, cwd: subprocess.Popen(c, env=e, cwd=cwd))
    try:
        proc = run(cmd, env, str(team_dir))
        atomic_write_json(spath, {"id": sid, "state": "RUNNING", "workspace": str(ws), "at": now_iso(), "pid": os.getpid()})
        code = proc.wait() if hasattr(proc, "wait") else int(proc)
    except BaseException:
        atomic_write_json(spath, {"id": sid, "state": "FAILED", "at": now_iso()})
        raise
    atomic_write_json(spath, {"id": sid, "state": "STOPPED" if code == 0 else "FAILED", "exit": code, "at": now_iso()})
    return code
