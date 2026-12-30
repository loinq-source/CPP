# Architecture

```
Installer (main)                    Persistent Manager (~/.claude/agent-team/manager)
 install.sh/install.ps1 (menu) -> setup/    registry + ownership ledger + journal/lock
   menu (vi/en/ja)  ───────────────► install / update / repair / rollback / uninstall / launch / broker
 bundles/dev-factory (generated)     verifies digest + structure BEFORE anything is copied
 bundle.lock.json (digest pin)
                                    Factory release (~/.claude/agent-team/teams/dev-factory/releases/<ver>)
                                     1 Main Session (CLAUDE.md + .claude/skills/run-team) + 10 teammates + 14 skills (+ run-team)
                                     runtime/<key>/.venv   profiles/<key>/{inventory,settings}.json
                                     data/ backups/ (kept on uninstall by default)
```

- **Leader is the Main Session**, never an Agent: no leader agent file, no `leader` in the manifest. Enforced in `manager/bundle.py` and `validate_team.py`.
- **Transactions:** every created path is journaled; failure rolls back exactly those paths; a stale journal is recovered on the next run. Per-instance lock; no silent lock breaking.
- **Ownership:** uninstall/repair act only on files in the ledger with matching hashes; user-modified files are conflicts and are kept.
- **Profile compiler:** produces an inventory + ACL map and a hooks `settings.json` passed via `--settings`; it never edits the user's `settings.json`. Runtime discovery/ACL is NOT verified (P0 PoC).
- **States:** `READY` only when every required check is `PASSED` with evidence; otherwise `CONFIG_REQUIRED` / `ERROR`.
- Generated Teams are independent sources; the Factory never links into them and they never link back.

