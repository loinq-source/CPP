#!/usr/bin/env python3
"""Localhost page for a running Factory session: live events + the team chat. Stdlib only.
Security: binds 127.0.0.1 only, per-run random token (header or ?t=), Host check, Origin check (POST requires a matching Origin),
GET everywhere (incl. /api/roster: the cast of the team, /api/usage: plan usage percent + reset time) except two writes: POST /api/chat {"text", "files": [{"name", "data": base64}]} puts a message in the team chat (<= 4000 chars; up to 5 files of 8 MB, stored in
<chat dir>/files and served back only by GET /api/file?id=, pictures inline, everything else as a download), and
POST /api/config switches one Skill / MCP server of one agent on or off (names must exist; see config.py), and
GET /api/voice says which local voice engines (VieNeu-TTS, VOICEVOX) are installed, and POST /api/speak {"t", "from", "lang"} returns the WAV of a
logged Lead/teammate message (its own text, or its cached translation) spoken with that person's voice by those engines (tts.py; no free text), and
POST /api/translate {"lang", "items": [{"t", "from"}]} returns chat messages already in the log translated into the viewer's language
(one cheap `claude -p` call per message and language, cached in <chat dir>/translations.json; free text is never accepted), and
POST /api/lang {"lang": "vi"|"en"|"ja"} switches the team language, and
POST /api/skill {"action": "save"|"create", ...} edits a Skill's SKILL.md or adds a new Skill for one member (rules in skills_edit.py: only
.claude/skills/<name>/SKILL.md and the member's skills: line; frontmatter limited to name + description; old version backed up), and
POST /api/agent {"id", "lang", "name"|"trait"|"age"|"gender"|"outfit"|"height"|"build" | "reset"} changes how one member looks and who they are (only those
fields; stored in <chat dir>/agents.json, see agents_edit.py), and
POST /api/restart restarts the Lead's Claude Code session (only the `claude` child of the run-team.sh shell that started this page; run-team.sh then
starts a fresh one; nothing else is signalled), and
POST /api/mcp {"action": "connect"|"toggle"|"disconnect", "server"} connects, switches or removes one MCP server of the vetted catalog
(only for the roles it fits; no value or credential is ever read or written), and
POST /api/team-export {"data": true|false} writes this team as a zip into the folder the user picks in the computer's own window (team_export.py; the page never
names a path). Nothing else is writable.
Reads only $AGENT_TEAM_LOG_DIR/tool-audit.jsonl (already redacted: no content, no arguments) and the chat log.
Shows REAL events only; with no events it shows none. It never executes anything and has no file or command endpoint."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chat  # noqa: E402
import config  # noqa: E402
import skills_edit  # noqa: E402
import agents_edit  # noqa: E402
import tts  # noqa: E402
import task_export  # noqa: E402
import team_export  # noqa: E402
import permissions  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
MAX_BODY = 16_384
MAX_SKILL_BODY = 80_000                                     # a Skill file is up to 32 KB, JSON-escaped
MAX_CHAT_BODY = 5 * 8 * 1024 * 1024 * 4 // 3 + 65_536      # 5 files of 8 MB in base64 + the text
MAX_EVENTS = 500


sys.path.insert(0, str(config.ROOT / "scripts"))
import team_memory  # noqa: E402
import mcp_broker  # noqa: E402
import team_dispatch  # noqa: E402
import updates  # noqa: E402
import self_update  # noqa: E402


RUNNING_MAX = 180      # seconds: a tool call without an end older than this is not counted as running (a refused call never ends)
RUNNING_LONG = 600     # seconds: a Bash/Agent call (a test run, a long dispatch) counts this long while its agent has done nothing else since it began
LONG_TOOLS = {"Bash", "Agent", "Task"}
BUSY_MAX = 1800        # seconds: given work (or its own call) after its last "idle" = busy, thinking or writing a long file included; capped so a lost idle never pins it


def _roles() -> list:
    """The member ids of this team (its agent files) plus the Lead."""
    try:
        return sorted((p.stem for p in (config.ROOT / ".claude" / "agents").glob("*.md")), key=len, reverse=True)
    except OSError:
        return []


def canon_member(name, roles=None):
    """A teammate name as the page knows it: the role id. The Lead may name a teammate "backend-engineer-live" or "backend-engineer-2";
    its events then carry that name and the page showed the role as free. Longest role id that the name starts with; "team-lead" = the Lead."""
    if not isinstance(name, str) or not name.strip():
        return name
    n = name.strip()
    if n in ("team-lead", "lead", "leader"):
        return "lead"
    for r in roles if roles is not None else _roles():
        if n == r or n.startswith(r + "-") or n.startswith(r + "_"):
            return r
    return n


def busy_members(events: list, now: float) -> dict:
    """Role id -> time of its latest work (a task or a message given to it, or its own tool call) when that is later than its latest
    TeammateIdle line and within BUSY_MAX. Only when the log has idle lines (an older team without them keeps the 60 s rule)."""
    if not any(e.get("event") == "idle" for e in events):
        return {}
    last_work, last_idle = {}, {}
    for e in events:
        try:
            t = datetime.fromisoformat(e["at"]).timestamp()
        except (KeyError, ValueError, TypeError):
            continue
        if e.get("event") == "idle":
            w = e.get("agent_type") or "lead"
            last_idle[w] = max(last_idle.get(w, 0), t)
            continue
        for who in (e.get("agent_type") or "lead", e.get("peer") if e.get("tool") in ("Agent", "Task", "SendMessage") else None):
            if who:
                last_work[who] = max(last_work.get(who, 0), t)
    return {w: t for w, t in last_work.items() if t > last_idle.get(w, 0) and now - t < BUSY_MAX}


def _cmdline(pid: int) -> str:
    try:
        return subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _is_claude(cmd: str) -> bool:
    parts = cmd.split()[:2]
    return any(Path(x).name.lower().startswith("claude") for x in parts) and "server.py" not in cmd


def restart_lead(chat_dir: Path) -> tuple[int, dict]:
    """Ask run-team.sh to start the Lead's Claude Code session again. Only a process that is (1) a direct child of the shell whose pid
    run-team.sh wrote to shell.pid, (2) that shell really being run-team.sh, and (3) named claude, is stopped (SIGTERM, SIGKILL after 8 s).
    The flag file `restart` tells run-team.sh to open the same session again (lead-session.txt) instead of ending."""
    if os.name == "nt" or not shutil.which("pgrep") or not shutil.which("ps"):
        return 501, {"error": "not supported on this system"}
    try:
        shell = int((chat_dir / "shell.pid").read_text().strip())
    except (OSError, ValueError):
        return 409, {"error": "the team was not started by run-team.sh"}
    if shell <= 1 or "run-team" not in _cmdline(shell):
        return 409, {"error": "the team shell is not running"}
    kids = subprocess.run(["pgrep", "-P", str(shell)], capture_output=True, text=True, timeout=5).stdout.split()
    targets = [int(k) for k in kids if k.isdigit() and int(k) != os.getpid() and _is_claude(_cmdline(int(k)))]
    if not targets:
        return 409, {"error": "no running Claude Code session found"}
    (chat_dir / "restart").write_text("1")
    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            continue

        def _kill(pid=pid):
            if _is_claude(_cmdline(pid)):
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        threading.Timer(8.0, _kill).start()
    return 200, {"ok": True, "restarting": len(targets)}


def usage_state(b: Path) -> dict:
    """Plan usage written by .claude/hooks/usage_watch.py (percent + reset time per window); {} when Claude Code gave none."""
    try:
        d = json.loads((b / "usage.json").read_text(encoding="utf-8"))
        w = {k: {"pct": float(v["pct"]), "resets_at": int(v["resets_at"])} for k, v in (d.get("windows") or {}).items()
             if k in ("five_hour", "seven_day")}
        return {"t": int(d.get("t") or 0), "windows": w}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"t": 0, "windows": {}}


def models_state(b: Path) -> dict:
    """Which model each member runs on, for the labels in the office: the Lead's real model (from the status line), each teammate's model in
    its agent file (`inherit` = the Lead's), and the tier the dispatcher recorded for its current task. Names only."""
    import re
    lead = ""
    try:
        n = json.loads((b / "model.json").read_text(encoding="utf-8")).get("name")
        lead = n if isinstance(n, str) and re.fullmatch(r"[A-Za-z0-9 ._:/()\[\]-]{1,40}", n) else ""
    except (OSError, ValueError, AttributeError):
        pass
    out = {}
    d = config.ROOT / ".claude" / "agents"
    for f in sorted(d.glob("*.md")) if d.is_dir() else []:
        try:
            head = f.read_text(encoding="utf-8").split("---")[1]
        except (OSError, IndexError):
            continue
        m = re.search(r"^model:\s*([A-Za-z0-9._-]{1,40})\s*$", head, re.M)
        out[f.stem] = m.group(1) if m else "inherit"
    try:
        task = {a: v.get("tier") for a, v in (team_dispatch.status(b).get("models") or {}).items() if isinstance(v, dict)}
    except Exception:
        task = {}
    return {"lead": lead, "agents": out, "task": {a: t for a, t in task.items() if isinstance(t, str) and re.fullmatch(r"[a-z]{3,10}", t)}}


def roster_state(chat_dir: Path | None = None) -> dict:
    """The cast of this team (config/roster.json) for the page: the one source of who sits where, names, colours and titles in vi/en/ja.
    Names and looks only: the voices stay on the computer (voice/ reads the roster itself)."""
    sys.path.insert(0, str(config.ROOT / "scripts"))
    import roster as _roster
    r = _roster.load(config.ROOT)
    if r is None:
        return {"team_id": "", "cast": []}
    keep = ("id", "kind", "colour", "seat", "names", "titles", "gender", "age", "traits", "outfit", "height", "build", "look")
    ov = agents_edit.load(chat_dir or chat.box())
    return {"team_id": str(r.get("team_id") or ""), "cast": [{k: e[k] for k in keep if k in e} for e in (agents_edit.merge(x, ov.get(x["id"])) for x in _roster.cast(config.ROOT))]}


def memory_summary() -> dict:
    """What the team remembers, for the page: titles and counters only (never the note text), read-only."""
    root = config.ROOT
    ns = team_memory.notes(root)
    count = lambda d: len(list((team_memory.mem(root) / d).glob("*.md"))) if (team_memory.mem(root) / d).is_dir() else 0
    return {"count": len(ns), "waiting": count("inbox"), "rejected": count("rejected"),
            "notes": [{k: n.get(k) for k in ("id", "title", "agent", "kind", "confidence", "uses", "updated")}
                      for n in sorted(ns, key=lambda n: (n["uses"], n.get("updated", "")), reverse=True)[:30]]}


def make_handler(token: str, log_dir: Path, port_ref: list, chat_dir: Path | None = None):
    chat_dir = chat_dir or chat.box()
    started0 = set(config.mcp_servers(chat_dir))     # what Claude Code loaded when this page started: the fallback when run-team.sh wrote no mcp.loaded.json

    def sync_tasks(names=None) -> dict:
        """Read the tool log and the chat, merge into <chat dir>/task-memory.json (tasks live 30 days after their last activity)."""
        events = []
        f = log_dir / "tool-audit.jsonl"
        if f.is_file():
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
        if names is None:
            names = {e["id"]: ((e.get("names") or {}).get("en") or e["id"]) for e in roster_state(chat_dir)["cast"] if e.get("kind") != "boss"}
        cd = chat_dir or chat.box()
        return task_export.sync(cd, names, events, chat.history(cd), lock=chat.locked)

    def team_view(store, names) -> list[dict]:
        cd = chat_dir or chat.box()
        def jl(name):
            out = []
            f = cd / name
            if f.is_file():
                for line in f.read_text(encoding="utf-8", errors="replace").splitlines()[-5000:]:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        continue
            return out
        try:
            grants = json.loads((cd / "mcp-grants.json").read_text(encoding="utf-8")).get("grants") or []
        except (OSError, ValueError):
            grants = []
        return task_export.team_tasks(store, names, jl("dispatch.log.jsonl"), jl("mcp-grants.log.jsonl"), grants)

    def task_memory_loop():
        while True:
            try:
                sync_tasks()
            except Exception:
                pass
            time.sleep(60)

    threading.Thread(target=task_memory_loop, daemon=True).start()

    def mcp_state() -> dict:
        return {"servers": mcp_broker.ui_state(chat_dir, config.loaded_servers(chat_dir, started0), config.load(chat_dir)["mcp_off"], config.ROOT)}

    def mcp_apply(req: dict) -> dict:
        action, server = req.get("action"), req.get("server")
        if not isinstance(server, str) or server not in {s["id"] for s in mcp_state()["servers"]}:
            raise ValueError("unknown MCP server")
        connected = any(s["id"] == server and s["status"] == "connected" for s in mcp_state()["servers"])
        off = server in config.load(chat_dir)["mcp_off"]
        if action == "connect":
            mcp_broker.ui_connect(server, chat_dir, config.ROOT)
        elif action == "toggle":
            if not connected or not isinstance(req.get("enabled"), bool):
                raise ValueError("connect the server first")
            config.apply(config.ROOT, chat_dir, {"kind": "mcp_global", "server": server, "enabled": req["enabled"]})
        elif action == "disconnect":
            if connected and off:                    # leave no stale switch behind
                config.apply(config.ROOT, chat_dir, {"kind": "mcp_global", "server": server, "enabled": True})
            mcp_broker.ui_disconnect(server, chat_dir)
        else:
            raise ValueError("unknown action")
        return mcp_state()

    class H(BaseHTTPRequestHandler):
        server_version = "factory-monitor"

        def log_message(self, *a):  # no access log with tokens
            pass

        def _deny(self, code=403, msg="forbidden"):
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg.encode())

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _authorized(self, need_origin: bool = False) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"):
                return False
            origin = self.headers.get("Origin")
            if need_origin and not origin:
                return False
            if origin and origin not in (f"http://127.0.0.1:{port_ref[0]}", f"http://localhost:{port_ref[0]}"):
                return False
            q = parse_qs(urlparse(self.path).query)
            got = self.headers.get("X-Token") or (q.get("t") or [""])[0]
            return secrets.compare_digest(got, token)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                if not self._authorized():
                    return self._deny()
                nonce = secrets.token_urlsafe(12)
                body = (STATIC / "index.html").read_bytes().replace(b"{{NONCE}}", nonce.encode())
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", f"default-src 'none'; script-src 'nonce-{nonce}'; "
                                 f"style-src 'nonce-{nonce}'; img-src 'self' blob: data:; connect-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            elif path.startswith("/vendor/") or path.startswith("/models/"):
                # the 3D people: the bundled three.js script and one GLB per team member (static files shipped with the team, read-only, same token as the page)
                if not self._authorized():
                    return self._deny()
                folder, _, name = path[1:].partition("/")
                f = (STATIC / folder / name)
                ok = re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name or "") and f.is_file() and f.resolve().parent == (STATIC / folder).resolve() and name.rsplit(".", 1)[-1] in ("js", "glb", "txt", "json")
                if not ok:
                    return self._deny(404, "not found")
                body = f.read_bytes()
                ext = name.rsplit(".", 1)[-1]
                self.send_response(200)
                self.send_header("Content-Type", {"js": "text/javascript; charset=utf-8", "glb": "model/gltf-binary", "txt": "text/plain; charset=utf-8", "json": "application/json"}[ext])
                self.send_header("Cache-Control", "private, max-age=600")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/events":
                if not self._authorized():
                    return self._deny()
                events = []
                f = log_dir / "tool-audit.jsonl"
                if f.is_file():
                    for line in f.read_text(encoding="utf-8").splitlines()[-MAX_EVENTS:]:
                        try:
                            events.append(json.loads(line))
                        except ValueError:
                            continue
                roles = _roles()
                for e in events:          # the role id, whatever name the Lead gave the teammate
                    for k in ("agent_type", "peer"):
                        if e.get(k):
                            e[k] = canon_member(e[k], roles)
                # a tool call that began and has not ended yet = that agent is working right now (a long command, a long dispatch), even with no new event for minutes
                ended = {e.get("tool_use_id") for e in events if e.get("phase") != "start" and e.get("tool_use_id")}
                cut = time.time() - RUNNING_MAX
                running = []
                def _ts(e):
                    try:
                        return datetime.fromisoformat(e["at"]).timestamp()
                    except (KeyError, ValueError):
                        return 0.0
                def _quiet_since(e):      # the agent logged nothing after this call began: a test run still going, not a refused call it moved on from
                    who, t0 = e.get("agent_type"), _ts(e)
                    return not any(x is not e and x.get("agent_type") == who and _ts(x) > t0 for x in events)
                cut_long = time.time() - RUNNING_LONG
                for e in events:
                    if e.get("phase") == "start" and e.get("tool_use_id") not in ended:
                        try:
                            t = datetime.fromisoformat(e["at"]).timestamp()
                            if t >= cut or (t >= cut_long and e.get("tool") in LONG_TOOLS and _quiet_since(e)):
                                running.append({"agent_type": e.get("agent_type"), "tool": e.get("tool"), "at": e["at"]})
                        except (KeyError, ValueError):
                            pass
                have = {r["agent_type"] for r in running}
                for who, t in busy_members(events, time.time()).items():
                    if who not in have:
                        running.append({"agent_type": who, "tool": "busy", "at": datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")})
                events = [e for e in events if e.get("phase") != "start" and e.get("event") != "idle"]
                body = json.dumps({"source": "tool-audit.jsonl", "events": events, "running": running}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/tasks":
                # the saved tasks (task memory) of one Agent or the whole team, newest first: the list the user ticks before exporting
                if not self._authorized():
                    return self._deny()
                aid = (parse_qs(urlparse(self.path).query).get("agent") or [""])[0]
                cast = {e["id"]: e for e in roster_state(chat_dir)["cast"] if e.get("kind") != "boss"}
                if aid != "all" and (not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", aid) or aid not in cast):
                    return self._deny(404, "not found")
                nm = lambda c: ((c.get("names") or {}).get("en") or c["id"])
                names = {k: nm(v) for k, v in cast.items()}
                store = sync_tasks(names)
                rows = []
                if aid == "all":      # the team's tasks: one row per request of the Boss that Agents worked on
                    return self._json({"team": True, "tasks": [task_export.team_summary(x) for x in team_view(store, names)]})
                for k in [aid]:
                    mine = []
                    for tk in ((store.get("agents") or {}).get(k) or {}).get("tasks", {}).values():
                        mine.append({"agent_id": k, "agent_name": names[k], "task_id": tk["task_id"], "task_name": tk.get("task_name"), "started_at": tk["time"]["started_at"],
                                     "completed_at": tk["time"]["completed_at"], "kept_until": tk.get("kept_until"), "steps": len(tk.get("execution_process") or []),
                                     "messages": len(tk.get("communications") or []), "errors": len(tk.get("errors") or []),
                                     "files": sum(len(v) for v in (tk.get("files") or {}).values())})
                    rows += sorted(mine, key=lambda r: r["started_at"] or "", reverse=True)      # per Agent, newest first
                self._json({"tasks": rows})
            elif path == "/api/export":
                # one Agent's real activity, task by task, as a JSON file for the user's own evaluation (task_export.py: no scores or opinions)
                if not self._authorized():
                    return self._deny()
                aid = (parse_qs(urlparse(self.path).query).get("agent") or [""])[0]
                cast = {e["id"]: e for e in roster_state(chat_dir)["cast"] if e.get("kind") != "boss"}
                if aid != "all" and (not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", aid) or aid not in cast):
                    return self._deny(404, "not found")
                nm = lambda c: ((c.get("names") or {}).get("en") or c["id"])
                names = {k: nm(v) for k, v in cast.items()}
                store = sync_tasks(names)
                pick = None      # the ticked tasks: "agent:task_id" (or just the task id for one Agent); none given = every saved task
                raw = (parse_qs(urlparse(self.path).query).get("tasks") or [""])[0]
                if raw:
                    pick = set()
                    for x in raw.split(",")[:2000]:
                        a_, _, t_ = x.rpartition(":")
                        pick.add(((a_ or aid), t_))
                keep = (lambda k, d: d) if pick is None else (lambda k, d: task_export.only(d, {t for (a_, t) in pick if a_ == k}))
                if aid == "all":      # the whole team: one record per team task (who took part, MCP used, hand-offs, shared files), each with the Agents' own tasks inside
                    team_list = team_view(store, names)
                    if pick is not None:
                        want = {t for (a_, t) in pick}
                        team_list = [x for x in team_list if x["team_task_id"] in want]
                    doc = {"export_info": {"scope": "team", "team_id": roster_state(chat_dir).get("team_id"), "exported_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
                                           "total_tasks": len(team_list), "format_version": task_export.FORMAT_VERSION,
                                           "note": "One record per team task. Activity only: no scores, ratings, opinions or advice. What the system does not log is left empty; see data_notes.",
                                           "data_notes": task_export.build("lead", "", [], [], None)["export_info"]["data_notes"]},
                           "team_tasks": team_list}
                    aid = "team"
                else:
                    doc = keep(aid, task_export.from_store(store, aid, names[aid]))
                body = json.dumps(doc, ensure_ascii=False, indent=2).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{aid}-tasks.json"')
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/permissions":
                # what the team's Claude Code sessions are asking to be allowed (the page shows it in the chat); asking also tells the hook that the page is open
                if not self._authorized():
                    return self._deny()
                cd = chat_dir or chat.box()
                permissions.touch_seen(cd)
                self._json({"requests": permissions.pending(cd), "policy": permissions.policy(cd)})
            elif path == "/api/voice":
                if not self._authorized():
                    return self._deny()
                self._json({"engines": tts.available()})
            elif path == "/api/chat":
                if not self._authorized():
                    return self._deny()
                self._json({"messages": chat.history(chat_dir), "lang": chat.get_lang(chat_dir)})
            elif path == "/api/file":
                if not self._authorized():
                    return self._deny()
                fid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
                f = chat.file_path(fid, chat_dir)
                if not f:
                    return self._deny(404, "not found")
                ext = f.name.rsplit(".", 1)[-1].lower()
                body = f.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", chat.IMG_EXT.get(ext, "application/octet-stream"))
                if ext not in chat.IMG_EXT:
                    self.send_header("Content-Disposition", 'attachment; filename="' + f.name.split("-", 1)[1] + '"')
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "default-src 'none'; sandbox")
                self.send_header("Cache-Control", "private, max-age=3600")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/dispatch":
                if not self._authorized():
                    return self._deny()
                self._json(team_dispatch.status(chat_dir or chat.box()))
            elif path == "/api/skill":
                if not self._authorized():
                    return self._deny()
                try:
                    return self._json(skills_edit.read(config.ROOT, (parse_qs(urlparse(self.path).query).get("name") or [""])[0]))
                except (OSError, skills_edit.SkillError) as e:
                    return self._deny(400, str(e)[:120])
            elif path == "/api/usage":
                if not self._authorized():
                    return self._deny()
                self._json(usage_state(chat_dir or chat.box()))
            elif path == "/api/models":
                if not self._authorized():
                    return self._deny()
                self._json(models_state(chat_dir or chat.box()))
            elif path == "/api/updates":
                if not self._authorized():
                    return self._deny()
                self._json(updates.state())
            elif path == "/api/roster":
                if not self._authorized():
                    return self._deny()
                self._json(roster_state(chat_dir))
            elif path == "/api/memory":
                if not self._authorized():
                    return self._deny()
                self._json(memory_summary())
            elif path == "/api/config":
                if not self._authorized():
                    return self._deny()
                self._json(config.inventory(config.ROOT, chat_dir or chat.box()))
            elif path == "/api/mcp":
                if not self._authorized():
                    return self._deny()
                self._json(mcp_state())
            else:
                self._deny(404, "not found")

        def do_POST(self):
            try:   # always read the (bounded) body first so a refusal reaches the client instead of a connection reset
                n = max(int(self.headers.get("Content-Length") or 0), 0)
            except ValueError:
                n = 0
            route = urlparse(self.path).path
            cap = MAX_CHAT_BODY if route == "/api/chat" else MAX_SKILL_BODY if route == "/api/skill" else MAX_BODY
            raw = self.rfile.read(min(n, cap + 1)) if n else b""
            if route not in ("/api/chat", "/api/config", "/api/lang", "/api/mcp", "/api/restart", "/api/permission", "/api/permission-policy", "/api/update-now", "/api/skill", "/api/agent", "/api/translate", "/api/speak", "/api/team-export"):
                return self._deny(405, "read-only")
            if not self._authorized(need_origin=True):
                return self._deny()
            if not 0 < n <= cap:
                return self._deny(413, "bad size")
            if route == "/api/skill":
                try:
                    req = json.loads(raw)
                    act = req.get("action")
                    if act == "save":
                        return self._json(skills_edit.save(config.ROOT, chat_dir or chat.box(), req.get("name"), req.get("text")))
                    if act == "create":
                        return self._json(skills_edit.create(config.ROOT, chat_dir or chat.box(), req.get("agent"), req.get("name"), req.get("text")))
                    return self._deny(400, "unknown action")
                except (ValueError, TypeError, AttributeError, OSError, skills_edit.SkillError) as e:
                    return self._deny(400, str(e)[:240])
            if route == "/api/agent":
                try:
                    agents_edit.save(config.ROOT, chat_dir or chat.box(), json.loads(raw))
                    chat.write_language(chat_dir)
                    return self._json(roster_state(chat_dir))
                except (ValueError, TypeError, AttributeError, OSError, agents_edit.AgentError) as e:
                    return self._deny(400, str(e)[:160])
            if route == "/api/team-export":
                try:
                    cd = chat_dir or chat.box()
                    return self._json(team_export.export(config.ROOT, cd, json.loads(raw).get("data") is True, chat.get_lang(cd)))
                except (ValueError, TypeError, AttributeError):
                    return self._deny(400, "bad request")
                except team_export.ExportError as e:
                    return self._deny(409, str(e)[:200])
            if route == "/api/restart":
                code, body = restart_lead(chat_dir or chat.box())
                return self._json(body) if code == 200 else self._deny(code, body["error"])
            if route == "/api/speak":
                try:
                    req = json.loads(raw)
                    t, frm, lang = req.get("t"), req.get("from"), req.get("lang")
                    cast = roster_state(chat_dir)["cast"]
                    if req.get("sample"):                    # the Voice button's own test line: a fixed sentence, never free text
                        role = req.get("who") if req.get("who") in {c["id"] for c in cast} else "lead"
                        text = tts.SAMPLE.get(lang) if lang in chat.LANGS else None
                    else:
                        m = next((x for x in chat.history(chat_dir) if x.get("t") == t and x.get("from") == frm and frm in ("lead", "member") and not x.get("system")), None)
                        if m is None or lang not in chat.LANGS:
                            return self._deny(404, "no such message")
                        text = m["text"] if m.get("lang") == lang else chat.translate([{"t": t, "from": frm}], lang, chat_dir, runner=lambda *_: "").get(f"{t}{frm}")
                        role = "lead" if frm == "lead" else m.get("who", "lead")
                    me = next((c for c in cast if c["id"] == role), {})
                    same = sorted(c["id"] for c in cast if c["id"] != "user" and (c.get("gender") == "female") == (me.get("gender") == "female"))
                    parts = tts.split_parts(tts.summary(text)) if text else []
                    part = req.get("part") if isinstance(req.get("part"), int) and 0 <= req.get("part") < len(parts) else 0
                    wav = tts.synth(parts[part], role, me.get("gender") or "male", lang, same.index(role) if role in same else 0) if parts else b""
                except (ValueError, TypeError, AttributeError, KeyError, OSError):
                    return self._deny(400, "bad request")
                if not wav:
                    return self._deny(204 if text else 404, "")
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(wav)))
                self.send_header("X-Parts", str(len(parts)))
                self.end_headers()
                return self.wfile.write(wav)
            if route == "/api/translate":
                try:
                    req = json.loads(raw)
                    return self._json({"tr": chat.translate(req.get("items") or [], req.get("lang"), chat_dir)})
                except (ValueError, TypeError, AttributeError, KeyError, OSError):
                    return self._deny(400, "bad request")
            if route == "/api/update-now":
                # "Update now" in the notice: stop the team, update it, open it again and carry on (run-team.sh hands over to self_update.py when it sees update.request)
                cd = chat_dir or chat.box()
                st = updates.state()
                if not (st.get("team") or st.get("installer")):
                    return self._deny(409, "there is nothing to update")
                caps = (cd / "caps").read_text(encoding="utf-8") if (cd / "caps").is_file() else ""
                if "update" not in caps.split():
                    return self._deny(409, "this team was started by an older run-team.sh: close it, run install.sh and choose Update once")
                ok, why = self_update.feasible(config.ROOT)
                if not ok:
                    return self._deny(409, why)
                (cd / "update.request").write_text(str(int(time.time())), encoding="utf-8")
                code, body = restart_lead(cd)
                if code != 200:
                    (cd / "update.request").unlink(missing_ok=True)
                    return self._deny(code, body.get("error", "could not stop the team"))
                return self._json({"ok": True})
            if route == "/api/permission-policy":
                # the Boss's delegation: full permission for the Lead, and/or the Lead answering the teammates' questions. Turning either ON needs an explicit confirm from the page.
                try:
                    req = json.loads(raw)
                    cd = chat_dir or chat.box()
                    cur = permissions.policy(cd)
                    lead_full, approver = req.get("lead_full") is True, "lead"      # the teammates' questions always go to the Lead: the Boss approves only the Lead
                    if lead_full and not cur["lead_full"] and req.get("confirm") is not True:
                        return self._deny(400, "confirm is required to turn a delegation on")
                    return self._json(permissions.set_policy(cd, lead_full, approver))
                except (ValueError, AttributeError, TypeError, OSError):
                    return self._deny(400, "bad request")
            if route == "/api/permission":
                try:
                    req = json.loads(raw)
                    ok = permissions.answer(chat_dir or chat.box(), str(req.get("id")), str(req.get("decision")))
                    if ok:
                        chat.ask_answered(str(req.get("id")), str(req.get("decision")), chat_dir or chat.box())      # a question of the Lead (ask_boss): the answer goes to the Lead as a chat line
                except (ValueError, AttributeError, TypeError, OSError):
                    ok = False
                return self._json({"ok": True}) if ok else self._deny(409, "no such pending request")
            if route == "/api/lang":
                try:
                    ok = chat.set_lang(json.loads(raw).get("lang"), chat_dir)
                except (ValueError, AttributeError, TypeError):
                    ok = False
                return self._json({"ok": True, "lang": chat.get_lang(chat_dir)}) if ok else self._deny(400, "unknown language")
            if route == "/api/mcp":
                try:
                    return self._json(mcp_apply(json.loads(raw)))
                except (ValueError, TypeError, AttributeError, LookupError, PermissionError, config.ConfigError) as e:
                    return self._deny(400, str(e)[:120])
            if route == "/api/config":
                try:
                    return self._json(config.apply(config.ROOT, chat_dir or chat.box(), json.loads(raw)))
                except (ValueError, config.ConfigError) as e:
                    return self._deny(400, str(e)[:120])
            try:
                req = json.loads(raw)
                text, up = req.get("text") or "", req.get("files") or []
            except (ValueError, AttributeError):
                return self._deny(400, "bad request")
            if not isinstance(text, str):
                return self._deny(400, "bad request")
            files = chat.save_uploads(up, chat_dir) if up else []
            if files is None:
                return self._deny(400, "bad file (max 5 files, 8 MB each)")
            if not chat.post(text, "user", chat_dir, files=files):
                for m in files:
                    (chat_dir / "files" / m["id"]).unlink(missing_ok=True)
                return self._deny(400, "empty message")
            self._json({"ok": True})

        def do_PUT(self):
            self._deny(405, "read-only")

        do_DELETE = do_PATCH = do_PUT

    return H


def serve(log_dir: Path, port: int = 0, chat_dir: Path | None = None):
    token = secrets.token_urlsafe(24)
    port_ref = [0]
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(token, log_dir, port_ref, chat_dir))
    port_ref[0] = srv.server_address[1]
    return srv, token, port_ref[0]


if __name__ == "__main__":
    d = os.environ.get("AGENT_TEAM_LOG_DIR")
    if not d:
        sys.exit("AGENT_TEAM_LOG_DIR is not set")
    want = int(os.environ.get("AGENT_TEAM_WEB_PORT") or 8787)
    try:
        srv, tok, port = serve(Path(d), want)
    except OSError:
        srv, tok, port = serve(Path(d), 0)   # preferred port busy: take a free one
    url = f"http://127.0.0.1:{port}/?t={tok}"
    print(f"Open: {url}  (token valid for this run only)", flush=True)
    threading.Thread(target=tts.warm, daemon=True).start()     # load the installed voice engines now, not at the first spoken line
    if "--open" in sys.argv and os.environ.get("AGENT_TEAM_NO_BROWSER") != "1":   # tests set it: no browser tab per run
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
