# Voice (local engines)

Status: **vi/en: VieNeu-TTS, implemented and smoke-tested on Windows (offline). ja: VOICEVOX (a program you run yourself), tested against a fake local engine only, not against a real VOICEVOX.**

| Locale | Engine | State |
|---|---|---|
| vi | VieNeu-TTS v3-Turbo via `vieneu==3.8.7` | installed by `./run-team.sh voice-vi` |
| en | same engine (its En–Vi code-switching) | English voice quality NOT_RUN |
| ja | VOICEVOX (separate program, talked to over `127.0.0.1`) | registered by `./run-team.sh voice-ja` |

## Install (one confirmation, then it downloads)
`./run-team.sh voice-vi` lists what it will fetch, asks `[y/N]` once, then installs into
`~/.claude/agent-team/teams/dev-factory/models/voice-vi` (override: `AGENT_TEAM_VOICE_HOME`):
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

## Japanese: VOICEVOX
VOICEVOX is a separate program. We download nothing and install nothing for it; you start it, and `voice_ja.py` talks to it over HTTP.

1. Start VOICEVOX with any one of: the app ([voicevox.hiroshiba.jp](https://voicevox.hiroshiba.jp/)), Docker (`docker run --rm -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest`), or the engine alone ([VOICEVOX/voicevox_engine](https://github.com/VOICEVOX/voicevox_engine)). It listens on `127.0.0.1:50021`.
2. Run `bash run-team.sh voice-ja`. It asks the engine for its version and speakers, checks the cast, prints the credit line and writes `models/voice-ja/installed.txt`. The Manager's `voice` check for Japanese turns PASSED once that file exists. If the engine does not answer, nothing is written and the command explains how to start it.
3. Try one: `python3 voice/voice_ja.py say lead "おはようございます" out.wav`.

Engine mode (`python3 voice/voice_ja.py`, no arguments) has the same protocol as `voice_vi.py`: one JSON line `{"voice": <character>, "text": ...}` in, the byte length and then WAV bytes out (0 = no sound).

**Cast** (matches `.claude/languages/ja.md`; the default engine has few male voices, so some roles share one): lead 九州そら, research 冥鳴ひまり, skill 白上虎太郎, architect 青山龍星, backend 玄野武宏, frontend 春日部つむぎ, QA 波音リツ, release 青山龍星, dispatcher 剣崎雌雄, MCP curator 白上虎太郎. The "normal" style (ノーマル / ふつう) is used. A character your engine lacks falls back to another voice, so the team is never silent; `voice-ja` lists what is missing.

**Rules:** the engine address must be on this computer (`http://127.0.0.1:PORT` or `localhost`; anything else is refused), requests never go through a proxy, a line is cut at 600 characters, and only text the user asked to speak is sent.

**Licence:** using VOICEVOX voices **requires a credit**, for example `VOICEVOX:九州そら`, and each character has its own terms ([voicevox.hiroshiba.jp/term](https://voicevox.hiroshiba.jp/term/)). The engine is dual licensed (LGPL v3, or a separate licence). `voice-ja` prints the credit lines for the voices it found.

**Not verified:** a real VOICEVOX engine (the character names and style names are those of the default engine and are looked up by name at run time, never by a fixed id), how it sounds, and playback inside the team session. Like Vietnamese, it is not wired to the page's "Voice" button, which uses the browser's own voices.
