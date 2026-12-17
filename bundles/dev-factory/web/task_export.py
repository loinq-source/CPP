#!/usr/bin/env python3
"""Export what one Agent actually did, task by task, as plain JSON (stdlib only).

The file is a record of activity, not a report about the Agent: it never holds scores, ratings, strengths, weaknesses, rankings, benchmark results, opinions on the quality
of the work or advice on how to improve the Agent. The user judges and benchmarks it elsewhere.

Sources (nothing is invented; what is not collected is left empty and listed in `data_notes`):
  - the chat log (<chat dir>/chat.jsonl): what the Boss asked, what the Agent said, what was said to it;
  - the tool audit log ($AGENT_TEAM_LOG_DIR/tool-audit.jsonl): every tool call of the Agent: tool name, time, the file's base name, the colleague it messaged.
    The audit hook keeps no file contents, command arguments or tool output by design, so those cannot be exported.

A task starts when the Boss writes a message and lasts until the Boss writes the next one. Everything the Agent did or said inside that window belongs to the task.
Secrets are masked in every text before it is written."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

FORMAT_VERSION = "1.0"
RETENTION_DAYS = 30
STORE_NAME = "task-memory.json"
READ_TOOLS = {"Read", "Grep", "Glob", "LS", "NotebookRead"}
MODIFY_TOOLS = {"Edit", "MultiEdit", "NotebookEdit"}
WRITE_TOOLS = {"Write"}
PEER_TOOLS = {"SendMessage", "Agent", "Task"}
TALK_TOOLS = re.compile(r"^(mcp__chat__.*|SendMessage)$")      # saying something is not work: a window with nothing but talk is no task
ERROR_LABEL = re.compile(r"^\W*(BLOCKED|FAILED|NEED_CONFIRM)\b", re.I)
DONE_LABEL = re.compile(r"^\W*PASSED\b", re.I)

# masks anything that looks like a credential: provider keys, bearer tokens, key=value secrets, long random strings
SECRET = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,}"
    r"|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|(?i:bearer)\s+[A-Za-z0-9._~+/=-]{16,}"
    r"|(?i:(?:password|passwd|pwd|secret|token|api[_-]?key|apikey|authorization)\s*[:=]\s*)[^\s\"',;]{4,}"
    r"|\b[A-Fa-f0-9]{40,}\b|\b[A-Za-z0-9+/_-]{48,}={0,2})")


def mask(text) -> str:
    return SECRET.sub("[masked]", str(text or ""))


def _iso_ms(ms) -> str | None:
    try:
        return datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc).astimezone().isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _iso_str(s) -> str | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone().isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return None


def _ms_of_iso(s) -> float | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp() * 1000.0
    except (TypeError, ValueError):
        return None


def is_work(task: dict) -> bool:
    """A task is real work: the Agent used at least one tool that is not just talking (chat, messages to colleagues). Greetings, small talk and plain questions
    and answers are not tasks, however many lines they take."""
    return any(not TALK_TOOLS.match(str(s.get("tool") or "")) for s in task.get("execution_process") or [] if s.get("type") == "action")


def event_agent(e: dict) -> str:
    """Whose tool call it is: the teammate's role id, or the Lead (the main session has no agent type)."""
    return (str(e.get("agent_type") or "").strip()) or "lead"


