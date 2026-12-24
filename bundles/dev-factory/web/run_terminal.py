#!/usr/bin/env python3
"""Run a command the Lead asked the Boss to run, after the Boss pressed "Run" on its card (stdlib only).

The Lead never runs these itself: they are the commands the hooks keep from the team (a normal Claude Code session, the Manager, run-team.sh) or
that need the Boss's own terminal. The Boss sees the exact command on the card and decides; "Run" opens a NEW terminal window in the team's folder
and runs it there with the Boss's rights, exactly as if the Boss had typed it, while `script` records what the terminal shows in
results/runs/<card id>.log so the Lead can read the result. Nothing runs without that click.

Refused before a card is even made (CLAUDE.md rule 3 and the deletion rule): sudo and other privilege changes, permission bypass flags, deleting
with rm/rmdir and the like, piping a download into a shell, more than one line."""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

MAX_LEN = 400
REFUSE = [
    (re.compile(r"\bsudo\b|\bsu\s+-?\w*\b|\bdoas\b|\bchmod\b|\bchown\b"), "privilege or permission changes are never run"),
    (re.compile(r"--dangerously-skip-permissions|bypassPermissions|--permission-mode\s+bypass"), "a permission bypass is never run"),
    (re.compile(r"(^|[;&|(`]\s*)(rm|rmdir|unlink|shred)\b|\bgit\s+(clean|reset\s+--hard)\b|\bfind\b[^|;]*-delete\b"), "deleting goes through the delete broker, never through a Run card"),
    (re.compile(r"\b(curl|wget)\b[^|]*\|\s*(sh|bash|zsh|python3?)\b"), "piping a download into a shell is never run"),
    (re.compile(r"\.env\b|id_rsa|id_ed25519|\.ssh/|keychain|security\s+find-"), "commands that touch secrets are never run"),
]


def check(command: str) -> str | None:
    """A reason to refuse the command, or None."""
    c = str(command or "")
    if not c.strip():
        return "empty command"
    if "\n" in c or "\r" in c:
        return "one line only"
    if len(c) > MAX_LEN:
        return f"at most {MAX_LEN} characters"
    for rx, why in REFUSE:
        if rx.search(c):
            return why
    return None


def shell_line(workspace: Path, command: str, log: Path) -> str:
    """cd into the team's folder, run the command in a login shell, record the screen into the log (the terminal keeps working as usual)."""
    inner = f"bash -lc {shlex.quote(command)}"
    if sys.platform == "darwin":
        rec = f"script -q {shlex.quote(str(log))} {inner}"
    else:
        rec = f"script -q -c {shlex.quote(inner)} {shlex.quote(str(log))}"
    return f"cd {shlex.quote(str(workspace))} && {rec}; echo; echo '[done: you can close this window]'"


def _applescript_quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def applescript(app: str, line: str) -> str:
    """The AppleScript that runs the line in exactly ONE window. A terminal that is not running opens its own first window when it starts
    (activate); asking it then for a new window gave the Boss two windows on every Run. So: if the terminal was running, a new window; if it
    had to start, the line goes into the window it opened (a new one only if it opened none)."""
    q = _applescript_quote(line)
    wait = "repeat 20 times\nif (count of windows) > 0 then exit repeat\ndelay 0.1\nend repeat"
    if app == "iTerm":
        cmd = _applescript_quote("bash -lc " + shlex.quote(line))
        return (f'set wasRunning to application "iTerm" is running\ntell application "iTerm"\nactivate\n'
                f'if wasRunning then\ncreate window with default profile command {cmd}\nelse\n{wait}\n'
                f'if (count of windows) > 0 then\ntell current session of current window to write text {q}\n'
                f'else\ncreate window with default profile command {cmd}\nend if\nend if\nend tell')
    return (f'set wasRunning to application "Terminal" is running\ntell application "Terminal"\n'
            f'if wasRunning then\ndo script {q}\nelse\nactivate\n{wait}\n'
            f'if (count of windows) > 0 then\ndo script {q} in window 1\nelse\ndo script {q}\nend if\nend if\n'
            f'activate\nend tell')


def launch(workspace: Path, command: str, rid: str) -> tuple[bool, str]:
    """Open a new terminal window running the command. Returns (ok, log path relative to the workspace, or the reason it failed)."""
    why = check(command)
    if why:
        return False, why
    runs = workspace / "results" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    log = runs / f"{rid}.log"
    line = shell_line(workspace, command, log)
    rel = log.relative_to(workspace).as_posix()
    try:
        if sys.platform == "darwin" and shutil.which("osascript"):
            app = "iTerm" if os.environ.get("AGENT_TEAM_TERMINAL", "").lower() == "iterm" else "Terminal"
            script = applescript(app, line)
            r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=20)
            return (r.returncode == 0, rel if r.returncode == 0 else (r.stderr.strip()[:160] or "osascript failed"))
        if os.name == "nt":
            subprocess.Popen(["cmd.exe", "/c", "start", "", "cmd.exe", "/k", f'cd /d "{workspace}" && {command}'])
            return True, rel
        for term in (["x-terminal-emulator", "-e"], ["gnome-terminal", "--"], ["konsole", "-e"], ["xterm", "-e"]):
            if shutil.which(term[0]):
                subprocess.Popen([*term, "bash", "-lc", line])
                return True, rel
        return False, "no terminal program found on this computer"
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"could not open a terminal ({type(e).__name__})"
