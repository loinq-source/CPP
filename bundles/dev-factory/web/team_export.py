#!/usr/bin/env python3
"""Export this team as one zip that somebody else unpacks and installs with setup.sh (stdlib only).

  <id>/setup.sh        copies team/ to ~/DevFactory/<id> on the other computer, checks what is needed, makes a Desktop shortcut and opens the team
  <id>/setup.command   the same, for a double click on macOS
  <id>/README.txt      how to install (vi / en / ja)
  <id>/team/           the team itself

Without the team's data (the default) the zip holds only the team: agents, skills, hooks, page, voices, docs, and the looks and names set on the page.
With it: project/, results/ and the chat (messages, attachments, open and finished tasks) too. Never exported, either way: files that look like secrets
(.env, keys, credentials), links, git data, virtual environments, caches, backups, and what belongs to this computer or this run (page token, session ids,
permission decisions, MCP connections, the path of a project folder outside the team). The folder is chosen in the computer's own window, never by the page."""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import team_build  # noqa: E402
from chat import KEEP_NEXT, SECRET_NAME  # noqa: E402

ID_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")
LOOKS = ("agents.json", "config.json", "lang.txt")                      # .chat: what the user made of the team on the page, always exported
CHAT_DATA = ("chat.jsonl", "read.txt", "inflight.json", "task-memory.json", "translations.json", "cast_told.txt", "lang_told.txt", "logs/tool-audit.jsonl")
NOT_DATA = {"results/teams"}                                            # the builder team's results/teams holds other teams: each exports itself
PERSONAL = {".claude/settings.local.json"}                               # this computer's own Claude Code settings
MAX_BYTES = 2 * 1024 ** 3
_busy = threading.Lock()

PROMPT = {"vi": "Chọn nơi lưu file zip của team", "en": "Choose where to save the team's zip file", "ja": "チームの zip ファイルの保存先を選んでください"}


class ExportError(Exception):
    pass


def _walk(base: Path, root: Path, skip_dirs: set, dropped: list):
    """Files under `base` as paths relative to `root`: no links, junk or secrets."""
    for dp, dns, fns in os.walk(base, followlinks=False):
        here = Path(dp)
        dns[:] = sorted(d for d in dns if d not in skip_dirs and not (here / d).is_symlink() and (here / d).relative_to(root).as_posix() not in NOT_DATA)
        for n in sorted(fns):
            p = here / n
            rel = p.relative_to(root)
            if n in team_build.OS_JUNK or n.startswith("._") or n.endswith(".pyc") or p.is_symlink() or not p.is_file():
                continue
            if SECRET_NAME.search(n):
                dropped.append(rel.as_posix())
                continue
            yield rel


def files(root: Path, chat_dir: Path, data: bool) -> tuple[list, list]:
    """([(path inside team/, file)], [secret-looking files left out])."""
    dropped: list = []
    out = [(r.as_posix(), root / r) for r in _walk(root, root, team_build.SKIP_DIRS, dropped) if r.as_posix() not in PERSONAL | {team_build.LOCK}]
    names = list(LOOKS)
    if data:
        inner = team_build.SKIP_DIRS - {"results", "project"}
        for d in ("project", "results"):
            if (root / d).is_dir() and not (root / d).is_symlink():
                out += [(r.as_posix(), root / r) for r in _walk(root / d, root, inner, dropped)]
        names += CHAT_DATA
        if (chat_dir / "files").is_dir():
            out += [(".chat/" + r.as_posix(), chat_dir / r) for r in _walk(chat_dir / "files", chat_dir, set(), dropped)]
    out += [(".chat/" + n, chat_dir / n) for n in names if (chat_dir / n).is_file() and not (chat_dir / n).is_symlink()]
    return out, dropped


