#!/usr/bin/env python3
"""Japanese voices from VOICEVOX, running on this computer (the text never leaves it).

  ./run-team.sh voice-ja        install the voice pack (VOICEVOX Core + 11 voices, about 150 MB) after one confirmation
  ./run-team.sh voice-ja app    or use the VOICEVOX app / engine you already run (we download nothing)
  python3 voice/voice_ja.py say <role> "<text>" out.wav     speak one line to a WAV file (to try a voice)

Two ways to get Japanese voices, same engine protocol:
  - the pack (default): VOICEVOX Core runs inside this computer's own Python environment in models/voice-ja (no app to start). The pack is
    the official VOICEVOX Core 0.17.1 wheel, its ONNX Runtime, the Open JTalk dictionary and two voice models: Nemo (n0.vvm: 6 female and
    3 male voices) and 4.vvm (玄野武宏, 剣崎雌雄). Every download is pinned by size and SHA-256 and verified before it is used.
  - the app: VOICEVOX started by you; it listens on 127.0.0.1:50021 by default (override: AGENT_TEAM_VOICEVOX_URL, loopback only).
    This file only talks to it over HTTP.

Protocol of the engine mode (this same file started without arguments): same as voice_vi.py. One JSON line in
({"voice": <character>, "text": ...}), one line with the byte length out, then the WAV bytes (length 0 = no sound).
Only text that the caller asks to speak is ever sent here; workspace content and secrets never are.

Licence: the VOICEVOX voice-model terms allow commercial and non-commercial use and redistribution but require a credit
("VOICEVOX Nemo" for the Nemo voices, "VOICEVOX:<character>" for a named character) and forbid reverse engineering; anyone you pass the
audio to is bound by the same terms (https://github.com/VOICEVOX/voicevox_vvm, TERMS.txt). Core code is MIT.
"""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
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


HOME = Path(os.environ.get("AGENT_TEAM_VOICE_HOME") or _default_home("voice-ja"))
DEFAULT_URL = "http://127.0.0.1:50021"
MAX_CHARS = 600
# Preferred style of a character, in order; otherwise its first style.
STYLES = ("ノーマル", "ふつう")
# role -> VOICEVOX character, matched to the cast in .claude/languages/ja.md (the lead is the main session). The default engine has
# only a few male voices, so some teammates share one, exactly as in the Vietnamese cast.
CAST = {
    "lead": "青山龍星",                  # male (the Lead's voice is male, and faster: see SPEED); shares with two teammates here
    "research-agent": "冥鳴ひまり",       # 女性 30, precise
    "skill-engineer": "白上虎太郎",       # 男性 26, quiet
    "team-architect": "青山龍星",         # 男性 38, serious
    "backend-engineer": "玄野武宏",       # 男性 32, frank
    "frontend-engineer": "春日部つむぎ",   # 女性 25, lively
    "qa-validator": "波音リツ",           # 女性 29, strict
    "release-engineer": "青山龍星",       # 男性 28, calm
    "dispatcher": "剣崎雌雄",            # 男性 33, even-handed
    "staff-creator": "春日部つむぎ",
    "mcp-curator": "白上虎太郎",          # 男性 33, shares a voice
}


