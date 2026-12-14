#!/usr/bin/env python3
"""Japanese voices from VOICEVOX, running on this computer (the text never leaves it).

  ./run-team.sh voice-ja        check the local VOICEVOX engine and register it (we download nothing)
  python3 voice/voice_ja.py say <role> "<text>" out.wav     speak one line to a WAV file (to try a voice)

VOICEVOX is a separate program that you start yourself (the VOICEVOX app, or its engine / Docker image); it listens on
127.0.0.1:50021 by default (override: AGENT_TEAM_VOICEVOX_URL, loopback only). This file only talks to it over HTTP, so it needs
no Python packages and no model download of its own.

Protocol of the engine mode (this same file started without arguments): same as voice_vi.py. One JSON line in
({"voice": <character>, "text": ...}), one line with the byte length out, then the WAV bytes (length 0 = no sound).
Only text that the caller asks to speak is ever sent here; workspace content and secrets never are.

Licence: using VOICEVOX voices requires a credit such as "VOICEVOX:九州そら" and each character has its own terms of use
(https://voicevox.hiroshiba.jp/term/). The engine is dual licensed (LGPL v3 or a separate licence).
"""
import json
import os
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("AGENT_TEAM_VOICE_HOME") or
            Path.home() / ".claude" / "agent-team" / "teams" / "dev-factory" / "models" / "voice-ja")
DEFAULT_URL = "http://127.0.0.1:50021"
MAX_CHARS = 600
# Preferred style of a character, in order; otherwise its first style.
STYLES = ("ノーマル", "ふつう")
# role -> VOICEVOX character, matched to the cast in .claude/languages/ja.md (the lead is the main session). The default engine has
# only a few male voices, so some teammates share one, exactly as in the Vietnamese cast.
CAST = {
    "lead": "九州そら",                  # 女性 35, calm and warm
    "research-agent": "冥鳴ひまり",       # 女性 30, precise
    "skill-engineer": "白上虎太郎",       # 男性 26, quiet
    "team-architect": "青山龍星",         # 男性 38, serious
    "backend-engineer": "玄野武宏",       # 男性 32, frank
    "frontend-engineer": "春日部つむぎ",   # 女性 25, lively
    "qa-validator": "波音リツ",           # 女性 29, strict
    "release-engineer": "青山龍星",       # 男性 28, calm
    "dispatcher": "剣崎雌雄",            # 男性 33, even-handed
    "mcp-curator": "白上虎太郎",          # 男性 33, shares a voice
}


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip()


def base_url() -> str:
    """The engine URL. Only a loopback address is accepted: the text to speak must never go to another computer."""
    url = (os.environ.get("AGENT_TEAM_VOICEVOX_URL") or DEFAULT_URL).rstrip("/")
    p = urllib.parse.urlparse(url)
    if p.scheme != "http" or p.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"VOICEVOX must be on this computer (http://127.0.0.1:PORT), not {url!r}")
    return url


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # never through a proxy: it is a local engine


def call(path: str, method: str = "GET", body: bytes | None = None, timeout: float = 60):
    req = urllib.request.Request(base_url() + path, data=body, method=method,
                                 headers={"Content-Type": "application/json"} if body is not None else {})
    with _OPENER.open(req, timeout=timeout) as r:
        return r.read()


def speakers() -> list:
    return json.loads(call("/speakers", timeout=10))


def resolve(spk: list) -> dict:
    """character name -> style id, for every character of the cast that this engine has."""
    by = {norm(s.get("name", "")): s for s in spk}
    out = {}
    for ch in sorted(set(CAST.values())):
        s = by.get(norm(ch))
        if not s or not s.get("styles"):
            continue
        styles = s["styles"]
        pick = next((st for want in STYLES for st in styles if norm(st.get("name", "")) == want), styles[0])
        out[ch] = pick["id"]
    return out


def synth(text: str, style_id: int) -> bytes:
    text = text.strip()[:MAX_CHARS]
    if not text:
        return b""
    q = call(f"/audio_query?text={urllib.parse.quote(text)}&speaker={int(style_id)}", "POST", b"")
    return call(f"/synthesis?speaker={int(style_id)}", "POST", q)


def voice_for(ids: dict, character: str):
    """The style id of a character; a character this engine lacks falls back to another so the team is never silent."""
    if character in ids:
        return ids[character]
    return next(iter(ids.values()), None)


def engine():
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)   # whatever is printed must not end up in the sound
    ids = resolve(speakers())
    if not ids:
        sys.exit("VOICEVOX has none of the cast voices")
    out.write(b"ready\n")
    out.flush()
    for line in sys.stdin.buffer:
        sound = b""
        try:
            ask = json.loads(line)
            if ask["voice"] not in CAST.values():
                raise ValueError("unknown voice")
            sid = voice_for(ids, ask["voice"])
            sound = synth(ask["text"], sid) if sid is not None else b""
        except Exception:
            sound = b""
        out.write(b"%d\n" % len(sound) + sound)
        out.flush()


def check() -> int:
    try:
        ver = call("/version", timeout=5).decode("utf-8", "replace").strip().strip('"')
        ids = resolve(speakers())
    except (OSError, ValueError, urllib.error.URLError) as e:
        print(f"VOICEVOX is not reachable at {os.environ.get('AGENT_TEAM_VOICEVOX_URL') or DEFAULT_URL}: {e}", file=sys.stderr)
        return 1
    missing = sorted(set(CAST.values()) - set(ids))
    print(f"VOICEVOX engine {ver}: {len(ids)} of {len(set(CAST.values()))} cast voices found.")
    if missing:
        print("Not in this engine (another voice is used instead): " + ", ".join(missing))
    if not ids:
        print("None of the cast voices exist in this engine.", file=sys.stderr)
        return 1
    print("Credit when you use these voices: " + ", ".join("VOICEVOX:" + c for c in sorted(ids)))
    return 0


def say(role: str, text: str, path: str) -> int:
    ids = resolve(speakers())
    sid = voice_for(ids, CAST.get(role, CAST["lead"]))
    if sid is None:
        print("VOICEVOX has none of the cast voices", file=sys.stderr)
        return 1
    wav = synth(text, sid)
    Path(path).write_bytes(wav)
    return 0 if wav else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["check"]:
        sys.exit(check())
    if len(a) == 4 and a[0] == "say":
        sys.exit(say(a[1], a[2], a[3]))
    if a:
        sys.exit(__doc__)
    engine()