SETUP = r'''#!/usr/bin/env bash
# Installs the team "@@ID@@" on this computer: copies it to ~/DevFactory, adds a Desktop shortcut and opens it.
# No sudo, nothing outside your home folder, and an existing team is never overwritten.
#   bash setup.sh [--no-open] [--vi|--en|--ja]
set -euo pipefail
ID=@@QID@@
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
L=@@LANG@@; OPEN=1
for a in "$@"; do
  case "$a" in
    --no-open) OPEN=0 ;;
    --vi|--en|--ja) L="${a#--}" ;;
    *) echo "Usage: bash setup.sh [--no-open] [--vi|--en|--ja]" >&2; exit 2 ;;
  esac
done
say() { case "$L" in vi) printf '%s\n' "$2" ;; ja) printf '%s\n' "$3" ;; *) printf '%s\n' "$1" ;; esac; }

if [ ! -f "$HERE/team/run-team.sh" ] || [ ! -f "$HERE/team/manifest.json" ]; then
  say "ERROR: the team/ folder is not next to setup.sh. Unpack the whole zip first, then run setup.sh again." \
      "LỖI: không thấy thư mục team/ cạnh setup.sh. Hãy giải nén toàn bộ file zip rồi chạy lại setup.sh." \
      "エラー: setup.sh の横に team/ フォルダーがありません。zip をすべて展開してから、もう一度実行してください。" >&2
  exit 20
fi

BASE="$HOME/DevFactory"
DEST="$BASE/$ID"; n=2
while [ -e "$DEST" ] || [ -L "$DEST" ]; do DEST="$BASE/$ID-$n"; n=$((n + 1)); done
if [ "$DEST" != "$BASE/$ID" ]; then
  say "A team is already in $BASE/$ID: it is left as it is, this one goes to $DEST." \
      "Đã có team ở $BASE/$ID: giữ nguyên team đó, team này được cài vào $DEST." \
      "$BASE/$ID には既にチームがあります。そのまま残し、このチームは $DEST に入れます。"
fi
mkdir -p "$BASE"
PART="$BASE/.$ID.installing-$$"
trap 'rm -rf "$PART"' EXIT
cp -R "$HERE/team" "$PART"
mkdir -p "$PART/results" "$PART/project" "$PART/.chat"
chmod +x "$PART/run-team.sh"
mv "$PART" "$DEST"
trap - EXIT
say "Installed: $DEST" "Đã cài team vào: $DEST" "インストール先: $DEST"

# With the Agent Team Manager on this computer, /runteam --<id> opens the team too (not needed otherwise).
MGR="$HOME/.claude/agent-team/manager/bin/agent-team"
if [ -x "$MGR" ] && [ "$DEST" = "$BASE/$ID" ]; then "$MGR" register "$DEST" >/dev/null 2>&1 || true; fi

if [ "$(uname -s)" = "Darwin" ] && [ -d "$HOME/Desktop" ]; then
  CUT="$HOME/Desktop/Run $(basename "$DEST").command"
  if [ ! -e "$CUT" ] && [ ! -L "$CUT" ]; then
    printf '#!/bin/bash\nexec bash %q\n' "$DEST/run-team.sh" > "$CUT"
    chmod +x "$CUT"
    say "Desktop shortcut: $CUT" "Shortcut ngoài Desktop: $CUT" "デスクトップのショートカット: $CUT"
  fi
fi

MISS=0
if ! command -v claude >/dev/null 2>&1; then
  MISS=1
  say "MISSING: Claude Code. Install it (https://claude.com/claude-code), then sign in with: claude auth login" \
      "THIẾU: Claude Code. Hãy cài (https://claude.com/claude-code), rồi đăng nhập bằng lệnh: claude auth login" \
      "不足: Claude Code。インストール（https://claude.com/claude-code）後、claude auth login でログインしてください。"
fi
PYOK=0
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then PYOK=1; break; fi
done
if [ "$PYOK" = 0 ] && command -v py >/dev/null 2>&1 && py -3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then PYOK=1; fi
if [ "$PYOK" = 0 ]; then
  MISS=1
  say "MISSING: Python 3.10 or newer (https://www.python.org/downloads/)" "THIẾU: Python 3.10 trở lên (https://www.python.org/downloads/)" "不足: Python 3.10 以上（https://www.python.org/downloads/）"
fi
CMD="bash $(printf '%q' "$DEST/run-team.sh")"
if [ "$MISS" = 1 ]; then
  say "The team is installed. Add what is missing, then open it with: $CMD" "Team đã cài xong. Cài thêm phần còn thiếu, rồi mở team bằng: $CMD" "チームはインストール済みです。不足分を入れてから、次のコマンドで開いてください: $CMD"
  exit 3
fi
if [ "$OPEN" = 0 ] || [ ! -t 0 ]; then
  say "Open the team with: $CMD" "Mở team bằng: $CMD" "チームを開くコマンド: $CMD"
  exit 0
fi
say "Opening the team..." "Đang mở team..." "チームを開きます..."
exec bash "$DEST/run-team.sh"
'''