# ---------------------------------------------------------------------------------------------------------------------------
# The pack: VOICEVOX Core (pinned) + 11 voices, installed into HOME. Sizes and SHA-256 were taken from the official release pages.
CORE = "0.17.1"
GH = "https://github.com/VOICEVOX"
PACK = {
    "wheels": {   # (sys.platform, machine) -> (file, sha256, size)
        ("darwin", "x86_64"): ("voicevox_core-0.17.1-cp310-abi3-macosx_10_12_x86_64.whl", "3ce7429d88482a6554b1005bcfe53359df6234666c78a6ea29dbc818a70a7120", 1619413),
        ("darwin", "arm64"): ("voicevox_core-0.17.1-cp310-abi3-macosx_11_0_arm64.whl", "1c3a1c01aa41e560f704c4888d3fb93bf1ee1393cc5ee8417e2a6bd8ca26e2ef", 1604204),
        ("linux", "x86_64"): ("voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl", "82f50527485c938381fb42c5959b0ae0decb8f6d6885ca8cf408ca0762f47013", 1864660),
        ("linux", "aarch64"): ("voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_aarch64.whl", "42b41ac52cefb6736b3c7cffa74884f4d04ce6463a62ad528b6f7394ed348182", 1882636),
        ("win32", "amd64"): ("voicevox_core-0.17.1-cp310-abi3-win_amd64.whl", "faaac91e7b19c32d60fcbd4f38b91681e576ec3de01330aa3f37c33ae05db6d1", 2022868),
    },
    "onnxruntime": {   # same keys -> (file, sha256, size); all from VOICEVOX/onnxruntime-builder, tag voicevox_onnxruntime-1.23.2
        ("darwin", "x86_64"): ("voicevox_onnxruntime-osx-x86_64-1.23.2.tgz", "48d86ebd4a588e179c3e7e91741c76b5cf7606b30fd250eee2cf62857e8fca0e", 6616066),
        ("darwin", "arm64"): ("voicevox_onnxruntime-osx-arm64-1.23.2.tgz", "010bdb42fefb4ca73429c0d8d3df2cb20a3b6ca0affebac3c05dc450b9fe338d", 5697683),
        ("linux", "x86_64"): ("voicevox_onnxruntime-linux-x64-1.23.2.tgz", "0860cfbd5a80201b1bf95cae13ca2db8dc01f32f5674cc8193146047a9212fdb", 8214849),
        ("linux", "aarch64"): ("voicevox_onnxruntime-linux-arm64-1.23.2.tgz", "02cf370ce89c80b3ca7e0d7ab01f2bda89f9325975957e744e0cb684dd364901", 7313378),
        ("win32", "amd64"): ("voicevox_onnxruntime-win-x64-1.23.2.tgz", "1bf9635d1c0ffd4e7345e0f628cecbabde65782c73c5051d52a52e7edf7ce11c", 5414881),
    },
    "dict": ("open_jtalk_dic_utf_8-1.11.tar.gz", "33e9cd251bc41aa2bd7ca36f57abbf61eae3543ca25ca892ae345e394cb10549", 23643819,
             "https://downloads.sourceforge.net/project/open-jtalk/Dictionary/open_jtalk_dic-1.11/open_jtalk_dic_utf_8-1.11.tar.gz"),
    "vvms": [("n0.vvm", "f9793559a0ecad1622c15e68674860d7d00ce2736cf02b3f46b083e989c74ec7", 75175864),
             ("4.vvm", "716d2900f6b93ba22119af0e236c32fdbf6fea81c519b5d4830afcb2db349522", 59304904)],
}
URLS = {"wheel": GH + "/voicevox_core/releases/download/" + CORE + "/", "ort": GH + "/onnxruntime-builder/releases/download/voicevox_onnxruntime-1.23.2/",
        "vvm": GH + "/voicevox_vvm/releases/download/" + CORE + "/"}
# role -> voice of the pack (name as the models report it). 5 female + 5 male, all different.
CAST_CORE = {
    "lead": "男声1", "research-agent": "女声2", "skill-engineer": "女声1", "team-architect": "男声2", "backend-engineer": "玄野武宏",
    "frontend-engineer": "女声3", "qa-validator": "女声4", "release-engineer": "男声3", "dispatcher": "剣崎雌雄", "mcp-curator": "女声5", "staff-creator": "女声1",
}
CREDIT_NEMO = "VOICEVOX Nemo"
# Every voice a request may name (the whitelist), whoever is on the cast: all of the pack and all of the app's characters.
POOL_CORE = ("女声1", "女声2", "女声3", "女声4", "女声5", "女声6", "男声1", "男声2", "男声3", "玄野武宏", "剣崎雌雄")
POOL_APP = ("青山龍星", "冥鳴ひまり", "白上虎太郎", "玄野武宏", "春日部つむぎ", "波音リツ", "剣崎雌雄")
# Speaking speed per role (VOICEVOX speedScale, 1.0 = normal). The Lead talks at a brisk, natural conversational pace (1.25), not like reading text aloud.
SPEED = {"lead": 1.25}


