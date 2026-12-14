#!/usr/bin/env python3
"""Team chat: carries what the user types on the localhost page to the Team Lead (the main session). Stdlib only.

  chat.py mcp     MCP server with one tool, wait_for_message: the lead stands by until the user writes
  chat.py hook    Claude Code hook (Stop / PostToolUse): hands over messages written while the lead works,
                  and shows the lead's last reply on the page
  chat.py reset   empty the chat before a new run
  chat.py lang    print the team language (vi, en or ja); the web page switches it with set_lang()

Messages stay in <team folder>/.chat (or $AGENT_TEAM_CHAT_DIR). Nothing leaves this computer.
The log is one JSON object per line: {"t": ms, "from": "user"|"lead"|"member", "text": ..., "who": role id (member only),
"to": role id (a user message with @name), "system": true (only for notices)}. The chat is a group room: teammates talk in it with the
`say` tool; the user gives work to the Lead unless the message has an @name, which sends it to that teammate (through the Lead).
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import unicodedata
import threading
import time
from pathlib import Path

MAX_TEXT = 4000
LANGS = {"vi": ("Tiếng Việt", "Vietnamese"), "en": ("English", "English"), "ja": ("日本語", "Japanese")}
ROOT = Path(__file__).resolve().parents[1]


def box() -> Path:
    return Path(os.environ.get("AGENT_TEAM_CHAT_DIR") or Path(__file__).resolve().parents[1] / ".chat")


@contextlib.contextmanager
def locked(b: Path):
    b.mkdir(parents=True, exist_ok=True)
    with (b / "lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    time.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                with contextlib.suppress(OSError):
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def _log(b: Path) -> list[dict]:
    f = b / "chat.jsonl"
    out = []
    if f.is_file():
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def _cursor(b: Path) -> int:
    try:
        return int((b / "read.txt").read_text())
    except (FileNotFoundError, ValueError):
        return 0


def _fold(x: str) -> str:
    x = unicodedata.normalize("NFD", (x or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in x if unicodedata.category(c) != "Mn").lower()


def _roster_names(lang: str) -> dict[str, str]:
    """lead + members -> first name in `lang`, from config/roster.json ({} when the team has no roster)."""
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import roster as _r
        n = _r.names(lang, ROOT)
    except Exception:
        return {}
    return {"lead": n["lead"], **{k: v for k, v in n.items() if k != "lead"}} if "lead" in n else {}


def roster(lang: str | None = None) -> dict[str, str]:
    """role id -> first name in the team language (the cast table of .claude/languages/<lang>.md), plus `lead`. Members are the agent files."""
    code = lang or get_lang()
    fixed = _roster_names(code)
    if fixed:                       # config/roster.json is the source of the cast; the language file is only the fallback
        return fixed
    ids = sorted(p.stem for p in (ROOT / ".claude" / "agents").glob("*.md"))
    names: dict[str, str] = {}
    f = ROOT / ".claude" / "languages" / f"{lang or get_lang()}.md"
    if f.is_file():
        for line in f.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) > 2 and (cells[0] in ids or cells[0] == "lead") and not cells[0].startswith("-"):
                names[cells[0]] = cells[1]
    return {i: names.get(i, i) for i in ["lead", *ids]}


def mention(text: str, lang: str | None = None) -> str | None:
    """The member a user message is addressed to: the first @name (role id or first name, accents ignored) that is on the team.
    @lead or no @ at all means the Lead; None is returned for both."""
    keys = {}
    for code in [lang or get_lang(), *LANGS]:      # the names of every language work, so @Hà and @Ha both reach her
        for rid, name in roster(code).items():
            keys.setdefault(_fold(rid), rid)
            keys.setdefault(_fold(name), rid)
            keys.setdefault(_fold(name.split()[0]), rid)
    for m in re.finditer(r"@([^\s@,.;:!?]+(?: [^\s@,.;:!?]+)?)", text or ""):
        words = _fold(m.group(1)).split(" ")
        for cand in (" ".join(words), words[0]):
            rid = keys.get(cand)
            if rid:
                return None if rid == "lead" else rid
    return None


def post(text: str, who: str = "user", b: Path | None = None, member: str | None = None) -> bool:
    """who: "user", "lead" or "member" (then `member` is the role id of the teammate speaking)."""
    b = b or box()
    text = (text or "").strip()[:MAX_TEXT]
    if not text or who not in ("user", "lead", "member"):
        return False
    rec = {"t": int(time.time() * 1000), "from": who, "text": text}
    if who == "member":
        if member not in roster() or member == "lead":
            return False
        rec["who"] = member
    if who == "user":
        to = mention(text)
        if to:
            rec["to"] = to
    with locked(b):
        with (b / "chat.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return True


def history(b: Path | None = None) -> list[dict]:
    b = b or box()
    with locked(b):
        done, n, out = _cursor(b), 0, []
        for m in _log(b):
            if m["from"] == "user":
                out.append({**m, "read": n < done})
                n += 1
            else:
                out.append(m)
        return out


def take(b: Path | None = None) -> list[str]:
    """Unread user messages; they count as read from now on."""
    b = b or box()
    with locked(b):
        raw = [m for m in _log(b) if m["from"] == "user"]
        users = [m["text"] for m in raw]
        done = _cursor(b)
        fresh = [(f"[TO TEAMMATE @{m['to']}] " + m["text"]) if m.get("to") else m["text"] for m in raw[done:]]
        if fresh:
            (b / "read.txt").write_text(str(len(users)))
            note = _lang_note(b)
            if note:
                fresh[0] = note + "\n\n" + fresh[0]
        return fresh


def _lang_note(b: Path) -> str:
    """The team language changed on the page since the Lead was last told: one line, riding on the user's NEXT real message.
    A language switch never writes a chat message of its own, so it never wakes the Lead and costs no tokens by itself."""
    cur = get_lang(b)
    told = (b / "lang_told.txt").read_text(encoding="utf-8").strip() if (b / "lang_told.txt").is_file() else (os.environ.get("AGENT_TEAM_LANG") if os.environ.get("AGENT_TEAM_LANG") in LANGS else "en")
    if cur == told:
        return ""
    (b / "lang_told.txt").write_text(cur, encoding="utf-8")
    native, english = LANGS[cur]
    return (f"[LANGUAGE] The user switched the team language to {native} ({english}). From now on write every reply, status line and message to the "
            f"user and to your teammates in {english}; tell your teammates. Read .chat/language.md again for the names and lines. Files in results/ stay in English.")


def get_lang(b: Path | None = None) -> str:
    """The team language: what the user chose on the page (lang.txt), else the language the run started with."""
    b = b or box()
    for v in ((b / "lang.txt").read_text(encoding="utf-8").strip() if (b / "lang.txt").is_file() else "", os.environ.get("AGENT_TEAM_LANG", "")):
        if v in LANGS:
            return v
    return "en"


def set_lang(lang: str, b: Path | None = None) -> bool:
    """Switch the team language. Writes lang.txt and language.md (imported by CLAUDE.md) . No chat message is written (that would wake
    the Lead and cost tokens): the page changes language at once, and the Lead is told in one line with the user's next message. False if unknown."""
    b = b or box()
    if lang not in LANGS:
        return False
    if get_lang(b) == lang and (b / "lang.txt").is_file():
        return True
    b.mkdir(parents=True, exist_ok=True)
    (b / "lang.txt").write_text(lang, encoding="utf-8")
    src = ROOT / ".claude" / "languages" / f"{lang}.md"
    if src.is_file():
        (b / "language.md").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return True