## Team folder layout (CCP style)
The Factory source is a project folder run directly with `./run-team.sh`:
`CLAUDE.md` (team rules), `.claude/agents/<role>.md` (10 teammates; frontmatter `tools`, `skills`, `model`, `color`),
`.claude/skills/<skill>/SKILL.md` (flat; `run-team` = the lead's process, `disable-model-invocation: true`),
`.claude/team.settings.json` (Agent Teams flag, permissions allow/ask/deny, hooks), `.claude/hooks/` (path/bash guards,
audit log, `check_deliverable.py` quality gate on `TaskCompleted`/`TeammateIdle`), `.claude/languages/{vi,en,ja}.md`,
`context/` (security, deletion, reporting), `results/` (the only writable output, gitignored).
`agent-team start dev-factory --workspace W` copies the verified release into `W/dev-factory/` (never overwrites; an existing
folder is reused only if its critical files equal the release) and runs `run-team.sh` there with the Manager token.
Note: per the Claude Code docs, the `skills:` field of a teammate definition is NOT applied to teammates (they load skills from project/user settings),
so per-role skill ACL is a convention checked by tests, not an enforced boundary.

## Team web page (localhost chat)
`run-team.sh` starts `web/server.py` (127.0.0.1 only, port 8787 or a free one, per-run token, opens the browser) and generates
`.chat/mcp.json` for an MCP server `chat` (`web/chat.py mcp`, tool `wait_for_message`). The user types orders on the page; the
Lead (the `/run-team` skill) stands by in `wait_for_message` and receives them; `web/chat.py hook` (Stop/PostToolUse) hands over messages
written while the lead works and shows the lead's last reply on the page. The page also lists the real events of `tool-audit.jsonl`.
The only write endpoint is `POST /api/chat` (token + matching Origin required, <= 4000 chars); there is no file or command endpoint.
Chat text is the user's request, but it cannot grant forbidden actions (P1 delete, push, secrets). The server stops when the terminal session ends.
Not verified: a real Claude session using the chat tool (only the protocol, hook and page are tested with fakes).

## Agent settings (Skills and MCP per agent)
The web page has an "Agent settings" window: for the Lead and each of the 10 teammates it lists the Skills the agent owns and the MCP servers of the session, each with an on/off switch, plus a global switch per MCP connection.
- Stored in the workspace (`.chat/config.json`, written by `web/config.py`), never in the team release. It records only what is switched OFF.
- Enforced by the PreToolUse hook `.claude/hooks/guard_config.py` (matcher `Skill|mcp__.*`) on the next tool call. The same hook enforces the role rule: a teammate may only call Skills listed in its own agent file (Claude Code does not apply the `skills:` field to teammates, so this is a real check, not a convention).
- Limits: switches can only turn things OFF. A Skill outside an agent's role cannot be added from the page; `run-team` and the Lead's `chat` MCP are locked on. MCP servers shown are those in the generated `.chat/mcp.json` (names only; commands and env values are never read or shown). The hook is a preference/role layer, so an unreadable config means "nothing switched off".
- API: `GET /api/config`, `POST /api/config` (token + matching Origin, names validated against the inventory).

## Language switch
The page header has VI / EN / 日本語. A switch (`POST /api/lang`) writes `.chat/lang.txt` and `.chat/language.md` (imported by CLAUDE.md) and writes **no chat message** (a message would wake the Lead and cost tokens). The Lead gets one `[LANGUAGE]` line prepended to the user's next real message (`chat.take`, tracked in `.chat/lang_told.txt`); the `run-team` skill tells the Lead to switch every reply and tell the teammates. The page itself (texts, role names in the 3D scene, placeholders) follows the same language. Limits: messages already written stay in the language they were written in (no machine translation), and the user's own typing is never rewritten.

## Agent settings: verified in a real Claude Code 2.1.345 session (2026-12-12)
Small `claude -p` runs in a temporary workspace with the team settings, `.chat/mcp.json` and a fake `.env` fixture:
- MCP server `chat` connected; tool `mcp__chat__wait_for_message` present; skills `run-team` + the 11 foundation skills and the 7 agents were loaded.
- Lead calling a Skill switched off on the page: blocked by `guard_config.py` ("switched off for 'lead'").
- Subagent `research-agent` calling `team-packaging`: blocked ("not one of the Skills of role 'research-agent'"), so the hook does receive `agent_type`.
- Read outside the workspace: blocked by `guard_paths.py`; an allowed Read wrote an audit event (`agent_type` null for the Lead, `research-agent` for the subagent), which the web page maps to Lead / the right desk.
- NOT verified: agent teams (interactive teammates, `TeammateIdle` / `TaskCompleted`), because they need an interactive session. LIMIT found: a Skill listed in an agent's `skills:` is preloaded into a subagent at start, so the on/off switch cannot unload it; it only blocks calling it.

## Voice chat on/off and the Windows codepage fix (1.0.6)
- Header button "Voice: on/off" (remembered in the browser). When on, each NEW Lead or teammate message is read aloud, with a different voice per person. If the local engines are installed (`run-team.sh voice-vi` = VieNeu-TTS for vi/en, `voice-ja` = VOICEVOX) the server (`web/tts.py`) makes the sound locally from a logged message (`POST /api/speak`, the page checks `GET /api/voice`) and the page plays it; otherwise the browser's own `speechSynthesis` voices are chosen by gender and language. History is never read, the user's own messages are never read, nothing leaves the computer. The first line after a start takes about 10 s (model load), later ones about 2 s. Vietnamese verified by synthesis here; how it sounds and English/Japanese quality are NOT verified by listening.
- Bug fixed: on Windows, Python reads hook/MCP stdin with the legacy codepage, but Claude Code sends UTF-8. Vietnamese/Japanese text came out garbled in the chat, and the `wait_for_message` server could fail to deliver the user's message to the Lead (no reply). Hooks and the chat server now read and write UTF-8 explicitly. Verified end to end with a real Claude Code session: the Lead waited, got a Vietnamese message posted from the page side and answered in Vietnamese. Regression tests run the hook and the MCP server under cp1252.

## Real end-to-end run (2026-12-12, Windows, Git Bash, Claude Code 2.1.345) and what it found (1.0.7)
`./run-team.sh --vi --accept-unverified-isolation -p "/run-team"` in a copy of the bundle, then a job posted through the web API:
the Lead started the `run-team` skill, called `wait_for_message`, greeted in Vietnamese, received a Vietnamese job, used `team-brief`, wrote `results/<team>/docs/brief.md`, answered in the chat; the page showed the events and the desk of the Lead.
Two bugs found and fixed: (1) Git Bash rewrote the start prompt `/run-team` into `C:/Program Files/Git/run-team`, so the Lead never ran the skill; (2) with that conversion off, env values such as the chat folder were POSIX paths (`/c/Users/...`) which Windows Python reads as `C:\c\Users\...`, so the chat files went to the wrong folder. The script now exports `C:/...` paths (`cygpath -m`) and disables the conversion.
NOT covered: interactive native agent teams (teammates as separate sessions), which need a human-attended terminal.

## One consent (1.0.8, user decision)
Install, update, repair and rollback run without a question. Removing (deleting) asks one localized y/N question (only what the installer created is removed, data is kept); deleting the data and backups too (`purge`) still needs the typed word `purge`. The single consent is asked when the team starts: "do you allow Claude to access the whole computer so the team can work? [Y/n]" (Enter = yes, 1.0.9 user decision). It is asked once: the Manager asks it and then sets `AGENT_TEAM_CONSENTED=1` for `run-team.sh`, which asks it itself only when started directly (and refuses without a terminal). `run-team.sh` also shows a one-line language choice (Enter = the remembered language) and all its messages follow the language. The text says plainly that there is no sandbox (strict isolation unverified) so the team can reach what the account can reach, and that hooks and rules are only a second layer. The consent is asked at every start and is not remembered. The install state is still not promoted to READY.

## Version number (user decision)
The team version is raised for each released build, in `version.json` and `manifest.json` (since 1.1.0, 2026-12-30), so that the update notice shows the old and the new number. A higher version is installed next to the old release, which stays for a rollback. A package with the same version but different content is still applied by Update/`start`: the Manager uninstalls the team files (keeping `data/`, `backups/`, generated Teams and files the user modified) and installs the new ones with the data reused. When the RunTeam shortcut finds a newer build it asks once, `Update now? [Y/n]` (Enter = yes); an update started from the Setup menu asks nothing. An identical package answers "already up to date"; an older version number is still refused (no downgrade).

## Team memory (the team learns while it works)

`results/memory/` is the only writable place, so memory lives there and survives updates (data is kept). Flow: a teammate writes one short note into `inbox/` with the Write tool (format in `context/memory.md`); the Lead runs `python3 scripts/team_memory.py ingest` after a job. Ingest checks every note and either accepts it into `notes/`, merges it into an existing note with the same title (`uses` +1, so repeated lessons rank higher), or moves it to `rejected/` with the reason. Rejected: secret-like values (keys, tokens, passwords, credential URLs, long random strings; the value is never stored or echoed), text that tries to instruct the team (ignore rules, disable hooks, ...), a missing or bad agent/kind/confidence, a `verified` note without a `source`, an outside or secret-looking source path, and text over 1500 characters.

`MEMORY.md` is the index (at most 40 lines / 5000 characters, most used and newest first) and is imported by `CLAUDE.md`, so the Lead starts every session with it; teammates read it before a task and open only the notes that fit. Memory is data: it cannot override `CLAUDE.md`, the security rules or the user. Nothing here deletes: `supersede` marks a note outdated and drops it from the index, the file stays (P1 policy). A rejected secret-like or instruction-like note is overwritten with a `[REDACTED]` line before it is moved to `rejected/`. Honest limits: the secret scan is pattern based (a secret in an unusual shape can pass), notes are not translated between languages, and "smarter" means the team reuses recorded lessons; the model itself is not trained.


## Realistic 3D people (web page)
`team/dev-factory/web/static/models/` holds only two base bodies (`base-male.glb`, `base-female.glb`) and the wardrobe: one GLB per piece and body (`w-<id>-m|f.glb`, skinned to the same skeleton and carrying the same body-morph keys, so clothes follow every Agent studio slider) plus `wardrobe.json` (catalogue, colours, the skin each piece hides). They are built by `team/dev-factory/tools/avatars/` with Blender 4.5 and MPFB (MakeHuman) from CC0 assets. Every difference between Agents (body, face, hair, clothes, accessories) is that Agent's own look saved by the Agent studio in `.chat/agents.json`; the base files are never changed. `web/static/vendor/avatar3d.js` is three.js r170 (MIT) + GLTFLoader + `Avatar3D` glue, bundled by `tools/avatars/web/build.sh`.
The page (`index.html`) keeps its own camera and painter's algorithm: each person is one sprite item (`avFigure`) whose depth is the person's own, drawn from an off-screen WebGL canvas with the same camera (world mirrored in x because the page's world is left-handed). Server routes `/vendor/*` and `/models/*` serve those static files behind the page token (CSP: `img-src blob: data:` for the GLB textures). No model, no WebGL or the Agent studio: the drawn figure is used instead.
The mapping from agent state to animation is in `avFigure`/`avFlags`: tool audit events (type of the latest tool call), chat lines (BLOCKED/NEED_CONFIRM/FAILED, PASSED), the existing walk/sit/rest/carry state machine (`figure`) and the speaking state. No simulated data.
