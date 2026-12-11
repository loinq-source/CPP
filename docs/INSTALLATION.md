# Installation

Prerequisites: macOS (target), Python >= 3.10, bash, Git, Claude Code CLI signed in. No sudo.

1. Obtain a **complete Installer release** (contains `bundles/dev-factory` and `bundle.lock.json`). A plain checkout of `main` is for development; run `python3 packaging/build_installer.py` first.
2. `bash install.sh` → choose language → `[1] Setup`. Read the preview; nothing is written until you confirm.
3. Setup verifies the bundle (digest, structure, secrets, signature), installs the Manager, stages the release, creates the instance venv, compiles the profile, and runs health checks.
4. Result is `READY` only if all required checks passed. Otherwise the evidence file under `~/.claude/agent-team/logs/` lists each check; fix the cause and run Setup again (idempotent) or `[4] Repair`.

Unsigned (development) bundles are refused unless `AGENT_TEAM_ALLOW_UNSIGNED=1` is set explicitly; the Setup menu shows a warning.
Not touched: `~/.claude/settings.json`, `CLAUDE.md`, existing agents/skills, credentials. A name clash for the adapter skill or the Desktop shortcut is reported and left alone.
If `CLAUDE_CONFIG_DIR` points elsewhere, or `~/.claude` is a symlink, Setup stops and tells you instead of choosing a target.

## Windows (branch `windows-ci`)

Status: installs and manages the Factory; **cannot reach READY** (isolation is BLOCKED on every OS until the sandbox PoC passes), so `start` refuses.

Prerequisites: Windows 10/11, **Python >= 3.10**, **Git for Windows** (its `bash.exe` runs `runteam.sh`; the WSL launcher in System32 is never used; override with `AGENT_TEAM_BASH`), Claude Code signed in. Do not run as Administrator (Setup refuses).

1. Open a normal PowerShell in the release folder and run `powershell -ExecutionPolicy Bypass -File .\install.ps1` (same menu as `install.sh`).
2. Manager CLI: `%USERPROFILE%\.claude\agent-team\manager\bin\agent-team.cmd status dev-factory`.
3. Desktop launcher: `RunTeamDevFactory.cmd`. Remove only Setup: `scripts\remove_setup.ps1`.

Verified on Windows 11 with a temporary home (install, `status`, `start` refusal, settings untouched) and in GitHub Actions on `windows-latest`. Not verified: NTFS permission behaviour, a real Claude Code team session, Windows Defender/SmartScreen prompts.

## Cài như một Claude Code plugin (cách chính thức của Claude)

Factory cũng được đóng gói thành plugin (sinh bởi `python packaging/build_plugin.py`, không sửa tay; thư mục `marketplace/` và `.claude-plugin/marketplace.json`). Cài bằng chính CLI của Claude, không cần `install.sh`:

```
claude plugin marketplace add loinq-source/CPP
claude plugin install dev-factory@dev-factory-marketplace
```

Sau đó mở Claude Code, chạy `/dev-factory:team-lead` để đặt phiên làm Team Lead; teammate là `dev-factory:<agent>` (7 agent), 11 Skill nền tảng cộng skill `team-lead`.

Giới hạn thật của plugin (đã đối chiếu tài liệu, ngày 2026-12-12):
- Plugin **không** mang được `CLAUDE.md` và không đặt được main-session agent, nên chỉ dẫn của Lead là skill `team-lead`, người dùng phải gọi nó.
- Agent trong plugin **bỏ qua** `permissionMode`, `hooks`, `mcpServers`; Skill hiển thị cho mọi agent. Ranh giới theo role chỉ bằng chỉ dẫn, **không** có cưỡng chế.
- Hook của plugin chạy trong mọi phiên khi plugin bật; vì vậy chúng chạy ở `--plugin-mode` và **không làm gì** nếu phiên không export `AGENT_TEAM_WORKSPACE`. Hook chỉ là lớp phụ, không phải sandbox.
- Plugin không cấu hình sandbox, nên không có trạng thái READY; kênh plugin không thay thế việc kiểm chứng cách ly trên Mac.
- Hook gọi `python3` (macOS/Linux). Trên Windows build lại với `python packaging/build_plugin.py --python python`.
- Kiểm chứng đã làm: `claude plugin validate` (đạt) và cài thử cô lập bằng `CLAUDE_CONFIG_DIR` tạm (đạt, 7 agent, 12 skill, 2 nhóm hook). Chưa kiểm chứng: chạy một phiên Claude Code thật với plugin.
