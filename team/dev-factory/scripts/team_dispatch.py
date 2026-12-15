#!/usr/bin/env python3
"""Work dispatch: which model each teammate runs on, and which capabilities (hooks) are open for them, task by task.

Two things the dispatcher (a teammate) controls, always under the Lead's decision:

1. MODELS. `model` records the model tier for one teammate and one task (haiku / sonnet / opus / inherit). Reading files,
   scanning, looking things up, summarising and formatting are pinned to the lowest tier (haiku) so simple work never runs on an
   expensive model; see config/model-policy.json. The Lead applies the plan when it creates the teammate. A plan is a record
   plus a rule check: Claude Code reads a teammate's model when the teammate starts, so this script cannot change a running one.
2. CAPABILITIES. By default a teammate may read (Read/Grep/Glob) and write its own report and memory notes. Writing files (`write`),
   running commands (`bash`) and the web (`web`) are CLOSED. The flow is:  Lead decides -> `approve` (Lead only) ->
   dispatcher `open` -> the teammate works -> the grant is closed when the task completes (hook), or when it expires.
   The hook .claude/hooks/guard_grants.py enforces who may run which command here and blocks closed capabilities; the P0 guards
   (secrets, outside the workspace, deletion, push) are separate and can never be opened.

Commands: models | suggest --kind K | model --agent A --kind K --task T --why W [--tier X] | approve --agent A --cap C --task T --why W
          | open --agent A --cap C --task T | close --agent A [--cap C] | close-all | status | report
State: <chat dir>/dispatch.json (+ dispatch.log.jsonl). Standard library only. Exit 0 ok, 1 refused, 2 bad usage."""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
import chat  # noqa: E402  (its file lock and chat directory)

CAPS = ("write", "bash", "web")
TIERS = ("haiku", "sonnet", "opus", "inherit")
RANK = {"haiku": 0, "sonnet": 1, "opus": 2, "inherit": 2}
DEFAULT_TTL_MIN = 90
MAX_TTL_MIN = 480
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
TASK_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")


