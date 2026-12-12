# Installation

Prerequisites: macOS (target), Python >= 3.10, bash, Git, Claude Code CLI signed in. No sudo.

1. Obtain a **complete Installer release** (contains `bundles/dev-factory` and `bundle.lock.json`). A plain checkout of `main` is for development; run `python3 packaging/build_installer.py` first.
2. `bash install.sh` → choose language → `[1] Setup`. The installer shows what it writes and installs without asking anything. The ONE question comes when you start the team: "do you confirm this team may access the whole computer to work?" (y/N). Updates and repairs ask nothing; only removing (deleting) asks you to type a word.
3. Setup verifies the bundle (digest, structure, secrets, signature), installs the Manager, stages the release, creates the instance venv, compiles the profile, and runs health checks.
4. Result is `READY` only if all required checks passed. Otherwise the evidence file under `~/.claude/agent-team/logs/` lists each check; fix the cause and run Setup again (idempotent) or `[4] Repair`.

Unsigned (development) bundles are refused unless `AGENT_TEAM_ALLOW_UNSIGNED=1` is set explicitly; the Setup menu shows a warning.
Not touched: `~/.claude/settings.json`, `CLAUDE.md`, existing agents/skills, credentials. A name clash for the adapter skill or the Desktop shortcut is reported and left alone.
If `CLAUDE_CONFIG_DIR` points elsewhere, or `~/.claude` is a symlink, Setup stops and tells you instead of choosing a target.

## Windows (branch `windows-ci`)

Status: installs and manages the Factory; **cannot reach READY** (isolation is BLOCKED on every OS until the sandbox PoC passes), so `start` refuses.

Prerequisites: Windows 10/11, **Python >= 3.10**, **Git for Windows** (its `bash.exe` runs `run-team.sh`; the WSL launcher in System32 is never used; override with `AGENT_TEAM_BASH`), Claude Code signed in. Do not run as Administrator (Setup refuses).

1. Open a normal PowerShell in the release folder and run `powershell -ExecutionPolicy Bypass -File .\install.ps1` (same menu as `install.sh`).
2. Manager CLI: `%USERPROFILE%\.claude\agent-team\manager\bin\agent-team.cmd status dev-factory`.
3. One Desktop shortcut `RunTeam` starts the team directly (workspace choice, the single access question, then Claude with `/run-team`); it also picks up a newer build from the installer folder without asking. The old menu is still available as `agent-team menu dev-factory`. The installer menu has `[6] Language`; the language you choose is stored with the team and becomes the team language (the Manager and `run-team.sh --vi/--en/--ja` follow it). Update and uninstall first refresh the installed Manager from the installer folder, so an old Manager never runs old logic. A team window that was simply closed never blocks update/uninstall (its record is marked stale). `install.sh` / `install.ps1` is the single entry: install, open, update (team or installer), repair, uninstall (team or installer).

Verified on Windows 11 with a temporary home (install, `status`, `start` refusal, settings untouched) and in GitHub Actions on `windows-latest`. Not verified: NTFS permission behaviour, a real Claude Code team session, Windows Defender/SmartScreen prompts.
