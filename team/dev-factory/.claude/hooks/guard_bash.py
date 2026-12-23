#!/usr/bin/env python3
"""PreToolUse hook for Bash / PowerShell. Heuristic text analysis: it will over-block on purpose.
It is a SECOND layer; real enforcement is the OS sandbox / permissions (P0 PoC, NOT_RUN).
Denies: privilege escalation, permission bypass flags, direct deletion (use the delete broker),
network/exfiltration tools, git push/clean/reset --hard, secret/credential access, env dumping,
and absolute/~/.. paths that leave the approved workspace."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import SECRET_NAME_RE, agent_name, deny, guard_problem, in_allowed_place, in_read_only_place, inside, read_event, resolve, workspace  # noqa: E402
from pathlib import Path  # noqa: E402

RULES = [
    (r"(^|[;&|(`]\s*|\b(python3?|bash|sh|zsh|nohup|exec|open)\s+)(\S*/)?(run-team\.sh|web/server\.py)\b",
     "the team page and the team session are started only by the Boss with run-team.sh (a second page or shell breaks Restart and Update now)"),
    (r"\bsudo\b|\bsu\s+-?\w*\b|\bdoas\b|\brunas\b", "privilege escalation is not allowed"),
    (r"--dangerously-skip-permissions|bypassPermissions|--permission-mode\s+bypass", "permission bypass is not allowed"),
    (r"\b(chmod|chown|chgrp|icacls|takeown)\b", "changing permissions/ownership is not allowed"),
    (r"(^|[;&|(`]\s*|\$\(\s*)(rm|rmdir|unlink|shred|del|erase|rd)\b|\bRemove-Item\b|\bfind\b[^|;]*\s-delete\b",
     "deletion must go through the delete broker (request it; do not run delete commands)"),
    (r"\bgit\s+(clean|rm)\b|\bgit\s+reset\s+--hard\b|\bgit\s+(push|remote\s+add|config\s+credential)\b",
     "this git operation needs explicit user approval / the delete broker"),
    (r"os\.(remove|unlink|rmdir|removedirs)|shutil\.rmtree|\.unlink\s*\(|\.rmdir\s*\(|\bfs(\.promises)?\.(rm|unlink|rmdir)"
     r"|\b(unlinkSync|rmSync|rmdirSync|rmtree)\b|\)\.(rm|unlink|rmdir)\s*\(|\brimraf\b",
     "deletion via script is not allowed; use the delete broker"),
    (r"\b(curl|wget|nc|ncat|netcat|scp|sftp|ftp|ssh|rsync|telnet)\b|Invoke-WebRequest|Invoke-RestMethod|\biwr\b",
     "network/exfiltration tools are denied by default (ask the user for consent)"),
    (r"(^|[;&|(`]\s*)(printenv|env|export\s+-p|set)\s*($|[;&|)])|\bdeclare\s+-x\b|Get-ChildItem\s+env:",
     "dumping environment variables is not allowed"),
    (r"\.ssh\b|\.aws\b|\.kube\b|\.gnupg\b|\bkeychain\b|security\s+find-|credential|\.npmrc|\.pypirc|id_rsa|id_ed25519|\.claude\b",
     "access to credential stores / ~/.claude is not allowed"),
    (r"(^|[\s/\\\"'=])\.env(\.[\w.-]+)?($|[\s\"';|&)])|\.(pem|key|p12|pfx|kdbx)($|[\s\"';|&)])",
     "access to secret-like files is not allowed"),
]
RULES = [(re.compile(p, re.IGNORECASE | re.MULTILINE), m) for p, m in RULES]
PATH_TOKEN = re.compile(r"""(?:(?<=[\s='"(])|^)((?:~|[A-Za-z]:[\\/]|/|\.\.[\\/])[^\s'";|&)<>]*|\.\.(?=[\s'";|&)]|$))""")
ALLOWED_ABS = {"/dev/null", "/dev/stdout", "/dev/stderr"}


def scrub_open_paths(cmd: str, ws: Path) -> str:
    """The command without the words that name a `.claude` folder the team may use: the sources of a team under results/, an opened folder (config/allowed_paths.json).
    Only these words are removed before the ~/.claude rule is applied; anything else that mentions .claude is still refused."""
    def keep(m):
        tok = m.group(0).strip("'\"")
        try:
            p = resolve(tok, ws)
            if in_allowed_place(p, ws) or inside(p, Path(os.path.realpath(ws / "results"))):
                return " "
        except Exception:
            pass
        return m.group(0)
    return re.sub(r"[^\s;|&()<>=]*\.claude[^\s;|&()<>=]*", keep, cmd)


def main():
    try:
        ev = read_event()
        ws = workspace()
        cmd = (ev.get("tool_input") or {}).get("command", "")
        if not isinstance(cmd, str) or not cmd.strip():
            sys.exit(0)
        scrub = scrub_open_paths(cmd, ws)
        for rx, msg in RULES:
            if rx.search(scrub if "credential stores" in msg else cmd):
                deny(msg)
        for m in PATH_TOKEN.finditer(cmd):
            tok = m.group(1)
            if tok in ALLOWED_ABS:
                continue
            p = resolve(tok, ws)
            if not inside(p, ws) and not in_allowed_place(p, ws):
                deny(f"path outside the approved workspace: {tok[:80]}")
            if in_read_only_place(p):
                deny(f"read-only folder, use the Read tool and never write there: {tok[:80]}")
            if SECRET_NAME_RE.search(p.name):
                deny("access to secret-like files is not allowed")
        agent = agent_name(ev)
        for tok in re.split(r"[\s;|&()<>=]+", cmd):          # the role guards (config/guards.json) apply to every word that names a file
            tok = tok.strip("'\"")
            if tok and not tok.startswith("-"):
                why = guard_problem(tok, ws, agent)
                if why:
                    deny(why)
        sys.exit(0)
    except SystemExit:
        raise
    except BaseException as e:
        deny(f"internal hook error ({type(e).__name__}); failing closed")


if __name__ == "__main__":
    main()