COMMAND = '#!/bin/bash\nexec bash "$(cd "$(dirname "$0")" && pwd -P)/setup.sh"\n'

README = """CÀI TEAM @@ID@@

1. Giải nén toàn bộ file zip.
2. Mở Terminal, gõ chữ  bash  rồi một dấu cách, kéo file setup.sh thả vào cửa sổ, nhấn Enter.
   Trên macOS có thể bấm đúp setup.command. Nếu macOS chặn vì file tải từ mạng, hãy dùng cách kéo thả ở trên.
   Trên Windows: cài Git for Windows, bấm chuột phải trong thư mục này, chọn "Open Git Bash here", gõ  bash setup.sh
3. Team được cài vào ~/DevFactory/@@ID@@ và tự mở. Lần sau dùng shortcut "Run @@ID@@" ngoài Desktop (macOS)
   hoặc chạy  bash ~/DevFactory/@@ID@@/run-team.sh

Cần có: Claude Code đã đăng nhập (https://claude.com/claude-code) và Python 3.10 trở lên.
Team chạy bằng quyền tài khoản của bạn: chỉ cài team từ người bạn tin tưởng.

----
INSTALL THE TEAM @@ID@@

1. Unpack the whole zip.
2. Open a terminal, type  bash  and a space, drop setup.sh on the window and press Enter.
   On macOS you may double-click setup.command. If macOS blocks a downloaded file, use the way above.
   On Windows: install Git for Windows, right-click in this folder, "Open Git Bash here", then  bash setup.sh
3. The team goes to ~/DevFactory/@@ID@@ and opens. Later: the Desktop shortcut "Run @@ID@@" (macOS)
   or  bash ~/DevFactory/@@ID@@/run-team.sh

Needed: Claude Code, signed in (https://claude.com/claude-code), and Python 3.10 or newer.
The team runs with your account's rights: install teams only from people you trust.

----
チーム @@ID@@ のインストール

1. zip をすべて展開します。
2. ターミナルで  bash  と空白を入力し、setup.sh をウィンドウにドロップして Enter を押します。
   macOS では setup.command のダブルクリックでも可。ブロックされた場合は上の方法を使ってください。
3. ~/DevFactory/@@ID@@ に入り、自動で開きます。

必要なもの: ログイン済みの Claude Code と Python 3.10 以上。信頼できる人のチームだけを入れてください。
"""


def _fill(text: str, tid: str, lang: str) -> str:
    return text.replace("@@QID@@", shlex.quote(tid)).replace("@@ID@@", tid).replace("@@LANG@@", lang)


