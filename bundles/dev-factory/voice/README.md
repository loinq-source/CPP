# Voice (VieNeu-TTS, local)

Status: **vi/en engine implemented and smoke-tested on Windows (offline). Japanese: no engine (deferred, not faked).**

| Locale | Engine | State |
|---|---|---|
| vi | VieNeu-TTS v3-Turbo via `vieneu==3.8.7` | installed by `./run-team.sh voice-vi` |
| en | same engine (its En–Vi code-switching) | English voice quality NOT_RUN |
| ja | none | DEFERRED |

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
