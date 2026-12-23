"""Install the bundled DEV Factory into ~/.claude/agent-team (R06 §10-§11).

Transactional: every created path is journaled; any exception rolls back exactly those paths.
READY is reported only when every required health check has PASSED with evidence.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

from .bundle import parse_frontmatter, verify_bundle
from .registry import Ledger, Registry
from .security import check_install_target, safe_relative
from .utils import (INSTANCE_ID, Journal, clear_os_junk, os_junk, ManagerError, Paths, atomic_write_bytes, atomic_write_json,
                    atomic_write_text, digest_of, instance_lock, new_txid, now_iso, read_json,
                    recover_stale_journal, sha256_file, tree_manifest)

MANAGER_SRC = Path(__file__).resolve().parent
SCHEMAS_SRC = MANAGER_SRC.parent / "schemas"


class NeedConfirm(ManagerError):
    """Raised when the operation requires an explicit user decision before any side effect."""


class InstallError(ManagerError):
    pass


# ---------------------------------------------------------------- helpers

def release_key(version: str, digest: str) -> str:
    return f"{version}-{digest[:12]}"


def _mkdirs(journal: Journal, root: Path, target: Path) -> None:
    """mkdir -p, journaling every directory that did not exist (parents first)."""
    missing = []
    p = Path(target)
    while not p.exists() and p != p.parent:
        missing.append(p)
        if p == root:
            break
        p = p.parent
    for d in reversed(missing):
        journal.add(d)
        d.mkdir(exist_ok=True)


def copy_verified(src_root: Path, files: dict[str, str], dest_root: Path) -> None:
    for rel, sha in files.items():
        safe_relative(rel)
        dst = dest_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src_root / rel, dst)
        if sha256_file(dst) != sha:
            raise InstallError("COPY_VERIFY", f"hash mismatch after copy: {rel}")
        if rel.endswith(".sh"):
            os.chmod(dst, 0o755)


def compile_profile(release_dir: Path, version: str, digest: str) -> dict:
    """Source -> runtime mapping. Static inventory + ACL map only; runtime discovery is NOT verified."""
    skills, seen = [], {}

    def add(owner: str, sdir: Path):
        md = sdir / "SKILL.md"
        fm = parse_frontmatter(md.read_text(encoding="utf-8")) if md.is_file() else None
        if not fm or fm.get("name") != sdir.name or not fm.get("description"):
            raise InstallError("SKILL_INVALID", f"invalid skill: {sdir.relative_to(release_dir).as_posix()}")
        if sdir.name in seen:
            raise InstallError("SKILL_DUP", f"duplicate skill id {sdir.name}")
        seen[sdir.name] = owner
        skills.append({"id": sdir.name, "owner": owner, "path": md.relative_to(release_dir).as_posix(),
                       "sha256": sha256_file(md)})

    # CCP layout: .claude/agents/<id>.md lists its skills in frontmatter; skills live flat in .claude/skills/.
    # Skills no agent claims belong to the lead. `run-team` is the lead's launch process, not a foundation skill.
    agents_dir, skills_dir = release_dir / ".claude" / "agents", release_dir / ".claude" / "skills"
    owners: dict[str, str] = {}
    teammates = []
    for f in sorted(agents_dir.glob("*.md")):
        teammates.append(f.stem)
        fm = parse_frontmatter(f.read_text(encoding="utf-8")) or {}
        for sid in [x.strip() for x in fm.get("skills", "").split(",") if x.strip()]:
            if sid in owners:
                raise InstallError("SKILL_DUP", f"skill {sid} claimed by two agents")
            owners[sid] = f.stem
    for sd in sorted(d for d in skills_dir.iterdir() if d.is_dir()):
        if sd.name == "run-team":
            continue
        add(owners.get(sd.name, "lead"), sd)
    missing = sorted(set(owners) - set(seen))
    if missing:
        raise InstallError("SKILL_INVALID", f"agents reference missing skills: {missing}")
    return {
        "schema_version": 1, "release": version, "digest": digest, "skills": skills,
        "acl": {
            "lead": {"may_invoke": sorted(seen)},
            "teammates": {t: {"may_invoke": sorted(s["id"] for s in skills if s["owner"] == t)} for t in teammates},
        },
        "mapping_verified": False,
        "note": "Static inventory only. Discovery/invocation/ACL enforcement in Claude Code is NOT_RUN (P0 PoC).",
    }


def write_hook_settings(paths: Paths, release_dir: Path, key: str, runtime_dir: Path) -> Path | None:
    """Keep a reference copy of the release's .claude/team.settings.json in profiles/<key>/settings.json.
    The team runs from its own project folder and loads that file itself via --settings; nothing is merged
    into the user's ~/.claude/settings.json. Hooks are a second layer, not the sandbox."""
    src = release_dir / ".claude" / "team.settings.json"
    if not src.is_file():
        return None
    data = json.loads(src.read_text(encoding="utf-8"))
    data.setdefault("env", {})["CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"] = "1"
    out = paths.profiles / key / "settings.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(out, data)
    return out


