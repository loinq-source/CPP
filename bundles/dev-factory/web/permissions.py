#!/usr/bin/env python3
"""Permission requests of the team's Claude Code sessions, answered on the chat page instead of the terminal (stdlib only).

The hook .claude/hooks/permission_bridge.py (Claude Code event PermissionRequest) writes one file per request in <chat dir>/permissions/ and waits for the
answer; the page lists the pending ones in the chat (GET /api/permissions) and writes the user's click back (POST /api/permission). Nothing leaves this computer.

  <id>.json     the request: who asks, which tool, a short masked summary (never file contents)
  <id>.answer   the user's decision: allow | deny
  .seen         touched by the page each time it asks: the hook only waits for the page while this is fresh, otherwise the terminal dialog appears as usual

The Boss approves only the Lead (the Boss's rule): every question of a teammate goes to the Lead, who must review each one (tool `permission`: review,
then decide with a reason after a pause). A risky one (secrets, sudo, deletion, push, installs, network, outside the project) is never allowed by the Lead
alone: the Lead denies it or escalates it, and the Boss's card then shows it as the Lead's own request ("the Lead asks for X, for Khoa: why").
The Lead's own questions come to the Boss as cards with Approve / No, and so do the questions the Lead asks with the chat tool `ask_boss`; the answer of an
`ask_boss` card is handed to the Lead as a chat line (No = find another way).
One optional delegation, set by the Boss on the page (permission-policy.json, written only through the page):
  lead_full   the Lead's own questions are allowed by the hook ("full permission for the Lead"), except the risky ones, which go to the Boss.
Everything the rules deny stays denied: a deny rule or a guard hook is never lifted by any of this.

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


POLICY = "permission-policy.json"
MIN_THINK = 4.0           # seconds between the Lead's review of a request and its decision
MIN_REASON_WORDS = 6
RISKY = [
    (re.compile(r"\bsudo\b|\bsu\s+-|\bdoas\b|\bchmod\b|\bchown\b|\bmkfs\b|\bdd\s+if=|:\(\)\s*\{|\beval\b"), "changes rights or the system"),
    (re.compile(r"\brm\s+-[a-z]*[rf]|\brmdir\b|\bshred\b|\bgit\s+(?:clean|reset\s+--hard|rm)\b|\bRemove-Item\b|\bunlink\b|\bfind\b.*-delete"), "deletes files"),
    (re.compile(r"\bgit\s+(?:push|remote\s+add)\b|\bnpm\s+publish\b|\bdocker\s+push\b|\btwine\s+upload\b"), "sends or publishes work"),
    (re.compile(r"\b(?:curl|wget|nc|ncat|scp|sftp|ssh|rsync|ftp)\b|Invoke-WebRequest"), "talks to the network"),
    (re.compile(r"\|\s*(?:sh|bash|zsh|python3?|node)\b|\bbase64\s+-d\b"), "runs downloaded or hidden code"),
    (re.compile(r"\b(?:pip3?|npm|pnpm|yarn|brew|apt(?:-get)?|gem|cargo|go)\s+(?:install|add|i)\b"), "installs software"),
    (re.compile(r"\.env\b|\.pem\b|\.key\b|id_rsa|id_ed25519|\.ssh|\.aws|\.kube|credential|keychain|\.npmrc|\.pypirc|password|secret|token", re.I), "touches secrets or credentials"),
    (re.compile(r"(?:^|[\s\"'=])(?:~|/(?:etc|usr|var|bin|sbin|opt|private|Library|System)\b)"), "reaches outside the project"),
]
RISKY_MCP = re.compile(r"delete|drop|remove|destroy|send|post|publish|push|pay|transfer|purchase|email|message|upload", re.I)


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


def create(b: Path, tool: str, tool_input, agent: str, session: str = "", route: str = "user") -> str:
    d = folder(b)
    d.mkdir(parents=True, exist_ok=True)
    rid = os.urandom(8).hex()
    flags = risk_flags(str(tool), tool_input, os.environ.get("AGENT_TEAM_WORKSPACE", ""))
    rec = {"id": rid, "t": int(time.time() * 1000), "tool": str(tool)[:80], "agent": str(agent or "lead")[:64], "summary": summary(str(tool), tool_input), "status": "pending",
           "route": "lead" if route == "lead" else "user", "risk": flags}      # a teammate's request always goes to the Lead first; a risky one cannot be allowed there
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


def pending(b: Path, for_boss: bool = True) -> list[dict]:
    """The requests waiting for the Boss (the Lead's own, the ones the Lead escalated, the Lead's ask_boss questions), oldest first.
    A teammate's request that is still with the Lead is not shown: the Boss approves only the Lead."""
    d = folder(b)
    out = []
    now = time.time()
    if not d.is_dir():
        return out
    for f in d.glob("*.json"):
        r = _read(f)
        if not r or not ID_RE.fullmatch(str(r.get("id"))):
            continue
        if now - f.stat().st_mtime > (KEEP * 24 if r.get("kind") in ("ask", "run") else KEEP):      # a question of the Lead waits a day for the Boss
            for x in (f, d / f"{r['id']}.answer"):
                x.unlink(missing_ok=True)
            continue
        if r.get("status") == "pending" and not (for_boss and r.get("route") == "lead") and not (d / f"{r['id']}.answer").exists():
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
        rr = _read(folder(b) / f"{rid}.json")
        if not page_is_open(b) and not (rr and (rr.get("route") == "lead" or rr.get("kind") in ("ask", "run"))):
            break          # asked on the page, the page is closed: the terminal dialog is the fallback (a request with the Lead does not need the page)
        time.sleep(poll)
    r = _read(f)
    if r and r.get("decision") in ("allow", "deny"):
        return r["decision"]
    expire(b, rid)
    return None


