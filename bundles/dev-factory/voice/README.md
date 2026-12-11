# Voice (spec only — NOT implemented)

Status: **NEED_CONFIRM / NOT_RUN**. No TTS/STT engine is bundled and none is faked.

| Item | State |
|---|---|
| Vietnamese engine | Proposed in the R06 spec: VieNeu-TTS. Licence, model size, offline use and macOS support **not verified** → NEED_CONFIRM |
| English / Japanese engine | **Undecided** → NEED_CONFIRM |
| Model download | Would be a dependency install from a third party: needs your explicit approval, pinned version + checksum |
| Runtime check | The Manager's `voice` check stays `CONFIG_REQUIRED` until an engine is chosen and verified |

Design constraints when it is built: text sent to the engine is only what the user asked to speak; no workspace content or secrets; models stored under the instance `models/` dir, removable on uninstall; failure of voice must never block text mode.
Decisions needed from you: engine for vi/en/ja, and whether downloading its model is allowed.
