# Voice (spec only — NOT implemented)

Status: **engine chosen for vi/en; nothing is downloaded, bundled or running. Japanese deferred.**

## Decision (user, 2026-12-11)
| Locale | Engine | State |
|---|---|---|
| vi | VieNeu-TTS | CHOSEN; model licence + pin still to verify before any download |
| en | VieNeu-TTS (its En–Vi code-switching) | CHOSEN; English voice quality NOT_RUN |
| ja | none | DEFERRED → NEED_CONFIRM. No Japanese engine is faked; Japanese UI text works, voice is off |

## Facts found (web search, secondary sources — verify on the model's own page)
- VieNeu-TTS is described as offline; recent releases run on CPU through ONNX Runtime.
- Licence depends on the **model**: VieNeu-TTS 0.5B = Apache 2.0; VieNeu-TTS-0.3B = CC BY-NC 4.0 (non-commercial); v2/v3 Turbo have their own licence texts that were NOT read.

## Before any implementation (each needs your explicit OK)
1. Pick the exact model and read its licence; record version and sha256 (pinned, never "latest").
2. Approve the download (third-party dependency + model size) and where it lives: instance `models/` dir, removed on uninstall.
3. Run it on the target Mac to measure latency and quality; until then the Manager's `voice` check stays `CONFIG_REQUIRED`.

## Design constraints
Only text the user asked to speak goes to the engine, never workspace content or secrets; voice failure must never block text mode; no network at runtime.