# ---------------------------------------------------------------- manager install

WRAPPER = """#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
PY="$HERE/.venv/bin/python"
[ -x "$PY" ] || PY="$HERE/.venv/Scripts/python.exe"
[ -x "$PY" ] || { echo "Manager runtime missing; reinstall via Setup." >&2; exit 70; }
PYTHONUTF8=1 PYTHONPATH="$HERE/lib" exec "$PY" -m manager.cli "$@"
"""

WRAPPER_CMD = (
    "@echo off\r\n"
    "setlocal\r\n"
    'set "HERE=%~dp0.."\r\n'
    'set "PY=%HERE%\\.venv\\Scripts\\python.exe"\r\n'
    'if not exist "%PY%" (\r\n'
    "  echo Manager runtime missing; reinstall via Setup. 1>&2\r\n"
    "  exit /b 70\r\n"
    ")\r\n"
    'set "PYTHONPATH=%HERE%\\lib"\r\n'
    'set "PYTHONUTF8=1"\r\n'          # the console code page (cp1258, cp932...) cannot print Vietnamese/Japanese: always UTF-8
    '"%PY%" -m manager.cli %*\r\n'
    "exit /b %ERRORLEVEL%\r\n"
)


SHORTCUT_NAME = "RunTeam"
LEGACY_SHORTCUTS = ("DevFactory", "RunTeamDevFactory", "ManageDevFactory", "VersionDevFactory")   # older versions made a menu shortcut or three; they are cleaned up


def shortcut_specs(platform: str) -> list[tuple[str, str]]:
    """The ONE Desktop launcher, RunTeam: one click starts the team (no setup file, no menu). Update/uninstall stay in install.sh/.ps1."""
    if platform == "darwin":
        return [(SHORTCUT_NAME + ".command",
                 '#!/bin/bash\n"$HOME/.claude/agent-team/manager/bin/agent-team" run dev-factory\n')]
    if platform == "win32":
        return [(SHORTCUT_NAME + ".cmd", '@echo off\r\n"%USERPROFILE%\\.claude\\agent-team\\manager\\bin\\agent-team.cmd" '
                                         'run dev-factory\r\npause\r\n')]
    return []


def shortcut_spec(platform: str) -> tuple[str, str] | None:
    """The first launcher (run the team), kept for callers that need only that one."""
    specs = shortcut_specs(platform)
    return specs[0] if specs else None


def desktop_folder(home: Path, override=None) -> Path:
    """The Desktop the user really sees. On Windows it may be redirected (OneDrive), so ask the shell, but only for the
    real profile (a different home, e.g. in tests, uses <home>/Desktop)."""
    if override:
        return Path(override)
    if sys.platform == "win32" and Path(home).resolve() == Path.home().resolve():
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(1024)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and buf.value:
                d = Path(buf.value)
                if d.is_dir():
                    return d
        except Exception:
            pass
    return Path(home) / "Desktop"


def ensure_shortcuts(paths: Paths, desktop_dir=None, enabled=None) -> list[str]:
    """Create the Desktop shortcuts that are missing and refresh the ones this installer owns (by ledger hash).
    A file with the same name that we do not own is never touched."""
    specs = shortcut_specs(sys.platform)
    if not (bool(specs) if enabled is None else enabled):
        return []
    specs = specs or shortcut_specs("darwin")
    desktop = desktop_folder(paths.home, desktop_dir)
    warns: list[str] = []
    with instance_lock(paths.lock_file, new_txid(), "shortcuts"):
        led = Ledger(paths.ledger).load()
        for old, h in list(led["shortcuts"].items()):    # shortcut we created in another folder earlier (wrong Desktop): remove if untouched
            op = Path(old)
            legacy = op.stem in LEGACY_SHORTCUTS or op.stem == SHORTCUT_NAME
            if legacy and (op.parent != desktop or op.name not in {n for n, _ in specs}):
                if op.exists() and sha256_file(op) == h:
                    op.unlink()
                if not op.exists():
                    del led["shortcuts"][old]
        for name, content in specs:
            p = desktop / name
            if p.exists() and led["shortcuts"].get(str(p)) != sha256_file(p):
                warns.append(f"shortcut {name} exists and is not owned; left untouched")
                continue
            desktop.mkdir(parents=True, exist_ok=True)
            atomic_write_text(p, content, 0o755)
            led["shortcuts"][str(p)] = sha256_file(p)
        Ledger(paths.ledger).save(led)
    return warns


