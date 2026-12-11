"""Start the Factory through the Manager (RunTeam). Checks only; never installs anything (SET-12)."""
from __future__ import annotations

import os
import secrets
import subprocess

from .install import InstallError
from .registry import Ledger, Registry
from .security import check_install_target, validate_workspace
from .utils import atomic_write_json, find_bash, new_txid, now_iso, read_json, sha256_file

CRITICAL = ("runteam.sh", "manifest.json", "CLAUDE.md", "config/team-lead.md")


def start_factory(home, workspace, *, runner=None, environ=None) -> int:
    paths = check_install_target(home, environ)
    inst = Registry(paths).get()
    if not inst or inst["state"] != "READY":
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
            raise InstallError("RELEASE_MODIFIED", f"critical file changed or missing: {rel}; run repair")
    sid = new_txid()
    spath = paths.data / "sessions" / f"{sid}.json"
    atomic_write_json(spath, {"id": sid, "state": "STARTING", "workspace": str(ws), "at": now_iso()})
    env = dict(os.environ if environ is None else environ)
    env["AGENT_TEAM_MANAGER_TOKEN"] = secrets.token_hex(16)
    env["AGENT_TEAM_WORKSPACE"] = str(ws)
    settings = paths.profiles / active["release_key"] / "settings.json"
    if not settings.is_file():
        raise InstallError("PROFILE_MISSING", "compiled profile/hook settings missing; run repair")
    env["AGENT_TEAM_SETTINGS"] = str(settings)
    env["CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"] = "1"
    env["AGENT_TEAM_LOG_DIR"] = str(paths.data / "logs")
    bash = find_bash(env)
    if runner is None and not bash:
        raise InstallError("BASH_MISSING", "Git for Windows bash was not found (set AGENT_TEAM_BASH to its bash.exe); "
                                           "the WSL launcher in System32 is not used")
    cmd = [bash or "bash", (rdir / "runteam.sh").as_posix()]
    run = runner or (lambda c, e, cwd: subprocess.Popen(c, env=e, cwd=cwd))
    try:
        proc = run(cmd, env, str(ws))
        atomic_write_json(spath, {"id": sid, "state": "RUNNING", "workspace": str(ws), "at": now_iso()})
        code = proc.wait() if hasattr(proc, "wait") else int(proc)
    except BaseException:
        atomic_write_json(spath, {"id": sid, "state": "FAILED", "at": now_iso()})
        raise
    atomic_write_json(spath, {"id": sid, "state": "STOPPED" if code == 0 else "FAILED", "exit": code, "at": now_iso()})
    return code