def policy(root: Path = ROOT) -> dict:
    try:
        return json.loads((root / "config" / "model-policy.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"kinds": {}, "strict_lowest": [], "default_tier": "sonnet"}


def agents(root: Path = ROOT) -> list[str]:
    d = root / ".claude" / "agents"
    return sorted(f.stem for f in d.glob("*.md")) if d.is_dir() else []


def box(b: Path | None = None) -> Path:
    return b or chat.box()


def _load(b: Path) -> dict:
    try:
        d = json.loads((b / "dispatch.json").read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return {"models": d.get("models") or {}, "approvals": d.get("approvals") or [], "grants": d.get("grants") or {}}
    except (OSError, ValueError):
        pass
    return {"models": {}, "approvals": [], "grants": {}}


def _save(b: Path, st: dict) -> None:
    b.mkdir(parents=True, exist_ok=True)
    tmp = b / "dispatch.json.tmp"
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(b / "dispatch.json")


def _log(b: Path, **ev) -> None:
    with (b / "dispatch.log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": int(time.time() * 1000), **ev}, ensure_ascii=False) + "\n")


def _now() -> float:
    return time.time()


def _expire(st: dict, b: Path) -> None:
    """Drop grants past their time limit (the safety net when nobody closed them)."""
    for a, caps in list(st["grants"].items()):
        for c, g in list(caps.items()):
            if g.get("expires", 0) < _now():
                del caps[c]
                _log(b, event="expired", agent=a, cap=c, task=g.get("task"))
        if not caps:
            del st["grants"][a]


def suggest(kind: str, root: Path = ROOT) -> str:
    p = policy(root)
    return (p.get("kinds") or {}).get(kind.lower()) or p.get("default_tier", "sonnet")


def set_model(agent: str, kind: str, task: str, why: str, tier: str | None = None, b: Path | None = None, root: Path = ROOT) -> dict:
    b = box(b)
    if agent not in agents(root):
        return {"ok": False, "why": f"unknown agent '{agent}'"}
    if not TASK_RE.fullmatch(task or "") or not why.strip():
        return {"ok": False, "why": "need a task id and a reason (--why)"}
    p = policy(root)
    want = suggest(kind, root)
    tier = tier or want
    if tier not in TIERS:
        return {"ok": False, "why": f"tier must be one of {', '.join(TIERS)}"}
    strict = kind.lower() in (p.get("strict_lowest") or [])
    if strict and RANK[tier] > RANK["haiku"]:
        return {"ok": False, "why": f"'{kind}' work is pinned to the lowest model (haiku): reading and simple lookups must not use a bigger one"}
    above = RANK[tier] > RANK.get(want, 1)
    with chat.locked(b):
        st = _load(b)
        st["models"][agent] = {"tier": tier, "kind": kind.lower(), "task": task, "why": why.strip()[:300], "above_policy": above,
                               "at": int(_now())}
        _save(b, st)
        _log(b, event="model", agent=agent, tier=tier, kind=kind.lower(), task=task, above_policy=above)
    note = "above the policy tier for this kind of work; the reason is recorded" if above else "within policy"
    return {"ok": True, "agent": agent, "tier": tier, "policy_tier": want, "note": note,
            "apply": f"When creating the '{agent}' teammate, ask for model '{tier}'." if tier != "inherit" else "Use the session default."}


def approve(agent: str, cap: str, task: str, why: str, b: Path | None = None, root: Path = ROOT) -> dict:
    """The Lead's decision. The dispatcher cannot open anything that was not approved."""
    b = box(b)
    if agent not in agents(root) or cap not in CAPS or not TASK_RE.fullmatch(task or "") or not why.strip():
        return {"ok": False, "why": f"need --agent (a teammate), --cap ({'/'.join(CAPS)}), --task and --why"}
    with chat.locked(b):
        st = _load(b)
        st["approvals"].append({"agent": agent, "cap": cap, "task": task, "why": why.strip()[:300], "at": int(_now()), "status": "approved"})
        st["approvals"] = st["approvals"][-200:]
        _save(b, st)
        _log(b, event="approved", agent=agent, cap=cap, task=task)
    return {"ok": True, "approved": {"agent": agent, "cap": cap, "task": task}, "next": "tell the dispatcher to open it"}


def open_cap(agent: str, cap: str, task: str, ttl_min: int = DEFAULT_TTL_MIN, b: Path | None = None, root: Path = ROOT) -> dict:
    b = box(b)
    if agent not in agents(root) or cap not in CAPS or not TASK_RE.fullmatch(task or ""):
        return {"ok": False, "why": "bad agent, capability or task"}
    ttl = max(1, min(int(ttl_min), MAX_TTL_MIN))
    with chat.locked(b):
        st = _load(b)
        _expire(st, b)
        hit = next((a for a in st["approvals"] if a["status"] == "approved" and (a["agent"], a["cap"], a["task"]) == (agent, cap, task)), None)
        if not hit:
            return {"ok": False, "why": f"no Lead approval for {agent}/{cap}/{task}: ask the Lead to run `approve` first"}
        hit["status"] = "used"
        st["grants"].setdefault(agent, {})[cap] = {"task": task, "opened_at": int(_now()), "expires": int(_now()) + ttl * 60}
        _save(b, st)
        _log(b, event="opened", agent=agent, cap=cap, task=task, ttl_min=ttl)
    return {"ok": True, "opened": {"agent": agent, "cap": cap, "task": task, "ttl_min": ttl},
            "closes": "automatically when the task completes or the teammate goes idle, or after the time limit"}


def close_cap(agent: str, cap: str | None = None, reason: str = "closed", b: Path | None = None) -> list[str]:
    b = box(b)
    closed = []
    with chat.locked(b):
        st = _load(b)
        for c in list((st["grants"].get(agent) or {})):
            if cap in (None, c):
                g = st["grants"][agent].pop(c)
                closed.append(c)
                _log(b, event="closed", agent=agent, cap=c, task=g.get("task"), reason=reason)
        if agent in st["grants"] and not st["grants"][agent]:
            del st["grants"][agent]
        _save(b, st)
    return closed


def close_all(reason: str = "closed", b: Path | None = None) -> int:
    n = 0
    for a in list(_load(box(b))["grants"]):
        n += len(close_cap(a, None, reason, b))
    return n


def is_open(agent: str, cap: str, b: Path | None = None) -> bool:
    st = _load(box(b))
    g = (st["grants"].get(agent) or {}).get(cap)
    return bool(g) and g.get("expires", 0) >= _now()


def status(b: Path | None = None) -> dict:
    b = box(b)
    st = _load(b)
    live = {a: {c: {"task": g["task"], "minutes_left": max(0, int((g["expires"] - _now()) // 60))} for c, g in caps.items() if g.get("expires", 0) >= _now()}
            for a, caps in st["grants"].items()}
    return {"models": st["models"], "grants": {a: c for a, c in live.items() if c},
            "waiting_approvals": [a for a in st["approvals"] if a["status"] == "approved"], "tasks": task_counts(b)}


def task_counts(b: Path) -> dict[str, int]:
    """How many different tasks the dispatcher has recorded for each teammate (one per recorded model choice)."""
    f = b / "dispatch.log.jsonl"
    seen: dict[str, set] = {}
    for line in (f.read_text(encoding="utf-8").splitlines() if f.is_file() else []):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("event") == "model" and isinstance(e.get("agent"), str):
            seen.setdefault(e["agent"], set()).add(str(e.get("task")))
    return {a: len(t) for a, t in seen.items()}


def report(b: Path | None = None) -> str:
    """Markdown the dispatcher pastes into the dossier for the Lead."""
    b = box(b)
    st = _load(b)
    out = ["## Models", "", "| Teammate | Model | Kind | Task | Why | Above policy |", "|---|---|---|---|---|---|"]
    for a, m in sorted(st["models"].items()):
        out.append(f"| {a} | {m['tier']} | {m['kind']} | {m['task']} | {m['why'].replace('|', '/')} | {'yes' if m.get('above_policy') else 'no'} |")
    if not st["models"]:
        out.append("| (none recorded) | | | | | |")
    out += ["", "## Capability log (opened / closed)", "", "| Time (UTC) | Event | Teammate | Capability | Task | Note |", "|---|---|---|---|---|---|"]
    f = b / "dispatch.log.jsonl"
    rows = []
    for line in (f.read_text(encoding="utf-8").splitlines()[-300:] if f.is_file() else []):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("event") in ("approved", "opened", "closed", "expired"):
            rows.append(f"| {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(e['t'] / 1000))} | {e['event']} | {e.get('agent', '')} | {e.get('cap', '')} | {e.get('task', '')} | {e.get('reason', '')} |")
    out += rows or ["| (nothing yet) | | | | | |"]
    still = status(b)["grants"]
    out += ["", "## Still open", ""] + ([f"- {a}: {', '.join(c)}" for a, c in still.items()] or ["- nothing: every capability is closed"])
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Work dispatch (see the module docstring)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("models", "status", "report", "close-all"):
        sub.add_parser(n)
    s = sub.add_parser("suggest")
    s.add_argument("--kind", required=True)
    m = sub.add_parser("model")
    m.add_argument("--agent", required=True)
    m.add_argument("--kind", required=True)
    m.add_argument("--task", required=True)
    m.add_argument("--why", required=True)
    m.add_argument("--tier")
    a = sub.add_parser("approve")
    o = sub.add_parser("open")
    c = sub.add_parser("close")
    for p in (a, o, c):
        p.add_argument("--agent", required=True)
    for p in (a, o):
        p.add_argument("--cap", required=True)
        p.add_argument("--task", required=True)
    a.add_argument("--why", required=True)
    o.add_argument("--ttl-min", type=int, default=DEFAULT_TTL_MIN)
    c.add_argument("--cap")
    args = ap.parse_args(argv)
    if args.cmd == "models":
        r = {"policy": policy(), "recorded": status()["models"]}
    elif args.cmd == "suggest":
        r = {"kind": args.kind, "tier": suggest(args.kind), "pinned_lowest": args.kind.lower() in (policy().get("strict_lowest") or [])}
    elif args.cmd == "model":
        r = set_model(args.agent, args.kind, args.task, args.why, args.tier)
    elif args.cmd == "approve":
        r = approve(args.agent, args.cap, args.task, args.why)
    elif args.cmd == "open":
        r = open_cap(args.agent, args.cap, args.task, args.ttl_min)
    elif args.cmd == "close":
        r = {"ok": True, "closed": close_cap(args.agent, args.cap, "closed by dispatcher")}
    elif args.cmd == "close-all":
        r = {"ok": True, "closed": close_all("closed by dispatcher")}
    elif args.cmd == "status":
        r = status()
    else:
        sys.stdout.write(report())
        return 0
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r.get("ok", True) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