def build(root: Path, chat_dir: Path, folder: Path, data: bool = False, lang: str = "en") -> dict:
    """Write <folder>/<id>[-data]-<time>.zip and describe it. A half-written file never keeps the final name."""
    root, chat_dir, folder = Path(root), Path(chat_dir), Path(folder)
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        tid = str(manifest.get("id") or "")
    except (OSError, ValueError, AttributeError):
        tid = ""
    if not ID_RE.fullmatch(tid) or not (root / "run-team.sh").is_file():
        raise ExportError("this folder is not a team (manifest.json, run-team.sh)")
    if not folder.is_dir():
        raise ExportError("the chosen folder does not exist")
    lang = lang if lang in PROMPT else "en"
    todo, dropped = files(root, chat_dir, data)
    if sum(p.stat().st_size for _, p in todo if p.is_file()) > MAX_BYTES:
        raise ExportError("the team's data is larger than 2 GB: clean up results/ or export without the data")
    stem = f"{tid}{'-data' if data else ''}-{time.strftime('%Y%m%d-%H%M%S')}"
    final, part = folder / f"{stem}.zip", folder / f".{stem}.zip.part"
    gone = 0
    try:
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=6, strict_timestamps=False) as z:
            def text(name, body, mode=0o644):
                i = zipfile.ZipInfo(f"{tid}/{name}", time.localtime()[:6])
                i.create_system, i.external_attr, i.compress_type = 3, (0o100000 | mode) << 16, zipfile.ZIP_DEFLATED
                z.writestr(i, body)
            text("setup.sh", _fill(SETUP, tid, lang), 0o755)
            text("setup.command", COMMAND, 0o755)
            text("README.txt", _fill(README, tid, lang))
            for rel, p in todo:
                try:
                    z.write(p, f"{tid}/team/{rel}")
                except FileNotFoundError:          # the team is at work: a file may go away between the listing and now
                    gone += 1
            lock = team_build.read_lock(root)
            if lock:                               # the build stamp travels, the folder it came from on this computer does not
                lock.pop("source", None)
                text(f"team/{team_build.LOCK}", json.dumps(lock, indent=1, sort_keys=True) + "\n")
            if data:
                text(f"team/.chat/{KEEP_NEXT}", "")      # the first start of the installed team keeps the chat instead of emptying it
        os.replace(part, final)
    finally:
        part.unlink(missing_ok=True)
    return {"path": str(final), "name": final.name, "size": final.stat().st_size, "files": len(todo) - gone, "data": bool(data), "left_out": dropped[:20], "left_out_n": len(dropped)}


def pick_folder(lang: str = "en") -> tuple[Path | None, bool]:
    """(folder, asked): the computer's own folder window. (None, True) = the user cancelled; asked is False when no such window can be opened here."""
    prompt = PROMPT.get(lang, PROMPT["en"])
    if sys.platform == "darwin" and shutil.which("osascript"):
        script = ("on run argv", "activate", "try", "return POSIX path of (choose folder with prompt (item 1 of argv))",
                  "on error number -128", 'return ""', "end try", "end run")
        cmd = ["osascript", *[a for line in script for a in ("-e", line)], prompt]
    elif os.name == "nt" and shutil.which("powershell"):
        cmd = ["powershell", "-NoProfile", "-STA", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; "
               "$d = New-Object System.Windows.Forms.FolderBrowserDialog; if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath }"]
    elif os.environ.get("DISPLAY") and shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", "--directory", "--title", prompt]
    else:
        return None, False
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    except subprocess.TimeoutExpired:
        return None, True
    except OSError:
        return None, False
    if r.returncode != 0 and cmd[0] != "zenity":
        return None, False
    got = r.stdout.strip("\r\n")
    return (Path(got), True) if got else (None, True)


def export(root: Path, chat_dir: Path, data: bool, lang: str) -> dict:
    """The page's button: ask where, write the zip, show it. {"cancelled": true} when the user closed the window."""
    if not _busy.acquire(blocking=False):
        raise ExportError("an export is already open")
    try:
        folder, asked = pick_folder(lang)
        if not folder:
            if asked:
                return {"cancelled": True}
            folder = next((d for d in (Path.home() / "Downloads", Path.home()) if d.is_dir()))
        res = build(root, chat_dir, folder, data, lang)
        if sys.platform == "darwin" and asked:
            subprocess.run(["open", "-R", res["path"]], capture_output=True, timeout=20)
        return res
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
        raise ExportError(getattr(e, "strerror", None) or type(e).__name__)
    finally:
        _busy.release()