SETUP_SOURCE = "config/setup-source.json"


def remember_setup_source(paths: Paths, setup_root: Path) -> None:
    """Remember where the Setup folder (with bundles/ and bundle.lock.json) is, so the Manage shortcut can offer Update."""
    f = paths.data / SETUP_SOURCE
    if f.parent.is_dir():
        atomic_write_json(f, {"root": str(Path(setup_root).resolve())})


def load_setup_source(paths: Paths) -> Path | None:
    d = read_json(paths.data / SETUP_SOURCE, {})
    p = Path(d["root"]) if isinstance(d, dict) and d.get("root") else None
    return p if p and (p / "bundle.lock.json").is_file() and (p / "bundles" / "dev-factory").is_dir() else None


def install_manager(paths: Paths, journal: Journal) -> dict:
    """Install/refresh the persistent Manager. Never overwrites a file the user modified."""
    ledger = Ledger(paths.manager_ledger)
    led = read_json(paths.manager_ledger, {"schema_version": 1, "files": {}, "owned_trees": []})
    want: dict[str, bytes] = {}
    for f in sorted(MANAGER_SRC.glob("*.py")):
        want[f"lib/manager/{f.name}"] = f.read_bytes()
    for f in sorted(SCHEMAS_SRC.glob("*.json")):
        want[f"lib/schemas/{f.name}"] = f.read_bytes()
    want["requirements.lock"] = b"# Manager dependencies (locked): none, standard library only.\n"
    want["bin/agent-team"] = WRAPPER.encode("utf-8")
    want["bin/agent-team.cmd"] = WRAPPER_CMD.encode("utf-8")
    conflicts = []
    _mkdirs(journal, paths.root, paths.manager)
    for rel, data in want.items():
        dst = paths.manager / rel
        if dst.exists():
            cur = sha256_file(dst)
            if rel in led["files"] and cur != led["files"][rel]:
                conflicts.append(rel)
                continue
            if rel not in led["files"]:
                conflicts.append(rel)
                continue
        else:
            journal.add(dst) if dst.parent.exists() else None
        atomic_write_bytes(dst, data, 0o755 if rel.startswith("bin/") else None)
        led["files"][rel] = sha256_file(dst)
    run_skill = paths.run_skill_dir / "SKILL.md"
    if run_skill.exists() and led.get("run_skill") != sha256_file(run_skill):
        conflicts.append("skills/run-team (a skill with this name already exists; kept)")
    else:
        if not run_skill.exists():
            if not paths.run_skill_dir.exists():
                journal.add(paths.run_skill_dir)
            journal.add(run_skill)
        atomic_write_text(run_skill, RUN_SKILL)
        led["run_skill"] = sha256_file(run_skill)
    rt_skill = paths.runteam_skill_dir / "SKILL.md"
    if rt_skill.exists() and led.get("runteam_skill") != sha256_file(rt_skill):
        conflicts.append("skills/runteam (a skill with this name already exists; kept)")
    else:
        if not rt_skill.exists():
            if not paths.runteam_skill_dir.exists():
                journal.add(paths.runteam_skill_dir)
            journal.add(rt_skill)
        atomic_write_text(rt_skill, RUNTEAM_SKILL)
        led["runteam_skill"] = sha256_file(rt_skill)
    venv_dir = paths.manager / ".venv"
    if not venv_dir.exists():
        journal.add(venv_dir)
        venv.create(venv_dir, with_pip=False, symlinks=(sys.platform != "win32"))
        led["owned_trees"] = sorted(set(led["owned_trees"]) | {".venv", "lib", "bin"})
    ledger.save(led)
    return {"conflicts": conflicts}