def build(agent_id: str, agent_name: str, events: list[dict], messages: list[dict], names: dict[str, str] | None = None, now: datetime | None = None) -> dict:
    names = names or {}
    now = now or datetime.now(timezone.utc)
    recs = []      # (ms, kind, payload) of this Agent only
    for e in events:
        if event_agent(e) != agent_id:
            continue
        ms = _ms_of_iso(e.get("at"))
        if ms is not None:
            recs.append((ms, "event", e))
    for m in messages:
        who = m.get("who") if m.get("from") == "member" else ("lead" if m.get("from") == "lead" else None)
        if who == agent_id or (m.get("from") == "user" and m.get("to") == agent_id) or (m.get("from") == "member" and m.get("to") == agent_id):
            try:
                recs.append((float(m.get("t")), "message", m))
            except (TypeError, ValueError):
                continue
    recs.sort(key=lambda r: r[0])
    requests = sorted(((float(m["t"]), m) for m in messages if m.get("from") == "user" and not m.get("system") and isinstance(m.get("t"), (int, float))), key=lambda r: r[0])
    bounds = [(t, requests[i + 1][0] if i + 1 < len(requests) else float("inf"), m) for i, (t, m) in enumerate(requests)]
    if not bounds or recs and recs[0][0] < bounds[0][0]:
        bounds.insert(0, (float("-inf"), bounds[0][0] if bounds else float("inf"), None))      # what happened before the first request of the Boss
    tasks = []
    for lo, hi, req in bounds:
        mine = [r for r in recs if lo <= r[0] < hi and not (req is not None and r[1] == "message" and r[2] is req)]
        if not mine:
            continue
        proc, comms, errors, done = [], [], [], []
        files = {"read": {}, "created": {}, "modified": {}, "written": {}}
        for ms, kind, p in mine:
            at = _iso_ms(ms) if kind == "message" else _iso_str(p.get("at"))
            if kind == "event":
                tool, target, peer = str(p.get("tool") or ""), p.get("target"), p.get("peer")
                step = {"timestamp": at, "type": "action", "tool": tool}
                if target:
                    step["target"] = mask(target)
                if peer:
                    step["peer"] = mask(peer)
                proc.append(step)
                if peer and tool in PEER_TOOLS:
                    comms.append({"timestamp": at, "direction": "sent", "with": mask(peer), "tool": tool, "content": None})
                if target:
                    key = "read" if tool in READ_TOOLS else "modified" if tool in MODIFY_TOOLS else "written" if tool in WRITE_TOOLS else None
                    if key:
                        f = files[key].setdefault(mask(target), {"name": mask(target), "first_at": at, "count": 0})
                        f["count"] += 1
            else:
                text = mask(p.get("text"))
                incoming = not (p.get("from") == "lead" and agent_id == "lead" or p.get("from") == "member" and p.get("who") == agent_id)
                comms.append({"timestamp": at, "direction": "received" if incoming else "sent",
                              "with": ("boss" if p.get("from") == "user" else names.get(str(p.get("who") or ""), str(p.get("who") or "")) or "team") if incoming
                                      else (names.get(str(p.get("to")), str(p.get("to"))) if p.get("to") else "team chat"),
                              "content": text})
                if not incoming:
                    if ERROR_LABEL.match(text):
                        errors.append({"timestamp": at, "label": ERROR_LABEL.match(text).group(1).upper(), "description": text, "cause": None, "handling": None, "result_after_handling": None})
                    elif DONE_LABEL.match(text):
                        done.append({"timestamp": at, "description": text})
        first_ms, last_ms = mine[0][0], mine[-1][0]
        start_ms = lo if lo != float("-inf") else first_ms
        started, last = _iso_ms(start_ms), _iso_ms(last_ms)
        keep_until = _iso_ms(last_ms + RETENTION_DAYS * 86400 * 1000)
        tasks.append({
            "task_id": f"task_{int(start_ms)}",
            "task_name": mask((req or {}).get("text") or "")[:80] or None,
            "description": None,
            "status": None,
            "time": {"started_at": started, "completed_at": last, "duration_seconds": int(round((last_ms - start_ms) / 1000.0)),
                     "basis": "started_at = the Boss's request; completed_at = the Agent's last recorded activity in this task (not a verdict that the task is finished)"},
            "original_request": mask((req or {}).get("text")) if req else None,
            "execution_process": proc,
            "communications": comms,
            "errors": errors,
            "files": {k: sorted(v.values(), key=lambda x: x["first_at"] or "") for k, v in files.items()},
            "completed_work": done,
            "unresolved_issues": [],
            "kept_until": keep_until,
        })
    cutoff = now.timestamp() * 1000 - RETENTION_DAYS * 86400 * 1000
    tasks = [x for x in tasks if is_work(x) and (_ms_of_iso(x["time"]["completed_at"]) or 0) >= cutoff]
    return {
        "export_info": {
            "agent_id": agent_id, "agent_name": agent_name, "exported_at": now.astimezone().isoformat(timespec="seconds"),
            "total_tasks": len(tasks), "format_version": FORMAT_VERSION,
            "task_boundary": "A task starts at a message of the Boss and ends at the next one. Only windows in which the Agent did real work (used a tool other than chat and messages to colleagues) are tasks: greetings and small talk are not.",
            "data_notes": [
                "This file records activity only. It holds no scores, ratings, strengths, weaknesses, rankings, benchmark results or opinions about the Agent.",
                "Tool calls are logged by name, time and the base name of the file or the colleague; their arguments, contents and outputs are not logged on purpose, so they are not here.",
                "The Agent's reasoning is not logged: there are no analysis steps unless the Agent wrote them in the chat.",
                "Messages between colleagues are listed when a chat line or a message tool call involves this Agent; the text of a direct message to a colleague is not logged (content is null).",
                "Fields that are null or empty were not collected. status, cause of an error, how it was handled and its result are not recorded by the system.",
                "files.written are Write calls: the log does not say whether the file was new or overwritten.",
                "Passwords, tokens and keys found in a text are replaced by [masked].",
                f"Tasks are kept in the task memory file for {RETENTION_DAYS} days after the Agent's last activity in them, then deleted (see kept_until).",
            ],
        },
        "tasks": tasks,
    }


