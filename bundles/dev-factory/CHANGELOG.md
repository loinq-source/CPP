# Changelog

## 1.0.0

- Page: the Send button is an icon inside the chat box (right), next to the paperclip and a new "@" button that opens the mention list. Name labels in 3D no longer jump when the camera moves (fixed layout, whole-pixel positions); they show the first name only, the full name and title on hover, the detail card on click. The team-activity hover shows each person's messages and tasks (`team_dispatch.task_counts`). Skills can be added from a file ("+ From file" or drop a file; reviewed in the editor before saving; up to 80 KB). People are drawn as jointed humanoids (two-bone IK arms and legs, breathing, blinking, typing, gestures while talking, walking to the water cooler with a non-sliding gait). New Agent dialog (menu): per person name, character, age, gender, outfit colour, height and build; stored in `.chat/agents.json` (`POST /api/agent`, every field validated), never in the team release; the chat and `.chat/language.md` follow the new names.

- `run-team.sh voice-vi` does nothing (and downloads nothing) when the Vietnamese voices are already installed on this computer.

- Chat attachments: a paperclip button in the chat box (bottom left) and drag and drop of files or pictures into the chat; files wait in the box with a preview and are sent with the Send button (text optional; up to 5 files, 8 MB each; paste works too). Pictures show inline, other files as downloads. The Lead receives the local paths as data. Teammates can show a picture or hand over a file with `say` (`files`: paths inside `results/` only; secrets refused). Files live in `.chat/files`, are served only with the run token (`/api/file`, nosniff, sandboxed, no SVG/HTML rendering) and are cleared with the chat.

- New teammate `dispatcher` (Quân), added by the user's decision: the team is now the Lead plus 8 teammates (the R06 text says 7). It splits the work, records the cheapest enough model per task (reading, scanning, lookups, summaries and formatting are pinned to `haiku`, see `config/model-policy.json`), opens and closes each teammate's capabilities (`write`, `bash`, `web`) only after the Lead's `approve`, and hands the Lead a dossier. A capability closes by itself when the task completes (quality gate), when the teammate idles, or after its time limit. Hook `guard_grants.py` enforces who may run which command and blocks closed capabilities; the P0 guards cannot be opened. Skills `work-dispatch`, `cost-and-access`; script `scripts/team_dispatch.py`; the page shows each person's model and open capabilities.

- Office manners: the team is a named cast (4 women, 4 men, each with an age, a character and a way of speaking; table in `.claude/languages/*.md`), talks like real colleagues with proper forms of address, and the user is "Sếp tổng" (Boss / 社長) in the chat, the 3D/2D scene and the greetings. Personality is only a voice: evidence, security rules and the PASSED/FAILED/BLOCKED labels do not bend.

- Team memory hardening (from an independent review): titles in any alphabet stay distinct, bounded inbox (200 files, 20 KB each), `source` and unknown fields are checked, rejected secrets are redacted on disk, superseded notes cannot be revived by a new note, Vietnamese/Japanese instruction patterns, homoglyph and zero-width tricks are normalised before scanning.

- Team memory: lessons are kept in `results/memory/` so the team improves the longer it works. Teammates drop short notes in `inbox/`; the Lead runs `scripts/team_memory.py ingest`, which rejects secrets and instruction-like text, merges repeats (x2, x3 = proven), keeps provenance and confidence, and rebuilds a capped `MEMORY.md` index that CLAUDE.md loads. Nothing is ever deleted (outdated notes are marked superseded). The page shows a memory count pill (`/api/memory`, titles only).

- Changing the language no longer posts a chat message (it used to wake the Lead for nothing): the page switches at once and the Lead is told in one line with the user's next message.
- Chat: long messages are clipped to 6 lines with a "Show more / Show less" button (kept open across refreshes); the voice button now reads only the key points (first 1-3 sentences, no code, links or tables), not the whole reply.
The version number stays 1.0.0 on purpose (user decision); the installer replaces the files when the content differs. Newest changes first:
- One question only, Enter = yes: "may Claude access the whole computer so the team can work? [Y/n]". The Manager asks it once and tells `run-team.sh` (`AGENT_TEAM_CONSENTED=1`), so the old trial warning and the second question are gone; started directly, `run-team.sh` asks it itself and does not start without a terminal.
- `run-team.sh`: a one-line language choice (Enter = the remembered language; `--vi/--en/--ja` skip it) and every message of the script now follows the language (it used to translate only one question and left the rest in English).
- Japanese voices from VOICEVOX: `./run-team.sh voice-ja` checks the VOICEVOX engine you run on this computer (we download nothing), lists the cast voices found, prints the credit lines (`VOICEVOX:<character>`) and registers it; the Manager's `voice` check for `ja` follows. `voice/voice_ja.py` has the same engine protocol as the Vietnamese one, accepts only a loopback engine address, and was tested against a fake engine, not a real VOICEVOX.
- One consent only: run-team.sh asks "may this team access the whole computer?" (y/N); install, update and repair ask nothing.
- Fix: run-team.sh under Git Bash no longer rewrites the /run-team prompt or the chat folder paths (the Lead now starts the skill and the chat files land in the team folder).
- Voice on/off button (browser speech, new Lead replies only).
- Fix: hooks and chat server read/write UTF-8 on Windows (non-ASCII chat no longer garbled; the Lead receives the user message).
- Settings window: clear message when the page cannot reach the team server (session closed).
- 2D mode (floor plan) next to 3D; fixes: link dot position, bubble placement; note on preloaded Skills; verified against a real Claude Code session.
- Language switch on the web page (vi/en/ja): page, role names and the team (Lead and teammates, via a [LANGUAGE] notice) follow the chosen language; settings window shows loading/error states.
- Office-style web page (light theme, 3D office), per-agent settings: Skills and MCP can be switched on/off (guard_config.py hook enforces; role Skill rule enforced).
- Team web page (localhost chat + 3D office), run-team.sh opens Claude with /run-team, voice vi/en, quality gate hook.
- Seed: Main Session instructions, 7 teammate definitions, 11 foundation Skills, workflows, validator.