ADAPTER = """---
name: agent-team
description: Quản trị DEV Factory (update, repair, rollback, uninstall) qua Agent Team Manager. Người dùng gọi chủ động bằng /agent-team; mọi thao tác thật vẫn cần xác nhận trong Manager.
disable-model-invocation: true
---

# agent-team (adapter quản trị)

Chạy đúng một lệnh Manager với đường dẫn tuyệt đối, ví dụ:
`"$HOME/.claude/agent-team/manager/bin/agent-team" update dev-factory`

Quy tắc: không thêm cờ xác nhận tự động, không tự sinh rm/pip/shell, không chạy Manager thay người dùng khi
chưa được yêu cầu. Manager sẽ hiện preview và chờ xác nhận trực tiếp.
"""


RUN_SKILL = """---
name: run-team
description: Mở DEV Team (Team Builder) từ bất kỳ thư mục nào bằng /run-team. Mở một cửa sổ terminal mới chạy đúng như shortcut RunTeam trên Desktop; không chạy team trong phiên này.
disable-model-invocation: true
---

# /run-team (mở DEV Team từ mọi thư mục)

## Bước 0: đang ở trong thư mục team thì không mở gì cả
Skill cá nhân này trùng tên với skill `run-team` của Team Lead và được ưu tiên hơn nó. Vì vậy, **nếu thư mục làm việc hiện tại có file `.claude/skills/run-team/SKILL.md`** (tức phiên này chính là team, hoặc đang ở thư mục team), hãy dùng tool Read đọc file đó và làm đúng theo nó như quy trình của Lead; **không chạy lệnh nào ở dưới và không mở cửa sổ mới**. Chỉ đọc file đó bằng tool Read (hook của team cho phép đúng file này); hook chặn mọi lệnh Bash động tới `~/.claude`, đó là chủ ý, đừng tìm cách vòng qua.

## Ở thư mục khác
Team chạy trong phiên Claude Code riêng của nó (có hook bảo vệ, trang web chat, Team Lead). Vì vậy skill này **không** chạy team trong phiên hiện tại: nó mở một cửa sổ terminal mới chạy lệnh của Manager, giống hệt shortcut RunTeam. Cửa sổ đó hỏi ngôn ngữ và thư mục làm việc (Public/Local) rồi mở team.

Chạy đúng một lệnh theo hệ điều hành, không thêm cờ, không đọc hay sửa file của team:

- macOS: `osascript -e 'tell application "Terminal" to activate' -e 'tell application "Terminal" to do script "\\"$HOME/.claude/agent-team/manager/bin/agent-team\\" run dev-factory"'`
- Windows: `cmd /c start "DEV Team" "%USERPROFILE%\\.claude\\agent-team\\manager\\bin\\agent-team.cmd" run dev-factory`
- Linux: mở terminal của máy (ví dụ `x-terminal-emulator -e` hoặc `gnome-terminal --`) chạy `"$HOME/.claude/agent-team/manager/bin/agent-team" run dev-factory`.

Nếu file `$HOME/.claude/agent-team/manager/bin/agent-team` không tồn tại: báo người dùng rằng DEV Team chưa được cài và cần chạy lại bộ cài (install.sh / install.ps1); đừng tự cài. Sau khi mở xong, báo ngắn gọn rằng cửa sổ team đã mở và quay lại việc đang làm.
"""


RUNTEAM_SKILL = """---
name: runteam
description: Mở một Team do DEV Factory sinh ra từ bất kỳ thư mục nào bằng /runteam --<id> (ví dụ /runteam --dev, --dev2, --devinter). Không phải /run-team (đó là team gốc). Mở một cửa sổ terminal mới; không chạy team trong phiên này.
disable-model-invocation: true
argument-hint: "--<id>"
---

# /runteam --<id> (mở Team đã sinh ra)

`/run-team` mở team gốc (DEV Factory). Lệnh này mở một Team **do nó tạo ra**, chọn bằng id trong `manifest.json` của Team đó: `/runteam --dev` mở team có id `dev`, `/runteam --dev2` mở team `dev2`, `/runteam --devinter` mở `devinter`.

## Các bước
1. Lấy id từ tham số: bỏ dấu `--` ở đầu. Id chỉ gồm chữ thường, số và dấu `-` (tối đa 40 ký tự). Nếu không có tham số hoặc id sai dạng: **không mở gì**, chạy mục "Liệt kê" bên dưới và hỏi người dùng muốn id nào. Không bao giờ ghép tham số chưa kiểm vào lệnh.
2. Mở một cửa sổ terminal mới chạy đúng một lệnh của Manager (thay `<id>` bằng id đã kiểm), không đọc hay sửa file của team:
   - macOS: `osascript -e 'tell application "Terminal" to activate' -e 'tell application "Terminal" to do script "\\"$HOME/.claude/agent-team/manager/bin/agent-team\\" run <id>"'`
   - Windows: `cmd /c start "Team <id>" "%USERPROFILE%\\.claude\\agent-team\\manager\\bin\\agent-team.cmd" run <id>`
   - Linux: mở terminal của máy (ví dụ `x-terminal-emulator -e` hoặc `gnome-terminal --`) chạy `"$HOME/.claude/agent-team/manager/bin/agent-team" run <id>`.
3. Manager tự tra id trong danh sách Team đã sinh ra. Id không có thì cửa sổ đó in các id hiện có; báo lại cho người dùng, đừng đoán id khác.

## Liệt kê
Chạy trực tiếp (chỉ đọc): `"$HOME/.claude/agent-team/manager/bin/agent-team" teams` và đọc cho người dùng các id.

Nếu `$HOME/.claude/agent-team/manager/bin/agent-team` không tồn tại: báo rằng Manager chưa được cài, cần chạy lại bộ cài (install.sh / install.ps1); đừng tự cài. Sau khi mở xong, báo ngắn gọn rằng cửa sổ team đã mở và quay lại việc đang làm.
"""


