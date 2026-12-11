# Installation

Prerequisites: macOS (target), Python >= 3.10, bash, Git, Claude Code CLI signed in. No sudo.

1. Obtain a **complete Installer release** (contains `bundles/dev-factory` and `bundle.lock.json`). A plain checkout of `main` is for development; run `python3 packaging/build_installer.py` first.
2. `bash install.sh` → choose language → `[1] Setup`. Read the preview; nothing is written until you confirm.
3. Setup verifies the bundle (digest, structure, secrets, signature), installs the Manager, stages the release, creates the instance venv, compiles the profile, and runs health checks.
4. Result is `READY` only if all required checks passed. Otherwise the evidence file under `~/.claude/agent-team/logs/` lists each check; fix the cause and run Setup again (idempotent) or `[4] Repair`.

Unsigned (development) bundles are refused unless `AGENT_TEAM_ALLOW_UNSIGNED=1` is set explicitly; the Setup menu shows a warning.
Not touched: `~/.claude/settings.json`, `CLAUDE.md`, existing agents/skills, credentials. A name clash for the adapter skill or the Desktop shortcut is reported and left alone.
If `CLAUDE_CONFIG_DIR` points elsewhere, or `~/.claude` is a symlink, Setup stops and tells you instead of choosing a target.
