# Changelog

## 1.0.0
The version number stays 1.0.0 on purpose (user decision); the installer replaces the files when the content differs. Newest changes first:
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