# ---------------------------------------------------------------- who decides: the Boss's policy, the risk of a request, the Lead's deliberate review
def policy(b: Path) -> dict:
    try:
        d = json.loads((Path(b) / POLICY).read_text(encoding="utf-8"))
        return {"lead_full": d.get("lead_full") is True, "approver": "lead"}
    except (OSError, ValueError, AttributeError):
        return {"lead_full": False, "approver": "lead"}      # the teammates' questions always go to the Lead (the Boss approves only the Lead)


def set_policy(b: Path, lead_full: bool, approver: str) -> dict:
    pol = {"lead_full": bool(lead_full), "approver": "lead"}
    Path(b).mkdir(parents=True, exist_ok=True)
    tmp = Path(b) / (POLICY + ".tmp")
    tmp.write_text(json.dumps(pol), encoding="utf-8")
    os.replace(tmp, Path(b) / POLICY)
    _audit(b, "policy", pol)
    return pol


def risk_flags(tool: str, tool_input, workspace: str = "") -> list[str]:
    """Why a request must not be decided without the Boss: reasons, empty when it is routine. Looks at the summary only (the same text the Boss sees)."""
    s = summary(tool, tool_input)
    out = []
    if tool.startswith("mcp__") and RISKY_MCP.search(tool.split("__", 2)[-1]):
        out.append("an MCP tool that changes or sends something")
    if tool in ("Bash", "PowerShell") or not tool.startswith(("mcp__", "Read", "Glob", "Grep", "Write", "Edit", "MultiEdit", "NotebookEdit", "WebSearch", "WebFetch")):
        out += [why for rx, why in RISKY if rx.search(s)]
    elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit", "Read"):
        if re.search(r"\.env\b|\.pem\b|\.key\b|id_rsa|id_ed25519|\.ssh|\.aws|credential", s, re.I):
            out.append("touches secrets or credentials")
        if workspace and s.startswith("/") and not os.path.realpath(s).startswith(os.path.realpath(workspace)):
            out.append("reaches outside the project")
    return sorted(set(out))


