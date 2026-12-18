#!/usr/bin/env python3
"""PreToolUse hook for Read: saves tokens (it is not a security guard, so any error lets the read through).

Every turn of a session re-reads the whole conversation, so a big file read whole is paid again on every later turn. This hook refuses
  1. a whole-file Read of a text file over MAX_BYTES (read the part you need with offset and limit, or search with Grep first), and
  2. reading the same unchanged file whole twice in one session (what was read is still in the conversation).
A Read with `offset` or `limit` always passes, and so do images, PDFs and notebooks, and the SKILL.md files of the team (the Lead reads its own process whole)."""
import json
import os
import sys
from pathlib import Path

MAX_BYTES = 12000
SMALL = 3000                 # a file this small may be read again (cheaper than the hint)
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ipynb"}


def main() -> None:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        ti = ev.get("tool_input") or {}
        if ev.get("tool_name") != "Read" or not isinstance(ti.get("file_path"), str):
            return
        if ti.get("limit") or ti.get("offset") or ti.get("pages"):
            return
        p = Path(os.path.expanduser(ti["file_path"]))
        if not p.is_absolute():
            p = Path(os.environ.get("AGENT_TEAM_WORKSPACE") or os.getcwd()) / p
        if p.suffix.lower() in SKIP_SUFFIX or p.name == "SKILL.md" or not p.is_file():
            return
        st = p.stat()
        if st.st_size > MAX_BYTES:
            sys.stderr.write(f"TOKEN SAVING: {p.name} is {st.st_size // 1024} KB (about {st.st_size // 4000}K tokens) and every later turn would read it again. "
                             "Search it first (Grep) and read only the part you need with offset and limit (for example 150 lines at a time). If you read it before, use what you already know.\n")
            sys.exit(2)
        chat = os.environ.get("AGENT_TEAM_CHAT_DIR")
        sid = str(ev.get("session_id") or "")
        agent = str(ev.get("agent_id") or ev.get("agent_type") or "lead")
        if chat and sid and st.st_size > SMALL:
            f = Path(chat) / "read-log.json"
            try:
                log = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                log = {}
            key, stamp = f"{sid}:{agent}:{p}", f"{st.st_mtime_ns}:{st.st_size}"
            if log.get(key) == stamp:
                sys.stderr.write(f"TOKEN SAVING: you already read {p.name} in this session and it has not changed. Use what you already know, or read only a part of it with offset and limit.\n")
                sys.exit(2)
            if len(log) > 2000:
                log = {}
            log[key] = stamp
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(log), encoding="utf-8")
    except SystemExit:
        raise
    except Exception:
        return


if __name__ == "__main__":
    main()
