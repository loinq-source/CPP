#!/usr/bin/env python3
"""Permission requests of the team's Claude Code sessions, answered on the chat page instead of the terminal (stdlib only).

The hook .claude/hooks/permission_bridge.py (Claude Code event PermissionRequest) writes one file per request in <chat dir>/permissions/ and waits for the
answer; the page lists the pending ones in the chat (GET /api/permissions) and writes the user's click back (POST /api/permission). Nothing leaves this computer.

  <id>.json     the request: who asks, which tool, a short masked summary (never file contents)
  <id>.answer   the user's decision: allow | deny
  .seen         touched by the page each time it asks: the hook only waits for the page while this is fresh, otherwise the terminal dialog appears as usual

A request nobody answers expires and the terminal dialog is the fallback: this bridge can only add a place to answer, it never answers by itself, and it never
lifts a block of the guards (they run before a permission is asked)."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

ID_RE = re.compile(r"[a-f0-9]{16}")
FRESH = 8.0          # the page counts as open when it asked less than this many seconds ago
KEEP = 3600.0        # old request files are removed after an hour
SECRET = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,}"
    r"|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|(?i:bearer)\s+[A-Za-z0-9._~+/=-]{16,}"
    r"|(?i:(?:password|passwd|pwd|secret|token|api[_-]?key|apikey|authorization)\s*[:=]\s*(?:(?:bearer|basic|token)\s+)?)[^\s\"',;]{4,}"
    r"|\b[A-Fa-f0-9]{40,}\b|\b[A-Za-z0-9+/_-]{48,}={0,2})")


def folder(b: Path) -> Path:
    return Path(b) / "permissions"


def touch_seen(b: Path) -> None:
    d = folder(b)
    d.mkdir(parents=True, exist_ok=True)
    (d / ".seen").write_text(str(time.time()), encoding="utf-8")


def page_is_open(b: Path) -> bool:
    try:
        return time.time() - float((folder(b) / ".seen").read_text(encoding="utf-8").strip()) < FRESH
    except (OSError, ValueError):
        return False


def summary(tool: str, tool_input) -> str:
    """What the user is asked to allow, in one short masked line. File contents are never shown."""
    ti = tool_input if isinstance(tool_input, dict) else {}
    if tool in ("Bash", "PowerShell") and isinstance(ti.get("command"), str):
        s = ti["command"]
    elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit", "Read") and isinstance(ti.get("file_path") or ti.get("notebook_path"), str):
        s = ti.get("file_path") or ti.get("notebook_path")
    elif tool == "WebFetch" and isinstance(ti.get("url"), str):
        s = ti["url"]
    elif tool == "WebSearch" and isinstance(ti.get("query"), str):
        s = ti["query"]
    elif tool.startswith("mcp__"):
        s = "arguments: " + ", ".join(sorted(str(k) for k in ti)[:12]) if ti else ""
    else:
        s = json.dumps(ti, ensure_ascii=False)[:300] if ti else ""
    s = SECRET.sub("[masked]", s)
    return s if len(s) <= 500 else s[:500] + " …"


def create(b: Path, tool: str, tool_input, agent: str, session: str = "") -> str:
    d = folder(b)
    d.mkdir(parents=True, exist_ok=True)
    rid = os.urandom(8).hex()
    rec = {"id": rid, "t": int(time.time() * 1000), "tool": str(tool)[:80], "agent": str(agent or "lead")[:64], "summary": summary(str(tool), tool_input), "status": "pending"}
    tmp = d / f"{rid}.tmp"
    tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, d / f"{rid}.json")
    return rid


def _read(f: Path) -> dict | None:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def pending(b: Path) -> list[dict]:
    """The requests still waiting for the user, oldest first. Expired and answered ones are not listed."""
    d = folder(b)
    out = []
    now = time.time()
    if not d.is_dir():
        return out
    for f in d.glob("*.json"):
        r = _read(f)
        if not r or not ID_RE.fullmatch(str(r.get("id"))):
            continue
        if now - f.stat().st_mtime > KEEP:
            for x in (f, d / f"{r['id']}.answer"):
                x.unlink(missing_ok=True)
            continue
        if r.get("status") == "pending" and not (d / f"{r['id']}.answer").exists():
            out.append(r)
    return sorted(out, key=lambda r: r.get("t") or 0)


def answer(b: Path, rid: str, decision: str) -> bool:
    """Record the user's click. Only a pending request can be answered, once."""
    if not ID_RE.fullmatch(str(rid)) or decision not in ("allow", "deny"):
        return False
    d = folder(b)
    r = _read(d / f"{rid}.json")
    if not r or r.get("status") != "pending" or (d / f"{rid}.answer").exists():
        return False
    (d / f"{rid}.answer").write_text(json.dumps({"decision": decision, "t": int(time.time() * 1000)}), encoding="utf-8")
    return True


def expire(b: Path, rid: str) -> None:
    f = folder(b) / f"{rid}.json"
    r = _read(f)
    if r and r.get("status") == "pending":
        r["status"] = "expired"
        f.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")


def wait(b: Path, rid: str, max_seconds: float, poll: float = 0.4) -> str | None:
    """Block until the user answers on the page: 'allow' | 'deny'; None when the time is up or the page was closed (the terminal dialog is the fallback)."""
    end = time.time() + max_seconds
    f = folder(b) / f"{rid}.answer"
    while time.time() < end:
        r = _read(f)
        if r and r.get("decision") in ("allow", "deny"):
            return r["decision"]
        if not page_is_open(b):
            break
        time.sleep(poll)
    r = _read(f)
    if r and r.get("decision") in ("allow", "deny"):
        return r["decision"]
    expire(b, rid)
    return None