# ---------------------------------------------------------------- the task memory: one file, every task kept 30 days after its last activity, then gone
def store_path(chat_dir: Path) -> Path:
    return Path(chat_dir) / STORE_NAME


def load_store(chat_dir: Path) -> dict:
    try:
        d = json.loads(store_path(chat_dir).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("agents"), dict) else {"agents": {}}
    except (OSError, ValueError):
        return {"agents": {}}


def _size(task: dict) -> int:
    return len(task.get("execution_process") or []) + len(task.get("communications") or [])


def sync(chat_dir: Path, cast: dict[str, str], events: list[dict], messages: list[dict], now: datetime | None = None, lock=None) -> dict:
    """Read what the logs say now, merge it into the task memory (a task already stored is only replaced by a fuller copy, so a log that was cleared or cut
    never shrinks it), delete every task older than RETENTION_DAYS and write the file. Returns the stored document."""
    now = now or datetime.now(timezone.utc)
    cutoff = now.timestamp() * 1000 - RETENTION_DAYS * 86400 * 1000
    chat_dir = Path(chat_dir)

    def run():
        store = load_store(chat_dir)
        agents = store["agents"]
        for aid, name in cast.items():
            doc = build(aid, name, events, messages, cast, now)
            slot = agents.setdefault(aid, {"agent_name": name, "tasks": {}})
            slot["agent_name"] = name
            for tk in doc["tasks"]:
                old = slot["tasks"].get(tk["task_id"])
                if old is None or _size(tk) >= _size(old):
                    slot["tasks"][tk["task_id"]] = tk
        for aid in list(agents):
            agents[aid]["tasks"] = {k: v for k, v in agents[aid]["tasks"].items() if is_work(v) and (_ms_of_iso((v.get("time") or {}).get("completed_at")) or 0) >= cutoff}
            if aid not in cast and not agents[aid]["tasks"]:
                del agents[aid]
        store.update({"format_version": FORMAT_VERSION, "retention_days": RETENTION_DAYS, "updated_at": now.astimezone().isoformat(timespec="seconds")})
        chat_dir.mkdir(parents=True, exist_ok=True)
        p = store_path(chat_dir)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, p)
        return store
    if lock:
        with lock(chat_dir):
            return run()
    return run()


def from_store(store: dict, agent_id: str, agent_name: str, now: datetime | None = None) -> dict:
    """One Agent's export, made from the task memory (oldest task first)."""
    now = now or datetime.now(timezone.utc)
    slot = (store.get("agents") or {}).get(agent_id) or {}
    tasks = sorted((slot.get("tasks") or {}).values(), key=lambda x: _ms_of_iso((x.get("time") or {}).get("started_at")) or 0)
    doc = build(agent_id, agent_name, [], [], None, now)      # the same header and notes as a live export
    doc["export_info"]["total_tasks"] = len(tasks)
    doc["tasks"] = tasks
    return doc


def only(doc: dict, ids: set[str]) -> dict:
    """The same export, with only the tasks the user ticked."""
    doc["tasks"] = [x for x in doc["tasks"] if x["task_id"] in ids]
    doc["export_info"]["total_tasks"] = len(doc["tasks"])
    return doc