def _audit(b: Path, kind: str, rec: dict) -> None:
    try:
        d = folder(b)
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "audit.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": int(time.time() * 1000), "event": kind, **rec}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def lead_waiting(b: Path, unnotified_only: bool = False) -> list[dict]:
    """Teammates' requests the Lead must decide (route lead, still pending)."""
    out = [r for r in pending(b, for_boss=False) if r.get("route") == "lead"]
    return [r for r in out if not r.get("notified")] if unnotified_only else out


def mark_notified(b: Path, ids: list[str]) -> None:
    for rid in ids:
        f = folder(b) / f"{rid}.json"
        r = _read(f)
        if r and r.get("status") == "pending":
            r["notified"] = True
            f.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")


def _who(r: dict) -> str:
    return f"{r.get('agent')} asks to use {r.get('tool')}: {r.get('summary')}"


def review(b: Path, rid: str) -> str:
    """The Lead's first step: the facts of the request and a token that proves it was looked at. A risky request is handed to the Boss instead."""
    d = folder(b)
    r = _read(d / f"{rid}.json") if ID_RE.fullmatch(str(rid)) else None
    if not r or r.get("status") != "pending" or (d / f"{rid}.answer").exists():
        return "no such pending request (it may have been answered already by the Boss or have expired)"
    if r.get("route") != "lead":
        return "this request is with the Boss: wait for the Boss's answer, do not decide it"
    flags = r.get("risk") or []
    r["review_token"] = os.urandom(6).hex()
    r["reviewed_at"] = time.time()
    (d / f"{rid}.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    if flags:
        return (f"REQUEST {rid} (RISKY: {'; '.join(flags)})\n{_who(r)}\nYou may not allow this one. Think: is it really needed for the task, or is there a safe way "
                "(a narrower command, a file inside the project, no network)? If there is, deny it with that way in the reason (action=decide, decision=deny) and tell "
                "the teammate. Only if it is truly needed: action=escalate, id, token and a reason of at least 6 words saying why; the Boss then sees it as YOUR "
                f"request with Approve / No. token={r['review_token']}")
    return (f"REQUEST {rid}\n{_who(r)}\nNo risk flags found by the checker (it only reads the text above: you still judge). Before you decide, answer for yourself: "
            "1) Is it needed for the task this teammate was given? 2) Does it touch only this project and nothing secret? 3) Is it reversible, or limited in what it can change? "
            "4) Is there a narrower way? If any answer is unclear, deny it or ask the Boss.\n"
            f"Then call permission with action=decide, id={rid}, decision=allow|deny, token={r['review_token']}, and a reason of at least {MIN_REASON_WORDS} words naming what you checked. "
            f"The decision is accepted {int(MIN_THINK)} seconds or more after this review.")


def decide(b: Path, rid: str, decision: str, reason: str, token: str) -> str:
    d = folder(b)
    r = _read(d / f"{rid}.json") if ID_RE.fullmatch(str(rid)) else None
    if decision not in ("allow", "deny"):
        return "not decided: decision must be allow or deny"
    if not r or r.get("status") != "pending" or (d / f"{rid}.answer").exists():
        return "not decided: no such pending request (already answered or expired)"
    if r.get("route") != "lead":
        return "not decided: this request is with the Boss"
    if decision == "allow" and r.get("risk"):
        return "not decided: a risky request is never allowed by the Lead alone. Deny it (with a safer way in the reason) or escalate it to the Boss"
    if not r.get("review_token") or token != r.get("review_token"):
        return "not decided: review the request first (action=review) and use its token"
    if time.time() - float(r.get("reviewed_at") or 0) < MIN_THINK:
        return f"not decided: think it over. Decide at least {int(MIN_THINK)} seconds after the review, then call again with the same token"
    reason = " ".join(str(reason or "").split())
    if len(reason.split()) < MIN_REASON_WORDS:
        return f"not decided: give the reason in at least {MIN_REASON_WORDS} words: what you checked and why it is safe (or why not)"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{rid}.answer").write_text(json.dumps({"decision": decision, "by": "lead", "reason": reason[:400], "t": int(time.time() * 1000)}), encoding="utf-8")
    _audit(b, "lead-" + decision, {"id": rid, "agent": r.get("agent"), "tool": r.get("tool"), "summary": r.get("summary"), "reason": reason[:400]})
    return f"recorded: {decision} for {r.get('agent')}"


def lead_own(b: Path, tool: str, tool_input) -> str:
    """The Lead's own question when the Boss gave it full permission: 'allow' for a routine one, 'ask' (the Boss decides) for a risky one."""
    flags = risk_flags(tool, tool_input, os.environ.get("AGENT_TEAM_WORKSPACE", ""))
    if flags:
        return "ask"
    _audit(b, "lead-full-allow", {"tool": tool, "summary": summary(tool, tool_input)})
    return "allow"


def escalate(b: Path, rid: str, reason: str, token: str) -> str:
    """The Lead hands a teammate's request it reviewed to the Boss, as its own request, with why it is needed."""
    d = folder(b)
    r = _read(d / f"{rid}.json") if ID_RE.fullmatch(str(rid)) else None
    if not r or r.get("status") != "pending" or (d / f"{rid}.answer").exists():
        return "not escalated: no such pending request (already answered or expired)"
    if r.get("route") != "lead":
        return "not escalated: this request is already with the Boss"
    if not r.get("review_token") or token != r.get("review_token"):
        return "not escalated: review the request first (action=review) and use its token"
    reason = " ".join(str(reason or "").split())
    if len(reason.split()) < MIN_REASON_WORDS:
        return f"not escalated: say why it is needed in at least {MIN_REASON_WORDS} words"
    r["route"], r["escalated"], r["lead_reason"] = "user", "; ".join(r.get("risk") or []) or "the Lead asks the Boss", reason[:300]
    (d / f"{rid}.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    _audit(b, "lead-escalated", {"id": rid, "agent": r.get("agent"), "tool": r.get("tool"), "reason": reason[:300]})
    return f"escalated to the Boss as your request for {r.get('agent')}; tell the teammate to wait, carry on with other work"


def ask(b: Path, question: str, command: str = "") -> str:
    """The Lead asks the Boss to approve something (a card with Approve / No), or to run a command (a card with Run / Don't run: kind "run",
    the exact command kept apart from the question). Returns the id; the answer reaches the Lead as a chat line."""
    q = " ".join(str(question or "").split())
    if len(q) < 8:
        return ""
    d = folder(b)
    d.mkdir(parents=True, exist_ok=True)
    rid = os.urandom(8).hex()
    rec = {"id": rid, "t": int(time.time() * 1000), "tool": "run" if command else "ask", "kind": "run" if command else "ask", "agent": "lead",
           "summary": SECRET.sub("[masked]", q)[:400], "status": "pending", "route": "user",
           "risk": risk_flags("Bash", {"command": command}, os.environ.get("AGENT_TEAM_WORKSPACE", "")) if command else []}
    if command:
        rec["command"] = command          # shown verbatim on the card and run verbatim after the Boss's click (run_terminal.check refused the dangerous ones)
    tmp = d / f"{rid}.tmp"
    tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, d / f"{rid}.json")
    _audit(b, "lead-ask", {"id": rid, "question": rec["summary"]})
    return rid


def record(b: Path, rid: str) -> dict:
    return (_read(folder(b) / f"{rid}.json") or {}) if ID_RE.fullmatch(str(rid)) else {}


def answer_record(b: Path, rid: str) -> dict:
    return (_read(folder(b) / f"{rid}.answer") or {}) if ID_RE.fullmatch(str(rid)) else {}