def reset(b: Path | None = None) -> None:
    b = b or box()
    with locked(b):
        for n in ("chat.jsonl", "read.txt"):
            (b / n).unlink(missing_ok=True)


def hook() -> None:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except ValueError:
        return
    if event.get("agent_id") or event.get("hook_event_name") not in ("Stop", "PostToolUse"):
        return  # teammates and other events are not the lead
    if event["hook_event_name"] == "Stop" and isinstance(event.get("last_assistant_message"), str):
        post(event["last_assistant_message"], "lead")
    texts = take()
    if not texts:
        return
    note = "The user wrote in the team chat (web page). Please respond:\n" + "\n".join(texts) + ADDRESSED
    if event["hook_event_name"] == "PostToolUse":      # work was under way: the interruption rules of the run-team skill apply
        note += ("\n\n(You were in the middle of a task. Follow section 3b of the run-team skill: stop, checkpoint where you are, "
                 "take this order, say in one line whether it is urgent, then continue the earlier task, or do this one first and resume the earlier one after.)")
    if event["hook_event_name"] == "Stop":
        print(json.dumps({"decision": "block", "reason": note}))
    else:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))


ADDRESSED = ("\n\n(A line starting with [TO TEAMMATE @id] is a direct order from the user to that teammate: pass it to them as it is, with the "
             "user's exact words, and let them answer in the chat with the `say` tool. Every other line is for you, the Lead: split the work as usual.)")