# ---------------------------------------------------------------- health checks

def _run(cmd, timeout=30):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def voice_check(models: Path, locale: str, legacy: Path | None = None) -> dict:
    """The `voice` check. vi/en: VieNeu-TTS installed by `run-team.sh voice-vi` into models/voice-vi; PASSED only when that install finished
    (installed.txt) and its venv interpreter exists (quality is not judged here). ja: VOICEVOX Core offline pack, installed by
    `run-team.sh voice-ja` after one confirmation (installed.txt)."""
    def entry(status, evidence):
        return {"id": "voice", "required": True, "status": status, "evidence": evidence}
    if locale == "ja":
        ok = any((m / "voice-ja" / "installed.txt").is_file() for m in (models, legacy) if m)
        return entry("PASSED" if ok else "CONFIG_REQUIRED", "voice engine for 'ja' " + (
            "registered (VOICEVOX Core, offline pack on this machine)" if ok else
            "not installed; run `./run-team.sh voice-ja` (one confirmation, downloads about 150 MB)"))
    ok = False
    for m in (models, legacy):
        vdir = (m or models) / "voice-vi"
        vpy = [vdir / "venv" / "Scripts" / "python.exe", vdir / "venv" / "bin" / "python"]
        ok = ok or (locale in ("vi", "en") and (vdir / "installed.txt").is_file() and any(q.is_file() for q in vpy))
    return entry("PASSED" if ok else "CONFIG_REQUIRED", f"voice engine for '{locale}' " + (
        "installed (VieNeu-TTS, local)" if ok else "not installed; run `./run-team.sh voice-vi`"))


def claude_checks() -> list[dict]:
    """The claude_cli and claude_auth checks (also re-run by repair when the release itself is intact)."""
    res = []

    def _add(cid, required, status, evidence):
        res.append({"id": cid, "required": required, "status": status, "evidence": evidence})

    claude = shutil.which("claude")
    if not claude:
        _add("claude_cli", True, "CONFIG_REQUIRED", "claude CLI not found on PATH")
        _add("claude_auth", True, "CONFIG_REQUIRED", "cannot check auth without claude CLI")
    else:
        # A slow first run (Claude Code updating itself, a cold disk) is not a broken CLI: try twice with a longer wait, and a timeout
        # leaves the check at CONFIG_REQUIRED (repair re-runs it) instead of FAILED, which would put the whole team in ERROR.
        v = None
        for wait in (30, 60):
            try:
                v = _run([claude, "--version"], wait)
                break
            except subprocess.TimeoutExpired:
                v = None
            except OSError as e:
                v = e
                break
        if v is None:
            _add("claude_cli", True, "CONFIG_REQUIRED", "claude --version timed out twice; run Repair when Claude Code has finished updating")
            _add("claude_auth", True, "CONFIG_REQUIRED", "auth status unavailable")
        elif isinstance(v, OSError):
            _add("claude_cli", True, "FAILED", f"{type(v).__name__}")
            _add("claude_auth", True, "CONFIG_REQUIRED", "auth status unavailable")
        else:
            _add("claude_cli", True, "PASSED" if v.returncode == 0 else "FAILED", (v.stdout or v.stderr).strip()[:80])
            logged = False
            try:
                a = _run([claude, "auth", "status"], 45)
                logged = bool(json.loads(a.stdout).get("loggedIn"))
            except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError, ValueError, AttributeError):
                pass
            _add("claude_auth", True, "PASSED" if logged else "CONFIG_REQUIRED",
                "logged in" if logged else "not logged in (or auth status did not answer); sign in with the official flow")

    return res


