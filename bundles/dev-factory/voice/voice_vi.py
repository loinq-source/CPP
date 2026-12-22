#!/usr/bin/env python3
"""Vietnamese voices from VieNeu-TTS, running on this computer (no network at runtime). Adapted from the CCP monitor design.

  ./run-team.sh voice-vi        install once (asks to confirm once, then downloads ~1.2 GB)

Protocol of the engine (this same file, started with the voice venv's Python): one JSON line in
({"voice": ..., "text": ...}), one line with the byte length out, then the WAV bytes (length 0 = no sound).
Only text that the caller asks to speak is ever sent here; workspace content and secrets never are.
"""
import io, json, os, sys
from pathlib import Path

def _default_home(name: str) -> Path:
    """Voice models are shared by every team on this computer (downloaded once): ~/.claude/agent-team/models/<name>.
    A pack an older install already put under teams/<id>/models/<name> is reused instead of downloading again."""
    base = Path.home() / ".claude" / "agent-team"
    shared = base / "models" / name
    if not shared.exists():
        for old in sorted((base / "teams").glob(f"*/models/{name}")):
            if old.is_dir():
                return old
    return shared


HOME = Path(os.environ.get("AGENT_TEAM_VOICE_HOME") or _default_home("voice-vi"))
# role -> preset voice (the lead is the main session; the teammates follow)
CAST = {
    "lead": "Phạm Tuyên",
    "research-agent": "Trúc Ly",
    "skill-engineer": "Thùy Dung",
    "team-architect": "Ngọc Huyền",
    "backend-engineer": "Minh Triết",
    "frontend-engineer": "Đoan Trang",
    "qa-validator": "Adam",
    "release-engineer": "Quốc Tuấn",
    "dispatcher": "Quốc Tuấn",
    "staff-creator": "Thùy Dung",
    "mcp-curator": "Minh Triết",          # shares a preset voice; the local engine is not wired into the page yet
}
# Every preset a request may name, whoever is on the cast (the engine's whitelist).
POOL = ("Phạm Tuyên", "Trúc Ly", "Thùy Dung", "Ngọc Huyền", "Minh Triết", "Đoan Trang", "Adam", "Quốc Tuấn")


def _load_cast() -> None:
    """A generated team has voice/cast.json (made from its roster): it replaces the factory table above. Broken or missing = unchanged."""
    global CAST
    try:
        d = json.loads((Path(__file__).resolve().parent / "cast.json").read_text(encoding="utf-8"))["vi"]
        if isinstance(d, dict) and "lead" in d and all(isinstance(k, str) and isinstance(v, str) for k, v in d.items()):
            CAST = dict(d)
    except (OSError, ValueError, KeyError, TypeError):
        pass


_load_cast()


def installed() -> bool:
    return (HOME / "installed.txt").is_file()


def engine():
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)  # whatever the libraries print must not end up in the sound
    import soundfile
    from vieneu import Vieneu
    tts = Vieneu()
    tts.infer("Xin chào.", voice=CAST["lead"])  # the first line is slow: do it now
    out.write(b"ready\n")
    out.flush()
    for line in sys.stdin.buffer:
        sound = io.BytesIO()
        try:
            ask = json.loads(line)
            if ask["voice"] not in set(CAST.values()) | set(POOL):
                raise ValueError("unknown voice")
            soundfile.write(sound, tts.infer(ask["text"], voice=ask["voice"]), 48000, format="WAV", subtype="PCM_16")
        except Exception:
            sound = io.BytesIO()
        out.write(b"%d\n" % len(sound.getvalue()) + sound.getvalue())
        out.flush()


if __name__ == "__main__":
    if sys.argv[1:] == ["download"]:
        from vieneu import Vieneu
        known = {name for _, name in Vieneu().list_preset_voices()}
        missing = set(CAST.values()) - known
        sys.exit(f"Missing voices: {sorted(missing)}" if missing else 0)
    engine()
