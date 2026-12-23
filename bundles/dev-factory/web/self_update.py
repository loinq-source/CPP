#!/usr/bin/env python3
"""Update now: stop the team, update it, open it again and carry on (stdlib only).

The page's "Update now" button (POST /api/update-now) writes <chat dir>/update.request and stops the Lead's Claude Code. run-team.sh then hands over to
`python3 web/self_update.py run --here <team folder>` (this file), which:
  1. releases this run's session record, so the Manager does not refuse to update because "a session is running" (the run is the one that is ending);
  2. updates the installer folder when it is a git checkout that is behind and has no changes of yours (git pull --ff-only), and then the team with the Manager;
  3. remembers the Lead's session id (<chat dir>/lead-session.txt) in <chat dir>/resume.next and starts the team again with the Manager
     (the consent you gave when you first opened the team is not asked again); the new run-team.sh resumes that session, so the Lead goes on.
It only works for a team that the Manager started (the team folder is <workspace>/<team id> and the Manager is installed); otherwise the page says so."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MSG = {
    "vi": {"stop": "Đã dừng team để cập nhật.", "pull": "Cập nhật thư mục bộ cài (git pull)...", "pull_skip": "Thư mục bộ cài có thay đổi riêng của bạn hoặc không kéo về được: bỏ qua git pull.",
           "upd": "Đang cập nhật team...", "upd_fail": "Cập nhật không thành công (mã {c}): mở lại team bản đang có.", "open": "Mở lại team và tiếp tục phiên đang làm...", "nomgr": "Không tìm thấy trình quản lý: chạy install.sh để cập nhật."},
    "en": {"stop": "The team was stopped for the update.", "pull": "Updating the installer folder (git pull)...", "pull_skip": "The installer folder has changes of your own or could not be pulled: skipping git pull.",
           "upd": "Updating the team...", "upd_fail": "The update did not succeed (code {c}): opening the team that is installed.", "open": "Opening the team again and continuing the session...", "nomgr": "The Manager was not found: run install.sh to update."},
    "ja": {"stop": "更新のためチームを停止しました。", "pull": "インストーラーフォルダーを更新しています (git pull)...", "pull_skip": "インストーラーフォルダーに独自の変更があるか取得できないため、git pull を省略します。",
           "upd": "チームを更新しています...", "upd_fail": "更新に失敗しました (コード {c}): インストール済みのチームを開きます。", "open": "チームをもう一度開き、作業を続けます...", "nomgr": "マネージャーが見つかりません。install.sh を実行して更新してください。"},
}


def team_id() -> str:
    try:
        return str(json.loads((ROOT / "manifest.json").read_text(encoding="utf-8")).get("id") or "")
    except (OSError, ValueError):
        return ""


def _read(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def manager_cli(home: Path) -> Path:
    return home / ".claude" / "agent-team" / "manager" / "bin" / "agent-team"


def source_root(home: Path, tid: str | None = None) -> Path | None:
    tid = tid or team_id()
    src = _read(home / ".claude" / "agent-team" / "teams" / tid / "data" / "config" / "setup-source.json").get("root")
    p = Path(src) if isinstance(src, str) and src else None
    return p if p and p.is_dir() else None


def _generated() -> bool:
    try:
        return json.loads((Path(__file__).resolve().parents[1] / "manifest.json").read_text(encoding="utf-8")).get("kind") == "generated-team"
    except (OSError, ValueError, AttributeError):
        return False


def feasible(here: Path, home: Path | None = None) -> tuple[bool, str]:
    """Can this run update itself? Only a team that the Manager started and can start again."""
    home = Path(home or Path.home())
    tid = team_id()
    if _generated():          # a team the Factory generated: its own newest published build (web/updates.py generated_state)
        import updates
        if not tid or not manager_cli(home).is_file():
            return False, "the Manager is not installed: run install.sh"
        if not updates.generated_state(home, tid, here):
            return False, "no newer build of this team has been published"
        return True, ""
    here = Path(os.path.realpath(here))
    if not tid or here.name != tid or home not in here.parents:
        return False, "this team was not started by the Manager (its folder is not <workspace>/" + (tid or "<team>") + "): close it, run install.sh and choose Update"
    if not manager_cli(home).is_file():
        return False, "the Manager is not installed: run install.sh and choose Update"
    if not (home / ".claude" / "agent-team" / "teams" / tid / "active.json").is_file():
        return False, "the team is not installed: run install.sh"
    src = source_root(home, tid)
    if not src:
        return False, "the installer folder is not remembered: run install.sh and choose Update"
    try:
        ships = any(isinstance(b, dict) and b.get("id") == tid for b in json.loads((src / "bundle.lock.json").read_text(encoding="utf-8")).get("bundles", []))
    except (OSError, ValueError, AttributeError):
        ships = False
    if not ships or not (src / "bundles" / tid).is_dir():
        return False, "the installer folder has no build of this team: nothing to update here"
    return True, ""


def release_session(home: Path, tid: str, pid: int) -> int:
    """Mark the Manager session records whose process is `pid` (the Manager that started this run) as stopped: this run is ending, and the update must not refuse because of it."""
    n = 0
    sdir = home / ".claude" / "agent-team" / "teams" / tid / "data" / "sessions"
    for f in sorted(sdir.glob("*.json")) if sdir.is_dir() else []:
        d = _read(f)
        if d.get("pid") == pid and d.get("state") in ("STARTING", "RUNNING", "STOPPING"):
            d.update(state="STOPPED", updating=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(d), encoding="utf-8")
            os.replace(tmp, f)
            n += 1
    return n


def _git(root: Path, *args: str, timeout: int = 120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="echo", GCM_INTERACTIVE="never")
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def pull_if_behind(src: Path) -> str:
    """'' = nothing to do, 'pulled', or 'skipped'."""
    if not (src / ".git").exists():
        return ""
    behind = _git(src, "rev-list", "--count", "HEAD..@{u}", timeout=15)
    if not (behind and behind.isdigit() and int(behind) > 0):
        return ""
    if _git(src, "status", "--porcelain", timeout=15) != "":
        return "skipped"
    return "pulled" if _git(src, "pull", "--ff-only", "--quiet") is not None else "skipped"


def run(here: Path, home: Path | None = None) -> int:
    home = Path(home or Path.home())
    here = Path(os.path.realpath(here))
    chat = here / ".chat"
    lang = (chat / "lang.txt").read_text(encoding="utf-8").strip() if (chat / "lang.txt").is_file() else "en"
    M = MSG.get(lang, MSG["en"])
    tid = team_id()
    ok, why = feasible(here, home)
    if not ok:
        print(why, file=sys.stderr)
        return 1
    if _generated():
        cli = manager_cli(home)
        print(M["stop"], flush=True)
        print(M["upd"], flush=True)
        code = subprocess.call([str(cli), "update", tid])
        if code != 0:
            print(M["upd_fail"].format(c=code), flush=True)
        sid = (chat / "lead-session.txt").read_text(encoding="utf-8").strip() if (chat / "lead-session.txt").is_file() else ""
        if sid and all(c.isalnum() or c == "-" for c in sid):
            (chat / "resume.next").write_text(sid, encoding="utf-8")
        time.sleep(1)
        print(M["open"], flush=True)
        os.execv(str(cli), [str(cli), "run", tid])
        return 0      # not reached
    cli, src = manager_cli(home), source_root(home, tid)
    print(M["stop"], flush=True)
    release_session(home, tid, os.getppid())
    st = pull_if_behind(src)
    if st:
        print(M["pull"] if st == "pulled" else M["pull_skip"], flush=True)
    print(M["upd"], flush=True)
    code = subprocess.call([str(cli), "update", tid, "--bundle", str(src / "bundles" / tid), "--lock", str(src / "bundle.lock.json"), "--allow-unsigned"])
    if code != 0:
        print(M["upd_fail"].format(c=code), flush=True)
    sid = (chat / "lead-session.txt").read_text(encoding="utf-8").strip() if (chat / "lead-session.txt").is_file() else ""
    if sid and all(c.isalnum() or c == "-" for c in sid):
        (chat / "resume.next").write_text(sid, encoding="utf-8")
    time.sleep(1)
    print(M["open"], flush=True)
    os.execv(str(cli), [str(cli), "start", tid, "--workspace", str(here.parent), "--trial-unverified"])
    return 0      # not reached


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"] and "--here" in a:
        sys.exit(run(Path(a[a.index("--here") + 1])))
    sys.exit("usage: self_update.py run --here <team folder>")