def refresh_voice_check(paths: Paths, locale: str) -> str | None:
    """Re-evaluate only the voice check after the voice was set up following the install, and store it. Returns the new state
    (None when no team is installed). Other checks are not re-run: they describe the install itself."""
    reg = Registry(paths)
    inst = reg.get()
    if not inst or inst.get("state") not in ("READY", "CONFIG_REQUIRED"):
        return None
    checks = [c for c in inst.get("checks", []) if c["id"] != "voice"] + [voice_check(paths.models, locale, paths.legacy_models)]
    state = derive_state(checks)
    reg.update(state, "voice set up", checks=checks, locale=locale)
    return state


def refresh_claude_checks(paths: Paths, locale: str) -> str | None:
    """Re-run only the Claude Code checks and store them (a timeout at install time, Claude Code updating itself, a later sign-in).
    Returns the new state, or None when no team is installed or the state does not come from the checks."""
    reg = Registry(paths)
    inst = reg.get()
    if not inst or inst.get("state") not in ("READY", "CONFIG_REQUIRED", "ERROR"):
        return None
    checks = [c for c in inst.get("checks", []) if c["id"] not in ("claude_cli", "claude_auth")] + claude_checks()
    state = derive_state(checks)
    reg.update(state, "claude checks re-run", checks=checks, locale=locale)
    return state


def default_checks(ctx: dict) -> list[dict]:
    rel = ctx["release_dir"]
    out = []

    def add(cid, required, status, evidence):
        out.append({"id": cid, "required": required, "status": status, "evidence": evidence})

    add("bundle_digest", True, "PASSED", f"digest {ctx['info']['digest'][:16]}… verified before install")
    add("factory_structure", True, "PASSED", "1 Main Session + 10 teammates, no agents/leader (checked pre-install)")
    inv = ctx["inventory"]
    add("skills_inventory", True, "PASSED", f"{len(inv['skills'])} skills, owners and schema valid (static)")
    py = ctx["runtime_dir"] / ".venv"
    exe = py / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    add("python_runtime", True, "PASSED" if exe.exists() else "FAILED", f"venv {'present' if exe.exists() else 'missing'}")

    out.extend(claude_checks())

    out.append(voice_check(ctx["paths"].models, ctx["locale"], ctx["paths"].legacy_models))
    web = (rel / "web" / "server.py").is_file() and (rel / "web" / "static" / "index.html").is_file()   # the localhost page shipped with the team (no build step)
    add("web_app", True, "PASSED" if web else "CONFIG_REQUIRED", "team web page " + ("bundled (localhost, no build needed)" if web else "missing"))
    mcp = read_json(rel / "mcp" / "servers.json", {"servers": []})
    req = [s for s in mcp.get("servers", []) if s.get("required")]
    add("mcp_required", True, "PASSED" if not req else "CONFIG_REQUIRED",
        "no required MCP servers declared" if not req else f"{len(req)} required MCP servers need configuration")
    add("strict_isolation", True, "BLOCKED",
        "P0 PoC not run: sandbox/ACL for Main Session and teammates unverified (R06 §16.1)")
    return out


def derive_state(checks: list[dict]) -> str:
    req = [c for c in checks if c["required"]]
    if any(c["status"] == "FAILED" for c in req):
        return "ERROR"
    if all(c["status"] == "PASSED" for c in req):
        return "READY"
    return "CONFIG_REQUIRED"


# ---------------------------------------------------------------- release commit (shared with update)

