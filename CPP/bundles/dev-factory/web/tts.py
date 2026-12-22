#!/usr/bin/env python3
"""Local voices for the page's Voice button: the engines installed by `run-team.sh voice-vi` (VieNeu-TTS, for vi and en) and
`run-team.sh voice-ja` (VOICEVOX Core). Stdlib only. The page never gets a file path or a command: it names a chat message that is
already in the log (and a language); this module speaks that message's own text (or its cached translation), with the voice of
the teammate who wrote it, and returns WAV bytes. Nothing leaves this computer. Without an installed engine `available()` is
empty and the page has no sound (the browser's own voices are never used)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOICE_DIR = ROOT / "voice"
MAX_CHARS = 420
VI_MALE = {"Phạm Tuyên", "Minh Triết", "Adam", "Quốc Tuấn"}
VI_FEMALE = {"Trúc Ly", "Thùy Dung", "Ngọc Huyền", "Đoan Trang"}
SAMPLE = {"vi": "Giọng nói đã bật. Xin chào sếp tổng.", "en": "Voice is on. Hello, Boss.", "ja": "音声をオンにしました。社長、おはようございます。"}
_lock = threading.Lock()
_engines: dict = {}
_cache: dict = {}


def _load(name: str):
    import importlib.util
    f = VOICE_DIR / f"{name}.py"
    if not f.is_file():
        return None
    spec = importlib.util.spec_from_file_location("tts_" + name, f)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception:
        return None
    return mod


def _vi_python(mod) -> Path | None:
    for q in (mod.HOME / "venv" / "bin" / "python", mod.HOME / "venv" / "Scripts" / "python.exe"):
        if q.is_file():
            return q
    return None


def kind_for(lang: str) -> str:
    return "ja" if lang == "ja" else "vi"          # English uses the same engine as Vietnamese (code-switching)


def available() -> dict[str, bool]:
    out = {"vi": False, "en": False, "ja": False}
    vi = _load("voice_vi")
    if vi and vi.installed() and _vi_python(vi):
        out["vi"] = out["en"] = True
    ja = _load("voice_ja")
    try:
        if ja and ja.core_ready():
            out["ja"] = True
    except Exception:
        pass
    return out


# Said aloud: the gist, not the message. Greetings, the filler at the start of a line, file paths, ids and asides are dropped; a long message becomes its first
# sentence plus the sentence that asks for something or reports the result, in about 170 characters. The chat itself always shows the whole text.
GIST_MAX = 170
OPENERS = [re.compile(x, re.IGNORECASE) for x in (
    r"^\s*(?:(?:dạ|vâng|ok|okay|à|ừ|ờ)[\s,!.]+)*(?:(?:thưa\s+)?(?:sếp\s+tổng|sếp|anh|chị|em|mọi\s+người|cả\s+nhà)\s+(?:ơi|nhé|ạ)[\s,!.]*)?",
    r"^\s*(?:(?:hi|hello|hey|okay|ok|sure|right)[\s,!.]+)+(?:boss|everyone|team|all)?[\s,!.]*",
    r"^\s*(?:(?:はい|了解です?|社長|みなさん)[、,。!！\s]*)+")]


def _opener(s: str) -> str:
    for rx in OPENERS:
        s = rx.sub("", s, count=1)
    return s.strip(" ,;:")


KEY = re.compile(
    r"\b(?:PASSED|FAILED|BLOCKED|NEED_CONFIRM|NOT_RUN)\b|xong|hoàn\s*tất|hoàn\s*thành|lỗi|sai|thiếu|cần|duyệt|xác\s*nhận|quyết\s*định|chọn|vì\s+(?:vậy|sao)|kết\s*quả|"
    r"\b(?:done|finished|ready|error|failed|fix(?:ed)?|need|needs|please|approve|confirm|decide|result|because)\b|完了|終わ|エラー|失敗|必要|確認|承認|お願い|結果", re.IGNORECASE)


def _sentences(t: str) -> list[str]:
    return [x.strip(" -•\t") for x in re.split(r"(?<=[.!?])\s+|(?<=[。！？])\s*|\n+", t) if len(x.strip(" -•\t")) > 1]


def summary(text: str) -> str:
    """The key points to say aloud (see above): at most two sentences and about 170 characters."""
    t = re.sub(r"```[\s\S]*?```", " ", text)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"`[^`]*`", " ", t)
    t = re.sub(r"(?m)^\s*\|.*$", " ", t)
    t = re.sub(r"\([^()]{0,160}\)|（[^（）]{0,160}）", " ", t)                               # asides
    t = re.sub(r"(?:~?/)?(?:[\w.-]+/)+[\w.-]*|\b[\w-]+\.(?:md|json|py|js|glb|txt|png|jpg|sh|html|css|yml|yaml)\b", "\x00", t)      # file paths and names (marked: a line that only points to a file is dropped)
    t = re.sub(r"\b[A-Fa-f0-9]{8,}\b|\b\d{6,}\b", " ", t)                                    # ids and long numbers
    t = re.sub(r"[*#_>~|]", " ", t)
    t = re.sub(r"(?m)^\s*[-•]\s+", "", t)
    t = re.sub(r"(?<=\s)/(?=\s)", " ", t)
    t = re.sub(r"(?:trong|ở|tại|vào|in|at|into|に|へ)\s*\x00?\s*(?=[,.;!?。、]|(?:và|rồi|thì|nhưng|and|but)\b)", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    sents = []
    for s in _sentences(t):
        pointer = "\x00" in s and len(s.replace("\x00", "").strip()) < 60      # "Details are in <file>": nothing to say aloud
        s = s.replace("\x00", " ").strip()
        s = _opener(s) if not sents else s
        if len(re.sub(r"\W", "", s)) > 2 and not pointer:
            sents.append(re.sub(r"\s+", " ", s))
    if not sents:
        return re.sub(r"\s+", " ", t.replace("\x00", " ")).strip()[:GIST_MAX]
    out = [sents[0]]
    if len(sents) > 1 and len(" ".join(out)) < GIST_MAX - 25:
        rest = sents[1:]
        pick = next((s for s in reversed(rest) if s.endswith(("?", "？")) or KEY.search(s)), None) or (rest[0] if len(sents[0]) < 60 else None)
        if pick and pick not in out:
            out.append(pick)
    g = " ".join(out)
    if len(g) > GIST_MAX:      # cut at a word, never in the middle of one
        g = g[:GIST_MAX].rsplit(" ", 1)[0] if " " in g[:GIST_MAX] else g[:GIST_MAX]
        g = g.rstrip(" ,;:") + ("." if not g.rstrip().endswith((".", "!", "?", "。")) else "")
    return g[:MAX_CHARS]


def split_parts(text: str) -> list[str]:
    """The summary cut into sentences (a very short one is joined to the next), so the first sound can start as soon as the first sentence is made."""
    parts = [x.strip() for x in re.split(r"(?<=[.!?])\s+|(?<=[。！？])\s*", text) if x.strip()]
    out: list[str] = []
    for x in parts:
        if out and len(out[-1]) < 10:
            out[-1] += " " + x
        else:
            out.append(x)
    return out[:6] or ([text] if text.strip() else [])


def pick_voice(kind: str, role: str, gender: str, rank: int = 0) -> tuple[str, dict]:
    """(voice name, extra request fields) for a teammate: the cast voice of the role when its gender matches the person (the Boss may
    have changed it on the page), otherwise another voice of the right gender, shared out by rank."""
    if kind == "ja":
        ja = _load("voice_ja")
        cast = dict(ja.CAST_CORE)
        male = lambda v: v.startswith("男声") or v in ("玄野武宏", "剣崎雌雄")
        pool = list(ja.POOL_CORE)
        extra = {"speed": float(ja.SPEED.get(role, 1.0))}
    else:
        vi = _load("voice_vi")
        cast = dict(vi.CAST)
        male = lambda v: v in VI_MALE
        pool = list(vi.POOL)
        extra = {}
    want_male = gender != "female"
    v = cast.get(role)
    if v and v in pool and male(v) == want_male:
        return v, extra
    same = [p for p in pool if male(p) == want_male] or pool
    return same[rank % len(same)], extra


class _Engine:
    def __init__(self, kind: str):
        mod = _load("voice_ja" if kind == "ja" else "voice_vi")
        py = Path(mod.venv_python()) if kind == "ja" else _vi_python(mod)
        env = dict(os.environ, HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", PYTHONUTF8="1", AGENT_TEAM_VOICE_HOME=str(mod.HOME))
        if kind != "ja":
            env["HF_HOME"] = str(mod.HOME / "models")      # where `run-team.sh voice-vi` downloaded the model files
        self.p = subprocess.Popen([str(py), str(VOICE_DIR / ("voice_ja.py" if kind == "ja" else "voice_vi.py"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, env=env, cwd=str(VOICE_DIR))
        timer = threading.Timer(240, self.p.kill)           # the model is loaded once at the start; it must not hang for ever
        timer.start()
        try:
            if self.p.stdout.readline().strip() != b"ready":
                raise RuntimeError("voice engine did not start")
        finally:
            timer.cancel()

    def ask(self, req: dict) -> bytes:
        timer = threading.Timer(120, self.p.kill)
        timer.start()
        try:
            self.p.stdin.write((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
            self.p.stdin.flush()
            n = int(self.p.stdout.readline().strip() or 0)
            return self.p.stdout.read(n) if n > 0 else b""
        finally:
            timer.cancel()


def synth(text: str, role: str, gender: str, lang: str, rank: int = 0) -> bytes:
    """WAV bytes ("" when no engine, an error or no sound). One engine process per kind, started on first use and kept (sound is made one line at a time)."""
    kind = kind_for(lang)
    if not available().get(lang) or not text.strip():
        return b""
    voice, extra = pick_voice(kind, role, gender, rank)
    ck = (voice, text, json.dumps(extra, sort_keys=True))
    if ck in _cache:
        return _cache[ck]
    with _lock:
        try:
            e = _engines.get(kind)
            if e is None or e.p.poll() is not None:
                e = _engines[kind] = _Engine(kind)
            wav = e.ask({"voice": voice, "text": text, **extra})
            if wav:
                if len(_cache) >= 40:
                    _cache.pop(next(iter(_cache)))
                _cache[ck] = wav
            return wav
        except (OSError, ValueError, RuntimeError):
            _engines.pop(kind, None)
            return b""


def warm() -> None:
    """Load the installed engines in the background when the page server starts, so the first spoken line does not wait about 10 s for the model."""
    for lang in ("vi", "ja"):
        if available().get(lang):
            synth("Vâng." if lang == "vi" else "はい。", "lead", "male", lang)


def stop() -> None:
    for e in list(_engines.values()):
        try:
            e.p.kill()
        except OSError:
            pass
    _engines.clear()