def _load_cast() -> None:
    """A generated team has voice/cast.json (written by generate_team.py from its roster): it replaces the factory tables above.
    A broken or missing file leaves the tables as they are."""
    global CAST, CAST_CORE, SPEED
    try:
        d = json.loads((Path(__file__).resolve().parent / "cast.json").read_text(encoding="utf-8"))
        app, core, spd = d["ja_app"], d["ja_core"], d.get("speed", {})
        ok = all(isinstance(m, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in m.items()) for m in (app, core))
        if ok and "lead" in app and "lead" in core:
            CAST, CAST_CORE = dict(app), dict(core)
            SPEED = {k: float(v) for k, v in spd.items() if isinstance(v, (int, float))}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass


def clamp_speed(v) -> float:
    try:
        return min(2.0, max(0.5, float(v)))
    except (TypeError, ValueError):
        return 1.0


def credit_for(names) -> str:
    """The credit line for the voices that are used: one line for all Nemo voices, one per named character."""
    named = sorted({n for n in names if not n.startswith(("女声", "男声"))})
    parts = ([CREDIT_NEMO] if any(n.startswith(("女声", "男声")) for n in names) else []) + ["VOICEVOX:" + n for n in named]
    return ", ".join(parts)


_load_cast()


def plat_key():
    m = platform.machine().lower()
    m = {"x86_64": "x86_64", "amd64": "amd64", "arm64": "arm64", "aarch64": "aarch64"}.get(m, m)
    k = (sys.platform if not sys.platform.startswith("linux") else "linux", m)
    if k == ("win32", "x86_64"):
        k = ("win32", "amd64")
    return k


def pack_plan() -> list:
    """[(label, file, size, url, sha256)] for this computer; raises RuntimeError when the pack has no build for it."""
    k = plat_key()
    if k not in PACK["wheels"]:
        raise RuntimeError(f"no VOICEVOX Core build for {k[0]} {k[1]}")
    w, o, d = PACK["wheels"][k], PACK["onnxruntime"][k], PACK["dict"]
    return ([("VOICEVOX Core " + CORE + " (Python wheel)", w[0], w[2], URLS["wheel"] + w[0], w[1]),
             ("ONNX Runtime 1.23.2 (VOICEVOX build)", o[0], o[2], URLS["ort"] + o[0], o[1]),
             ("Open JTalk dictionary 1.11", d[0], d[2], d[3], d[1])]
            + [("Voice model " + f, f, z, URLS["vvm"] + f, h) for f, h, z in PACK["vvms"]])


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, dest: Path, sha: str, size: int) -> None:
    """Download to dest and verify size and SHA-256; a wrong file is deleted. curl first (it has the system's certificates), then urllib."""
    if dest.is_file() and sha256_file(dest) == sha:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    ok = False
    if shutil.which("curl"):
        ok = subprocess.run(["curl", "-fL", "--retry", "2", "--silent", "--show-error", "-o", str(part), url]).returncode == 0
    if not ok:
        try:
            with urllib.request.urlopen(url, timeout=120) as r, open(part, "wb") as f:   # noqa: S310 (https URLs pinned above)
                shutil.copyfileobj(r, f)
            ok = True
        except (OSError, urllib.error.URLError):
            ok = False
    if not ok or not part.is_file():
        part.unlink(missing_ok=True)
        raise RuntimeError(f"download failed: {url}")
    if part.stat().st_size != size or sha256_file(part) != sha:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{dest.name}: size or SHA-256 does not match the pinned value; deleted")
    part.replace(dest)


