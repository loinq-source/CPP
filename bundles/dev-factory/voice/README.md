# Voice (local engines)

Status: **vi/en: VieNeu-TTS, implemented and smoke-tested on Windows (offline). ja: VOICEVOX Core 0.17.1 offline pack (10 voices, 5 female + 5 male), installed and speaking on macOS Intel; listening quality and Windows/Linux not verified.**

| Locale | Engine | State |
|---|---|---|
| vi | VieNeu-TTS v3-Turbo via `vieneu==3.8.7` | installed by `./run-team.sh voice-vi` |
| en | same engine (its En–Vi code-switching) | English voice quality NOT_RUN |
| ja | VOICEVOX Core as a library (`voicevox_core`, ONNX Runtime, Open JTalk dictionary, 2 voice models; about 150 MB) | installed by `./run-team.sh voice-ja` |

## Install (one confirmation, then it downloads)
`./run-team.sh voice-vi` lists what it will fetch, asks `[y/N]` once, then installs into
`~/.claude/agent-team/models/voice-vi` (shared by every team; a pack already installed under `teams/<id>/models/` is reused) (override: `AGENT_TEAM_VOICE_HOME`):
- PyPI: `vieneu==3.8.7`, `onnxruntime==1.23.2` (pinned; later onnxruntime versions report usage to Microsoft)
- Hugging Face: `pnnbao-ump/VieNeu-TTS-v3-Turbo`, `OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX` (about 0.6 GB on disk here)
Licences (read 2026-12-12): package Apache-2.0; both models `license: apache-2.0` on their Hugging Face metadata.
The Manager's `voice` check is PASSED only when `installed.txt` and the venv interpreter exist.

## Engine
`voice_vi.py` (started with the voice venv's Python, `HF_HUB_OFFLINE=1`): one JSON line in `{"voice","text"}`, one line with the byte length,
then WAV bytes (length 0 = no sound; unknown voice = 0). Cast: lead Phạm Tuyên, research Trúc Ly, skill Thùy Dung, architect Ngọc Huyền,
backend Minh Triết, frontend Đoan Trang, qa Adam, release Quốc Tuấn.

## Verified / not verified
- Verified: install completed, all 8 preset voices exist, engine returned valid WAV for 2 voices and refused an unknown voice.
- NOT verified: how it sounds (nobody listened), latency, English quality, macOS/Linux, playback wiring in the team session.

## Constraints
Only text the user asked to speak goes to the engine, never workspace content or secrets; voice failure must never block text mode; no network at runtime.

## Japanese: VOICEVOX Core (offline pack)
`./run-team.sh voice-ja` lists what it downloads (pinned wheel, ONNX Runtime, Open JTalk dictionary, voice models `n0.vvm` and `4.vvm`), prints the terms and credit, asks `[y/N]` once, then installs into `models/voice-ja/core/` (own venv, every file checked against a pinned SHA-256 and size). After that it works offline and needs no other program. `voice_ja.py selftest` speaks all ten voices.

**Cast** (5 female, 5 male, all different): lead 男声1 (speaks at 1.25x speed, a brisk natural conversational pace, `SPEED` in `voice_ja.py`), research 女声2, skill 女声1, architect 男声2, backend 玄野武宏, frontend 女声3, QA 女声4, release 男声3, dispatcher 剣崎雌雄, MCP curator 女声5, staff creator 女声1 (shared) (VOICEVOX:Nemo, 玄野武宏, 剣崎雌雄).

**Licence:** voice use **requires a credit** (`VOICEVOX Nemo`, `VOICEVOX:剣崎雌雄`, `VOICEVOX:玄野武宏`); commercial and non-commercial use are allowed, no reverse engineering. Terms: [voicevox.hiroshiba.jp/term](https://voicevox.hiroshiba.jp/term/). `voice-ja` prints the credit line.

**Old mode:** `./run-team.sh voice-ja app` uses a VOICEVOX app/engine you start yourself (`127.0.0.1:50021`, loopback only, no proxy, 600 characters per line). If the pack is not installed, the engine falls back to it.

Engine protocol (`python3 voice/voice_ja.py`, no arguments) is the same as `voice_vi.py`: one JSON line `{"voice": <character>, "text": ...}` in, the byte length and then WAV bytes out (0 = no sound). Try one: `python3 voice/voice_ja.py say lead "おはようございます" out.wav`.

**Not verified:** how it sounds to a listener, Windows/Linux packs (pinned but not run), playback inside the team session. Like Vietnamese, it is not wired to the page's "Voice" button.