SAY = {"name": "say",
       "description": "Speak in the team's group chat as a teammate (the user and everyone read it): discuss, ask a colleague, answer the user when "
                     "you were addressed with @, or report. Short, like a real person, in the team language. Do not paste files or secrets. "
                     "It never gives or changes work: orders come from the Lead, or from the user when they @ you.",
       "inputSchema": {"type": "object", "required": ["member", "text"], "properties": {
           "member": {"type": "string", "description": "Your own role id, e.g. research-agent"},
           "text": {"type": "string", "description": "What you say in the chat"}}},
       "annotations": {"readOnlyHint": False, "openWorldHint": False}}

TOOL = {"name": "wait_for_message",
        "description": "Stand by until the user writes in the team chat (the localhost web page), then return what was written. "
                       "It may take minutes; just wait. `message` is shown in the chat first.",
        "inputSchema": {"type": "object", "properties": {"message": {"type": "string",
                        "description": "What to say in the chat before waiting, in the team language"}}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False}}


def serve() -> None:
    out, cancelled = threading.Lock(), set()

    def send(obj):
        with out:
            sys.stdout.buffer.write((json.dumps({"jsonrpc": "2.0", **obj}, ensure_ascii=False) + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()

    def wait(rid, token, say):
        if say:
            post(say, "lead")
        beat = time.time()
        while rid not in cancelled:
            texts = take()
            if texts:
                body = "The user wrote in the team chat:\n" + "\n".join(texts) + ADDRESSED
                return send({"id": rid, "result": {"content": [{"type": "text", "text": body}]}})
            if token is not None and time.time() - beat > 20:
                beat = time.time()
                send({"method": "notifications/progress", "params": {"progressToken": token, "progress": int(beat),
                                                                     "message": "waiting for the user"}})
            time.sleep(0.3)

    for raw in (line.decode("utf-8", "replace") for line in sys.stdin.buffer):
        try:
            msg = json.loads(raw)
        except ValueError:
            continue
        rid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if method == "initialize":
            send({"id": rid, "result": {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                                        "capabilities": {"tools": {}}, "serverInfo": {"name": "chat", "version": "1.0.0"}}})
        elif method == "ping":
            send({"id": rid, "result": {}})
        elif method == "tools/list":
            send({"id": rid, "result": {"tools": [TOOL, SAY]}})
        elif method == "tools/call" and params.get("name") == "wait_for_message":
            say = (params.get("arguments") or {}).get("message")
            threading.Thread(target=wait, daemon=True, args=(
                rid, (params.get("_meta") or {}).get("progressToken"), say if isinstance(say, str) else "")).start()
        elif method == "tools/call" and params.get("name") == "say":
            a = params.get("arguments") or {}
            ok = isinstance(a.get("text"), str) and isinstance(a.get("member"), str) and post(a["text"], "member", member=a["member"])
            send({"id": rid, "result": {"content": [{"type": "text", "text": "posted" if ok else "not posted: unknown member or empty text"}], "isError": not ok}})
        elif method == "notifications/cancelled":
            cancelled.add(params.get("requestId"))
        elif rid is not None:
            send({"id": rid, "error": {"code": -32601, "message": "Method not found"}})


if __name__ == "__main__":
    {"mcp": serve, "hook": hook, "reset": reset}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