def safe_extract(tgz: Path, to: Path) -> None:
    """Extract a .tar.gz without letting a member leave the folder or create a link."""
    to.mkdir(parents=True, exist_ok=True)
    root = to.resolve()
    with tarfile.open(tgz) as t:
        for m in t.getmembers():
            if m.issym() or m.islnk():
                continue                                   # libraries are plain files; a link is skipped, never followed
            dest = (to / m.name).resolve()
            if m.isdev() or not (dest == root or str(dest).startswith(str(root) + os.sep)):
                raise RuntimeError(f"unsafe path in archive: {m.name}")
            t.extract(m, to)


def venv_python() -> Path:
    for q in (HOME / "venv" / "bin" / "python", HOME / "venv" / "Scripts" / "python.exe"):
        if q.is_file():
            return q
    return HOME / "venv" / "bin" / "python"


def core_ready() -> bool:
    return (HOME / "core" / "installed.json").is_file() and venv_python().is_file()


def install(say=print) -> int:
    """Install the pack into HOME: downloads (verified), venv, wheel, ONNX Runtime, dictionary, voice models. Idempotent."""
    try:
        plan = pack_plan()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 2
    core = HOME / "core"
    dl = core / "downloads"
    for label, f, size, url, sha in plan:
        say(f"  {label} ({size / 1048576:.1f} MB)")
        fetch(url, dl / f, sha, size)
    py = venv_python()
    if not py.is_file():
        subprocess.check_call([sys.executable, "-m", "venv", str(HOME / "venv")])
        py = venv_python()
    wheel = dl / plan[0][1]
    subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--no-deps", "--only-binary", ":all:", "--force-reinstall", str(wheel)])
    ort_dir, dic_dir, vvm_dir = core / "onnxruntime", core / "dict", core / "vvms"
    for d in (ort_dir, dic_dir):
        shutil.rmtree(d, ignore_errors=True)
    safe_extract(dl / plan[1][1], ort_dir)
    safe_extract(dl / plan[2][1], dic_dir)
    vvm_dir.mkdir(parents=True, exist_ok=True)
    for f, _h, _z in PACK["vvms"]:
        shutil.copyfile(dl / f, vvm_dir / f)
    (core / "installed.json").write_text(json.dumps({"core": CORE, "vvms": [f for f, _h, _z in PACK["vvms"]], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}), encoding="utf-8")
    shutil.rmtree(dl, ignore_errors=True)                                   # the verified copies are in place; the downloads are not kept
    # prove it: load the engine and speak one word with the lead's voice
    r = subprocess.run([str(py), str(Path(__file__).resolve()), "selftest"], capture_output=True, text=True)
    if r.returncode != 0:
        print((r.stderr or r.stdout).strip()[-400:], file=sys.stderr)
        return 3
    (HOME / "installed.txt").write_text(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n", encoding="utf-8")
    say("Credit when you use these voices: " + credit_for(set(CAST_CORE.values())))
    return 0


class Core:
    """VOICEVOX Core in this process (run with the pack's own Python)."""

    def __init__(self):
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        core = HOME / "core"
        lib = next(iter(sorted((core / "onnxruntime").rglob(Onnxruntime.LIB_RECOMMENDED_VERSIONED_FILENAME))), None)
        dic = next(iter(sorted((core / "dict").rglob("sys.dic"))), None)
        if lib is None or dic is None:
            raise RuntimeError("the voice pack is incomplete; run ./run-team.sh voice-ja again")
        self.syn = Synthesizer(Onnxruntime.load_once(filename=str(lib)), OpenJtalk(str(dic.parent)))
        self.ids = {}
        for f in sorted((core / "vvms").glob("*.vvm")):
            with VoiceModelFile.open(str(f)) as m:
                self.syn.load_voice_model(m)
                for sp in m.metas:
                    st = next((x for x in sp.styles if norm(x.name) in STYLES), sp.styles[0] if sp.styles else None)
                    if st is not None:
                        self.ids[norm(sp.name)] = st.id

    def tts(self, character: str, text: str, speed: float = 1.0) -> bytes:
        text = text.strip()[:MAX_CHARS]
        sid = self.ids.get(norm(character))
        if not text or sid is None:
            return b""
        if clamp_speed(speed) == 1.0:
            return self.syn.tts(text, sid)
        q = self.syn.create_audio_query(text, sid)
        q.speed_scale = clamp_speed(speed)
        return self.syn.synthesis(q, sid)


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


def synth(text: str, style_id: int, speed: float = 1.0) -> bytes:
    text = text.strip()[:MAX_CHARS]
    if not text:
        return b""
    q = call(f"/audio_query?text={urllib.parse.quote(text)}&speaker={int(style_id)}", "POST", b"")
    if clamp_speed(speed) != 1.0:
        q = json.dumps({**json.loads(q), "speedScale": clamp_speed(speed)}).encode()
    return call(f"/synthesis?speaker={int(style_id)}", "POST", q)


def voice_for(ids: dict, character: str):
    """The style id of a character; a character this engine lacks falls back to another so the team is never silent."""
    if character in ids:
        return ids[character]
    return next(iter(ids.values()), None)


def engine_core():
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)   # whatever the libraries print must not end up in the sound
    core = Core()
    core.tts(CAST_CORE["lead"], "はい。")   # the first line is slow: do it now
    out.write(b"ready\n")
    out.flush()
    for line in sys.stdin.buffer:
        sound = b""
        try:
            ask = json.loads(line)
            if ask["voice"] not in set(CAST_CORE.values()) | set(POOL_CORE):
                raise ValueError("unknown voice")
            sound = core.tts(ask["voice"], ask["text"], ask.get("speed", 1.0))
        except Exception:
            sound = b""
        out.write(b"%d\n" % len(sound) + sound)
        out.flush()