def commit_release(paths: Paths, journal: Journal, bundle_root: Path, info: dict) -> Path:
    key = release_key(info["version"], info["digest"])
    final = paths.releases / info["version"]
    _mkdirs(journal, paths.root, paths.releases)
    if final.is_dir() and not final.is_symlink() and all(os_junk(p) for p in final.rglob("*") if p.is_file()) and not any(p.is_symlink() for p in final.rglob("*")):
        clear_os_junk(final)              # only OS junk (a .DS_Store from Finder) is left of an earlier release: an empty folder, not a conflict
        for d in sorted((p for p in final.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
            d.rmdir()
        final.rmdir()
    if final.exists():
        if digest_of(tree_manifest(final)) != info["digest"]:
            raise InstallError("RELEASE_CONFLICT", f"{final.name} already exists with different content")
        return final
    stage = paths.releases / f".staging-{key}"
    if stage.exists():
        raise InstallError("STAGING_LEFTOVER", f"unexpected staging dir {stage.name}")
    journal.add(stage)
    copy_verified(bundle_root, info["files"], stage)
    if digest_of(tree_manifest(stage)) != info["digest"]:
        raise InstallError("STAGE_DIGEST", "staged release digest mismatch")
    os.replace(stage, final)
    journal.add(final)
    return final


def prepare_runtime(paths: Paths, journal: Journal, release_dir: Path, key: str, allow_network: bool) -> Path:
    rdir = paths.runtime / key
    _mkdirs(journal, paths.root, rdir)
    venv_dir = rdir / ".venv"
    deps = [ln.strip() for ln in (release_dir / "runtime" / "requirements.lock").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")] \
        if (release_dir / "runtime" / "requirements.lock").is_file() else []
    if not venv_dir.exists():
        venv.create(venv_dir, with_pip=bool(deps), symlinks=(sys.platform != "win32"))
    if deps:
        if not allow_network:
            raise NeedConfirm("NETWORK_REQUIRED", "dependencies require network consent")
        exe = venv_dir / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        r = _run([str(exe), "-m", "pip", "install", "--no-input", "-r",
                  str(release_dir / "runtime" / "requirements.lock")], 900)
        if r.returncode != 0:
            raise InstallError("PIP_FAILED", r.stderr.strip()[-300:])
    return rdir


def build_preview(paths: Paths, info: dict, locale: str, shortcut: Path | None, action="install") -> dict:
    return {
        "action": action,
        "team": "DEV Team - Team Builder (dev-factory, bundled)",
        "version": info["version"],
        "scope": "USER / GLOBAL (fixed; registry value: public)",
        "install_root": str(paths.team),
        "manager": str(paths.manager),
        "files": len(info["files"]),
        "signature": info["signature"],
        "locale": locale,
        "shortcut": str(shortcut) if shortcut else None,
        "will_not_touch": ["~/.claude/settings.json", "~/.claude/CLAUDE.md", "existing agents/skills", "credentials"],
    }


# ---------------------------------------------------------------- main entry

def install_factory(bundle_root, lock_path, home, *, allow_unsigned=False, confirm=None, data_policy=None,
                    checks=None, shortcuts=None, desktop_dir=None, locale="vi", environ=None,
                    install_adapter=True, allow_network=False, log=None) -> dict:
    log = log or (lambda m: None)
    bundle_root = Path(bundle_root)
    paths = check_install_target(home, environ)
    info = verify_bundle(bundle_root, lock_path, allow_unsigned=allow_unsigned)
    recover_stale_journal(paths)
    reg = Registry(paths)
    inst = reg.get()
    if inst:
        st = inst["state"]
        if st in ("UPDATING", "UNINSTALLING"):
            raise InstallError("BUSY", f"instance is {st}")
        if st in ("READY", "CONFIG_REQUIRED"):
            if inst.get("version") == info["version"]:
                warns = ensure_shortcuts(paths, desktop_dir, shortcuts)
                return {"status": "ALREADY_INSTALLED", "state": st, "version": info["version"], "warnings": warns}
            raise InstallError("INSTANCE_EXISTS", "Factory already installed with another version; use update")
    data_present = paths.data.exists() and any(p.is_file() for p in paths.data.rglob("*"))
    fresh = inst is None or inst.get("state") == "NOT_INSTALLED"
    if data_present and fresh and data_policy not in ("reuse", "separate"):
        raise NeedConfirm("DATA_RETAINED", "previous Factory data exists; choose 'reuse' or 'separate'")
    specs = shortcut_specs(sys.platform)
    do_shortcuts = bool(specs) if shortcuts is None else shortcuts
    specs = specs or shortcut_specs("darwin")
    desktop = desktop_folder(paths.home, desktop_dir)
    shortcut_paths = [(desktop / n, c) for n, c in specs] if do_shortcuts else []
    shortcut_path = shortcut_paths[0][0] if shortcut_paths else None
    preview = build_preview(paths, info, locale, shortcut_path)
    preview["shortcuts"] = [str(p) for p, _ in shortcut_paths]
    if confirm is None:
        raise NeedConfirm("CONFIRM_REQUIRED", "explicit confirmation is required before installing")
    if not confirm(preview):
        return {"status": "CANCELLED", "preview": preview}

    txid = new_txid()
    snapshot = copy.deepcopy(inst)
    warnings: list[str] = []
    with instance_lock(paths.lock_file, txid, "install"):
        journal = Journal(paths.journal_file, txid, "install")  # locks/ exists: created by instance_lock
        try:
            if data_present and data_policy == "separate":
                moved = paths.team / f"data.previous-{txid}"
                os.replace(paths.data, moved)
                warnings.append(f"previous data kept at {moved.name}")
            _mkdirs(journal, paths.root, paths.registry_dir)
            reg.update("STAGING", "install started", version=info["version"], data_retained=False)
            log("manager")
            mgr = install_manager(paths, journal)
            if mgr["conflicts"]:
                warnings.append(f"manager files kept (user-modified/unowned): {mgr['conflicts']}")
            log("release")
            rel_dir = commit_release(paths, journal, bundle_root, info)
            key = release_key(info["version"], info["digest"])
            atomic_write_json(paths.active_json, {"version": info["version"], "release_key": key,
                                                  "digest": info["digest"], "previous": None})
            reg.update("INSTALLED", "release staged", version=info["version"], active_release=key,
                       install_root=str(paths.team))
            reg.update("INITIALIZING", "runtime/profile/checks")
            rdir = prepare_runtime(paths, journal, rel_dir, key, allow_network)
            for d in (paths.data / "config", paths.data / "memory", paths.data / "sessions",
                      paths.data / "logs", paths.data / "jobs", paths.backups, paths.profiles):
                _mkdirs(journal, paths.root, d)
            inventory = compile_profile(rel_dir, info["version"], info["digest"])
            _mkdirs(journal, paths.root, paths.profiles / key)
            atomic_write_json(paths.profiles / key / "inventory.json", inventory)
            write_hook_settings(paths, rel_dir, key, rdir)

            mled = read_json(paths.manager_ledger, {"schema_version": 1, "files": {}, "owned_trees": []})
            adapter_rel = "skills/agent-team/SKILL.md"
            if install_adapter:
                dst = paths.adapter_dir / "SKILL.md"
                if dst.exists() and mled.get("adapter") != sha256_file(dst):
                    warnings.append("adapter skill name conflict: existing ~/.claude/skills/agent-team kept; use CLI only")
                else:
                    if not dst.exists():
                        if not paths.adapter_dir.exists():
                            journal.add(paths.adapter_dir)
                        journal.add(dst)
                    atomic_write_text(dst, ADAPTER)
                    mled["adapter"] = sha256_file(dst)
                    mled["adapter_path"] = adapter_rel
                    atomic_write_json(paths.manager_ledger, mled)

            led = Ledger(paths.ledger).load()
            led["releases"][info["version"]] = {"digest": info["digest"], "files": info["files"],
                                                "installed_at": now_iso(), "release_key": key}
            led["owned_trees"] = sorted(set(led.get("owned_trees", [])) | {f"runtime/{key}", f"profiles/{key}"})
            for sc_path, content in shortcut_paths:
                if sc_path.exists() and led["shortcuts"].get(str(sc_path)) != sha256_file(sc_path):
                    warnings.append(f"shortcut {sc_path.name} exists and is not owned; left untouched")
                else:
                    if not sc_path.exists():
                        desktop.mkdir(parents=True, exist_ok=True)
                        journal.add(sc_path)
                    atomic_write_text(sc_path, content, 0o755)
                    led["shortcuts"][str(sc_path)] = sha256_file(sc_path)
            Ledger(paths.ledger).save(led)
            if not paths.ledger.exists():
                raise InstallError("LEDGER_WRITE", "ownership ledger not written")

            ctx = {"paths": paths, "release_dir": rel_dir, "runtime_dir": rdir, "inventory": inventory,
                   "locale": locale, "info": info}
            results = (checks or default_checks)(ctx)
            state = derive_state(results)
            evidence = paths.logs / f"install-{txid}.json"
            _mkdirs(journal, paths.root, paths.logs)
            atomic_write_json(evidence, {"txid": txid, "at": now_iso(), "version": info["version"],
                                         "signature": info["signature"], "checks": results, "state": state,
                                         "warnings": warnings})
            reg.update(state, "health checks", checks=results, locale=locale)
            journal.commit()
        except BaseException:
            journal.rollback(paths.root)
            reg.restore(snapshot) if paths.installed_json.exists() else None
            raise
    return {"status": state, "state": state, "version": info["version"], "checks": results,
            "warnings": warnings, "evidence": str(evidence), "install_root": str(paths.team)}