def engine():
    if core_ready():
        return engine_core()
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
            if ask["voice"] not in set(CAST.values()) | set(POOL_APP):
                raise ValueError("unknown voice")
            sid = voice_for(ids, ask["voice"])
            sound = synth(ask["text"], sid, ask.get("speed", 1.0)) if sid is not None else b""
        except Exception:
            sound = b""
        out.write(b"%d\n" % len(sound) + sound)
        out.flush()


def check() -> int:
    if core_ready():
        r = subprocess.run([str(venv_python()), str(Path(__file__).resolve()), "selftest"], capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip())
        return r.returncode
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
    if core_ready():
        try:
            import voicevox_core  # noqa: F401
        except ImportError:        # started with another Python: run the same line with the pack's own
            return subprocess.call([str(venv_python()), str(Path(__file__).resolve()), "say", role, text, path])
        wav = Core().tts(CAST_CORE.get(role, CAST_CORE["lead"]), text, SPEED.get(role, 1.0))
        Path(path).write_bytes(wav)
        return 0 if wav else 1
    ids = resolve(speakers())
    sid = voice_for(ids, CAST.get(role, CAST["lead"]))
    if sid is None:
        print("VOICEVOX has none of the cast voices", file=sys.stderr)
        return 1
    wav = synth(text, sid, SPEED.get(role, 1.0))
    Path(path).write_bytes(wav)
    return 0 if wav else 1


def selftest() -> int:
    """Run with the pack's Python: load the engine and speak one word with every voice of the cast."""
    c = Core()
    missing = sorted({v for v in CAST_CORE.values() if v not in c.ids})
    if missing:
        print("voices missing from the pack: " + ", ".join(missing), file=sys.stderr)
        return 1
    for v in sorted(set(CAST_CORE.values())):
        if not c.tts(v, "テストです。"):
            print("no sound for " + v, file=sys.stderr)
            return 1
    print(f"VOICEVOX Core {CORE}: {len(set(CAST_CORE.values()))} cast voices work. Credit: " + credit_for(set(CAST_CORE.values())))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["selftest"]:
        sys.exit(selftest())
    if a == ["install"]:
        sys.exit(install())
    if a == ["plan"]:
        for label, f, size, url, sha in pack_plan():
            print(f"{label}\t{size}\t{url}")
        sys.exit(0)
    if a == ["check"]:
        sys.exit(check())
    if len(a) == 4 and a[0] == "say":
        sys.exit(say(a[1], a[2], a[3]))
    if a:
        sys.exit(__doc__)
    engine()
