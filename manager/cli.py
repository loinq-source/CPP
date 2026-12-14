"""agent-team CLI. Install/update/repair/rollback run without a question; the one consent is asked when the team starts; uninstall (deleting) still needs a typed confirmation (no --yes)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .install import InstallError, NeedConfirm
from .registry import Registry
from .security import check_install_target
from .utils import INSTANCE_ID, ManagerError, read_json


def _utf8_console() -> None:
    """The Windows console code page (cp1258, cp932, cp1252...) cannot encode Vietnamese/Japanese: printing would crash the command.
    Write UTF-8 and never fail on an odd character."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


YES = ("y", "yes", "c", "co", "có", "はい", "ｙ")


def _summary(preview: dict) -> str:
    sc = preview.get("shortcuts") or {}
    gone = [Path(k).name for k, v in sc.items() if v == "remove"]
    return (f"  {preview.get('team')} {preview.get('version') or ''}\n  {preview.get('install_root')}"
            + (f"\n  Desktop: {', '.join(gone)}" if gone else ""))


def _confirm(preview: dict) -> bool:
    if os.environ.get("AGENT_TEAM_ASSUME_YES") == "1":
        return True
    if not sys.stdin.isatty():
        print(_m("no_tty"), file=sys.stderr)
        return False
    print(_summary(preview))
    return input(UNINSTALL_ASK[_loc(_home())]).strip().lower() in YES


def _proceed(preview: dict) -> bool:
    """Install / update / repair / rollback run without a question (the user decided: one consent only, asked when the team starts)."""
    print(_m("applying") + ": " + ", ".join(f"{k}={v}" for k, v in preview.items() if isinstance(v, (str, int)) and k in ("action", "from", "to", "version", "target"))[:200])
    return True


CONSENT = {
    "vi": "Team DEV Factory sẽ chạy Claude Code bằng quyền tài khoản của bạn, trong thư mục đã chọn. Máy chưa có sandbox nên team có thể truy cập mọi thứ mà tài khoản của bạn truy cập được "
          "(hook và luật chỉ là lớp bảo vệ thứ hai). Đừng dùng thư mục chứa bí mật.\nBạn có cho phép Claude truy cập đầy đủ máy tính để team làm việc không? [Y/n] ",
    "en": "The DEV Factory team runs Claude Code with your account's rights, in the folder you chose. There is no sandbox here, so the team can reach everything your account can reach "
          "(hooks and rules are only a second layer). Do not use a folder with secrets.\nDo you allow Claude to access the whole computer so the team can work? [Y/n] ",
    "ja": "DEV Factory チームはあなたのアカウント権限で、選んだフォルダー内で Claude Code を実行します。サンドボックスが無いため、アカウントがアクセスできるものすべてに届き得ます"
          "（フック等は第二の防御層にすぎません）。機密のあるフォルダーは使わないでください。\nチームが作業できるよう、Claude にコンピューター全体へのアクセスを許可しますか？ [Y/n] ",
}


UNINSTALL_ASK = {
    "vi": "Gỡ DEV Team (và xóa shortcut ở Desktop)? [y/N] ",
    "en": "Remove the DEV Team (and its Desktop shortcut)? [y/N] ",
    "ja": "DEV Team を削除しますか（デスクトップのショートカットも削除）？ [y/N] ",
}
PURGE_ASK = {
    "vi": "Xóa luôn dữ liệu và bản sao lưu của team? [y/N] ",
    "en": "Also delete the team's data and backups? [y/N] ",
    "ja": "チームのデータとバックアップも削除しますか？ [y/N] ",
}
LANGS = {"vi": "Tiếng Việt", "en": "English", "ja": "日本語"}
MSG = {
    "vi": {"menu": "\nDEV TEAM - TEAM BUILDER\n[1] Chạy team\n[2] Cập nhật / sửa / gỡ\n[3] Xem phiên bản\n[4] Ngôn ngữ / Language / 言語\n[0] Đóng",
           "invalid": "Lựa chọn không hợp lệ.", "uptodate": "Đã là bản mới nhất, không có gì để cập nhật.",
           "busy": "Team đang chạy ở một cửa sổ khác. Hãy đóng cửa sổ team đó rồi làm lại.",
           "updated": "Đã cập nhật xong.", "removed": "Đã gỡ team và shortcut ở Desktop. Dữ liệu và bản sao lưu được giữ lại.", "removed_all": "Đã gỡ sạch team, dữ liệu, bản sao lưu và shortcut ở Desktop.",
           "lang_set": "Đã đổi ngôn ngữ sang {name}. Lần chạy team tới sẽ dùng ngôn ngữ này.", "lang_none": "Chưa cài team nên chưa lưu được ngôn ngữ.",
           "notinst": "Chưa cài DEV Team.", "cancelled": "Đã hủy."},
    "en": {"menu": "\nDEV TEAM - TEAM BUILDER\n[1] Run the team\n[2] Update / repair / uninstall\n[3] Check version\n[4] Language / Ngôn ngữ / 言語\n[0] Close",
           "invalid": "Invalid choice.", "uptodate": "Already the latest version, nothing to update.",
           "busy": "The team is running in another window. Close that team window and try again.",
           "updated": "Update finished.", "removed": "Team and Desktop shortcut removed. Your data and backups are kept.", "removed_all": "Team, data, backups and Desktop shortcut all removed.",
           "lang_set": "Language set to {name}. The next team run uses it.", "lang_none": "The team is not installed, so the language cannot be saved yet.",
           "notinst": "DEV Team is not installed.", "cancelled": "Cancelled."},
    "ja": {"menu": "\nDEV TEAM - TEAM BUILDER\n[1] チームを起動\n[2] 更新 / 修復 / 削除\n[3] バージョン確認\n[4] 言語 / Language / Ngôn ngữ\n[0] 閉じる",
           "invalid": "無効な選択です。", "uptodate": "すでに最新版です。更新するものはありません。",
           "busy": "チームは別のウィンドウで実行中です。そのウィンドウを閉じてからやり直してください。",
           "updated": "更新が完了しました。", "removed": "チームとデスクトップのショートカットを削除しました。データとバックアップは保持されます。", "removed_all": "チーム、データ、バックアップ、ショートカットをすべて削除しました。",
           "lang_set": "言語を{name}に設定しました。次回のチーム起動から使われます。", "lang_none": "チームが未インストールのため、言語をまだ保存できません。",
           "notinst": "DEV Team はインストールされていません。", "cancelled": "キャンセルしました。"},
}


REPAIR = {
    "vi": {"HEALTHY": "Team nguyên vẹn, không có gì cần sửa chữa.", "CANCELLED": "Đã hủy, không thay đổi gì.",
           "STALE_LOCK": "Lần thao tác trước bị dừng giữa chừng và để lại khóa. Hãy đóng mọi cửa sổ team rồi chạy lại; nếu vẫn vậy, xóa file khóa trong ~/.claude/agent-team/locks.",
           "done": "Đã sửa chữa xong.", "restored": "Đã khôi phục file thiếu: {n}", "kept": "Giữ nguyên {n} file bạn đã sửa (không ghi đè): {files}. Muốn đưa về bản gốc, hãy gỡ team (giữ dữ liệu) rồi cài lại.",
           "config": "Còn cần cấu hình thêm (ví dụ giọng nói hoặc đăng nhập Claude); đây không phải lỗi sửa chữa. Mở team để xem chi tiết.",
           "mismatch": "Bộ cài này không phải đúng bản đang cài. Hãy chọn Cập nhật thay vì Sửa chữa.", "failed": "Sửa chữa không thành công"},
    "en": {"HEALTHY": "The team is intact, nothing to repair.", "CANCELLED": "Cancelled, nothing changed.",
           "STALE_LOCK": "A previous operation stopped half-way and left a lock. Close every team window and run again; if it persists, delete the lock file in ~/.claude/agent-team/locks.",
           "done": "Repair finished.", "restored": "Restored missing files: {n}", "kept": "Kept {n} file(s) you edited (not overwritten): {files}. To bring them back to the original, uninstall the team (keeping the data) and install again.",
           "config": "More setup is still needed (for example the voice or the Claude login); this is not a repair error. Open the team for details.",
           "mismatch": "This installer is not the installed version. Choose Update instead of Repair.", "failed": "Repair failed"},
    "ja": {"HEALTHY": "チームは正常です。修復するものはありません。", "CANCELLED": "キャンセルしました。変更はありません。",
           "STALE_LOCK": "前回の操作が途中で止まり、ロックが残っています。チームのウィンドウをすべて閉じてやり直してください。直らない場合は ~/.claude/agent-team/locks のロックファイルを削除します。",
           "done": "修復が完了しました。", "restored": "不足していたファイルを復元しました: {n}", "kept": "編集されたファイル {n} 件はそのまま残しました（上書きしません）: {files}。元に戻すには、チームをアンインストール（データは保持）してから再インストールしてください。",
           "config": "追加の設定が必要です（音声や Claude のログインなど）。修復のエラーではありません。チームを開いて確認してください。",
           "mismatch": "このインストーラーは現在のバージョンと一致しません。修復ではなく更新を選んでください。", "failed": "修復に失敗しました"},
}


def repair_summary(r: dict, loc: str) -> str:
    """What the repair did, in plain words (the raw JSON stays available with --json)."""
    m = REPAIR[loc]
    st = r.get("status")
    if st in ("HEALTHY", "CANCELLED", "STALE_LOCK"):
        return m[st]
    lines = []
    if r.get("restored"):
        lines.append(m["restored"].format(n=len(r["restored"])))
    if r.get("conflicts_kept"):
        lines.append(m["kept"].format(n=len(r["conflicts_kept"]), files=", ".join(r["conflicts_kept"][:5])))
    lines.append(m["done"])
    if st == "CONFIG_REQUIRED":
        lines.append(m["config"])
    return "\n".join(lines)


ML = {
    "vi": {"no_tty": "Từ chối: bước xác nhận cần một cửa sổ terminal tương tác.", "applying": "Đang áp dụng", "ver_head": "DEV Team - Team Builder (dev-factory)",
           "ver_version": "phiên bản", "ver_state": "trạng thái", "ver_digest": "mã băm", "ver_check": "kiểm tra", "ver_setup": "bộ cài",
           "ver_same": "(cùng bản: đã mới nhất)", "ver_diff": "(khác bản: chọn Cập nhật trong Quản lý)", "ver_has": "{src} có phiên bản {v} ",
           "ver_unread": "{src} (không đọc được bundle.lock.json)", "ver_nosrc": "Chưa nhớ thư mục bộ cài (Cập nhật sẽ hỏi)",
           "found": "Tìm thấy thư mục bộ cài: {p}", "pick_win": "Chọn thư mục bộ cài trong một cửa sổ", "cancel": "Hủy", "pick_title": "Chọn thư mục bộ cài (có install.ps1 và bundles)",
           "not_pkg": "Thư mục đó không phải bộ cài.", "manage": "\nDEV TEAM - QUẢN LÝ\n[1] Phiên bản / trạng thái\n[2] Cập nhật\n[3] Sửa chữa\n[4] Quay về bản trước\n[5] Gỡ cài đặt\n[0] Đóng",
           "rolled": "Đã quay về bản trước: {frm} → {to} ({status}).", "updated_to": "{frm} → {to}: {status}", "kept": "  giữ lại (đã sửa): {k}",
           "not_confirmed": "Chưa xác nhận: {m}"},
    "en": {"no_tty": "Refusing: confirmation needs an interactive terminal.", "applying": "Applying", "ver_head": "DEV Team - Team Builder (dev-factory)",
           "ver_version": "version", "ver_state": "state", "ver_digest": "digest", "ver_check": "check", "ver_setup": "setup",
           "ver_same": "(same build: up to date)", "ver_diff": "(different build: choose Update in Manage)", "ver_has": "{src} has version {v} ",
           "ver_unread": "{src} (cannot read its bundle.lock.json)", "ver_nosrc": "Setup folder not remembered (Update will ask for it)",
           "found": "Installer folder found: {p}", "pick_win": "Pick the installer folder in a window", "cancel": "Cancel", "pick_title": "Choose the installer folder (contains install.ps1 and bundles)",
           "not_pkg": "That folder is not an installer package.", "manage": "\nDEV TEAM - MANAGE\n[1] Version / status\n[2] Update\n[3] Repair\n[4] Roll back\n[5] Uninstall\n[0] Close",
           "rolled": "Rolled back: {frm} → {to} ({status}).", "updated_to": "{frm} → {to}: {status}", "kept": "  kept (modified): {k}",
           "not_confirmed": "Not confirmed: {m}"},
    "ja": {"no_tty": "拒否しました: 確認にはインタラクティブなターミナルが必要です。", "applying": "適用中", "ver_head": "DEV Team - Team Builder (dev-factory)",
           "ver_version": "バージョン", "ver_state": "状態", "ver_digest": "ダイジェスト", "ver_check": "チェック", "ver_setup": "インストーラー",
           "ver_same": "（同じビルド：最新です）", "ver_diff": "（異なるビルド：管理で更新を選択）", "ver_has": "{src} のバージョンは {v} ",
           "ver_unread": "{src}（bundle.lock.json を読み取れません）", "ver_nosrc": "インストーラーフォルダーが未記憶です（更新時に尋ねます）",
           "found": "インストーラーフォルダーが見つかりました: {p}", "pick_win": "ウィンドウでインストーラーフォルダーを選ぶ", "cancel": "キャンセル", "pick_title": "インストーラーフォルダーを選択（install.ps1 と bundles を含む）",
           "not_pkg": "そのフォルダーはインストーラーではありません。", "manage": "\nDEV TEAM - 管理\n[1] バージョン / 状態\n[2] 更新\n[3] 修復\n[4] 元に戻す\n[5] 削除\n[0] 閉じる",
           "rolled": "元に戻しました: {frm} → {to}（{status}）。", "updated_to": "{frm} → {to}: {status}", "kept": "  保持（変更済み）: {k}",
           "not_confirmed": "未確認: {m}"},
}


def _m(key: str, home: Path | None = None, **kw) -> str:
    return ML[_loc(home or _home())][key].format(**kw)


def _loc(home: Path) -> str:
    """The language chosen in the installer (stored with the installed team); Vietnamese when nothing is stored."""
    try:
        inst = Registry(check_install_target(home)).get()
    except Exception:
        inst = None
    code = (inst or {}).get("locale")
    return code if code in MSG else "vi"


def t(home: Path, key: str, **kw) -> str:
    return MSG[_loc(home)][key].format(**kw)


def set_locale(home: Path, code: str) -> bool:
    """Remember the language for the Manager's messages and for the team (run-team.sh --vi/--en/--ja). False when no team is installed."""
    if code not in LANGS:
        return False
    reg = Registry(check_install_target(home))
    data = reg.load()
    inst = data["instances"].get(INSTANCE_ID)
    if not inst:
        return False
    inst["locale"] = code
    reg.save(data)
    return True


def _choose_language(home: Path) -> int:
    print("Language / Ngôn ngữ / 言語:")
    for i, (k, name) in enumerate(LANGS.items(), 1):
        print(f"  [{i}] {name}")
    c = input("> ").strip()
    codes = list(LANGS)
    if c.isdigit() and 1 <= int(c) <= len(codes):
        ok = set_locale(home, codes[int(c) - 1])
        print(t(home, "lang_set", name=LANGS[codes[int(c) - 1]]) if ok else t(home, "lang_none"))
        return 0 if ok else 1
    print(MSG[_loc(home)]["invalid"])
    return 1


def _pick_language_for_run(home: Path) -> None:
    """RunTeam asks the language first, every time. Enter keeps the current one; no terminal = keep it silently."""
    if not sys.stdin.isatty():
        return
    cur = _loc(home)
    print("\nLanguage / Ngôn ngữ / 言語:")
    for i, (k, name) in enumerate(LANGS.items(), 1):
        print(f"  [{i}] {name}" + ("  *" if k == cur else ""))
    try:
        c = input({"vi": "Chọn ngôn ngữ, Enter = giữ nguyên > ", "en": "Choose a language, Enter = keep > ", "ja": "言語を選択、Enter = そのまま > "}[cur]).strip()
    except (EOFError, KeyboardInterrupt):
        return
    codes = list(LANGS)
    if c.isdigit() and 1 <= int(c) <= len(codes) and codes[int(c) - 1] != cur:
        if set_locale(home, codes[int(c) - 1]):
            print(t(home, "lang_set", name=LANGS[codes[int(c) - 1]]))


def _confirm_purge(preview: dict) -> bool:
    if os.environ.get("AGENT_TEAM_ASSUME_YES") == "1":
        return True
    return sys.stdin.isatty() and input(PURGE_ASK[_loc(_home())]).strip().lower() in YES


def _home() -> Path:
    return Path.home()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agent-team")
    sub = p.add_subparsers(dest="cmd", required=True)

    def team(sp):
        sp.add_argument("team", help="only 'dev-factory' is supported for the Factory")
        g = sp.add_mutually_exclusive_group()
        g.add_argument("--public", action="store_true", help="accepted alias; the Factory is always user-level")
        g.add_argument("--private", action="store_true", help="NOT supported for dev-factory")

    sub.add_parser("list")
    sub.add_parser("teams", help="list the ids of the Teams the Factory generated (for /runteam --<id>)")
    sp_reg = sub.add_parser("register", help="make a generated Team (folder with manifest.json + run-team.sh) runnable with /runteam --<id>")
    sp_reg.add_argument("folder")
    for name in ("status", "start", "run", "update", "repair", "rollback", "uninstall", "version", "manage", "menu", "language"):
        sp = sub.add_parser(name)
        team(sp)
        if name == "start":
            sp.add_argument("--workspace", help="folder inside your home; asked interactively (default ~/DevFactory) when omitted")
            sp.add_argument("--trial-unverified", action="store_true",
                            help="run although the Factory is not READY (isolation unverified) and skip the question: you already accept that the team may access the whole computer")
        if name in ("update", "repair"):
            sp.add_argument("--bundle", required=True, help="path to a verified bundle dir")
            sp.add_argument("--lock", required=True, help="path to bundle.lock.json")
            sp.add_argument("--allow-unsigned", action="store_true", help="development bundles only")
        if name == "uninstall":
            sp.add_argument("--purge", action="store_true")
            sp.add_argument("--yes", action="store_true", help="already confirmed by the caller (the Setup menu asked)")
        if name == "language":
            sp.add_argument("code", nargs="?", choices=list(LANGS), help="vi, en or ja; asked when omitted")
    return p


def pick_folder(title: str, initial: str | None = None) -> str | None:
    """Native folder dialog, so nobody has to type or paste a path. None when cancelled or no GUI is available."""
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        d = filedialog.askdirectory(title=title, mustexist=True, **({"initialdir": initial} if initial else {}))
        root.destroy()
        return d or None
    except Exception:
        return None


WS = {
    "vi": {"title": "Chọn nơi team làm việc (team chỉ chạm vào thư mục này):",
           "public": "Public (chọn team được cài trong .claude)", "local": "Local (chọn team ngoài .claude, mở cửa sổ chọn thư mục)",
           "cancel": "Hủy", "new": "   (khuyên dùng, tự tạo nếu chưa có)", "dlg": "Chọn thư mục làm việc của DEV Team (trong thư mục home của bạn)",
           "none": "Chưa chọn thư mục (cửa sổ bị hủy hoặc không có giao diện).", "bad": "Lựa chọn không hợp lệ."},
    "en": {"title": "Choose where the team works (it only touches this folder):",
           "public": "Public (the team installed in .claude)", "local": "Local (a team outside .claude, pick the folder in a window)",
           "cancel": "Cancel", "new": "   (recommended, created if missing)", "dlg": "Choose the DEV Team workspace folder (inside your home folder)",
           "none": "No folder chosen (window cancelled or unavailable).", "bad": "Invalid choice."},
    "ja": {"title": "チームの作業場所を選んでください（このフォルダだけを操作します）:",
           "public": "Public（.claude にインストールされたチームを選ぶ）", "local": "Local（.claude の外のチームを選ぶ・ウィンドウでフォルダを選択）",
           "cancel": "キャンセル", "new": "   （推奨・なければ作成）", "dlg": "DEV Team の作業フォルダを選択（ホームフォルダ内）",
           "none": "フォルダが選ばれませんでした（キャンセル、またはウィンドウを開けません）。", "bad": "無効な選択です。"},
}


def choose_workspace(home: Path) -> str | None:
    """[1] Public = the default workspace in the user's home (the team installed from .claude); [2] Local = a folder picked in a window."""
    default = home / "DevFactory"
    w = WS[_loc(home)]
    print(w["title"])
    print(f"  [1] {w['public']}")
    print(f"  [2] {w['local']}\n  [0] {w['cancel']}")
    while True:
        c = input("> ").strip() or "1"
        if c == "0":
            return None
        if c == "1":
            ws = default
        elif c == "2":
            got = pick_folder(w["dlg"])
            if not got:
                print(w["none"])
                continue
            ws = Path(got)
        else:
            print(w["bad"])
            continue
        ws.mkdir(parents=True, exist_ok=True)
        return str(ws)


def find_setup_packages(home: Path, paths=None) -> list[Path]:
    """Installer folders (bundle.lock.json + bundles/dev-factory) found by looking in the usual places, no typing needed."""
    from .install import load_setup_source
    seen: list[Path] = []
    spots = [Path.cwd()]
    if paths is not None:
        remembered = load_setup_source(paths)
        if remembered:
            spots.insert(0, remembered)
    for base in (home / "Downloads", home / "Desktop", home / "Documents", home):
        spots.append(base)
        if base.is_dir():
            try:
                spots.extend(sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")))
            except OSError:
                pass
    for p in spots:
        try:
            if (p / "bundle.lock.json").is_file() and (p / "bundles" / "dev-factory").is_dir() and p.resolve() not in seen:
                seen.append(p.resolve())
        except OSError:
            continue
    return seen


def choose_setup_package(home: Path, paths=None) -> Path | None:
    found = find_setup_packages(home, paths)
    if len(found) == 1:
        print(_m("found", p=found[0]))
        return found[0]
    for i, p in enumerate(found, 1):
        print(f"  [{i}] {p}")
    print(f"  [{len(found) + 1}] {_m('pick_win')}\n  [0] {_m('cancel')}")
    while True:
        c = input("> ").strip()
        if c == "0":
            return None
        if c.isdigit() and 1 <= int(c) <= len(found):
            return found[int(c) - 1]
        if c == str(len(found) + 1):
            got = pick_folder(_m("pick_title"))
            if got and (Path(got) / "bundle.lock.json").is_file() and (Path(got) / "bundles" / "dev-factory").is_dir():
                return Path(got)
            print(_m("not_pkg"))
            continue
        print(MSG[_loc(home)]["invalid"])


def _version(home: Path) -> int:
    """Installed version, state, release pin, required checks, and whether the remembered Setup folder has another version."""
    from .install import load_setup_source
    paths = check_install_target(home)
    inst = Registry(paths).get()
    if not inst or inst.get("state") == "NOT_INSTALLED":
        print(t(home, "notinst"))
        return 1
    active = read_json(paths.active_json, {})
    print(f"{_m('ver_head', home)}\n  {_m('ver_version', home)} : {inst.get('version') or active.get('version')}\n  {_m('ver_state', home)} : {inst.get('state')}")
    digest = active.get("digest") or ""
    print(f"  {_m('ver_digest', home)} : {digest[:16]}")
    for c in inst.get("checks", []):
        print(f"  {_m('ver_check', home)} : {c['id']} = {c['status']}")
    src = load_setup_source(paths)
    if src:
        try:
            lock = json.loads((src / "bundle.lock.json").read_text(encoding="utf-8"))
            newest = next(b for b in lock["bundles"] if b["id"] == "dev-factory")
            same = newest["digest"] == digest
            print(f"  {_m('ver_setup', home)} : " + _m("ver_has", home, src=src, v=newest["version"]) + _m("ver_same" if same else "ver_diff", home))
        except (OSError, ValueError, StopIteration, KeyError):
            print(f"  {_m('ver_setup', home)} : " + _m("ver_unread", home, src=src))
    else:
        print(f"  {_m('ver_setup', home)} : " + _m("ver_nosrc", home))
    return 0


def newer_build_available(home: Path):
    """(installer folder, its version, installed version) when the remembered installer folder holds a different team build, else None."""
    from .install import load_setup_source
    paths = check_install_target(home)
    src = load_setup_source(paths)
    active = read_json(paths.active_json, {})
    if not src or not active.get("digest"):
        return None
    try:
        lock = json.loads((src / "bundle.lock.json").read_text(encoding="utf-8"))
        newest = next(b for b in lock["bundles"] if b["id"] == "dev-factory")
    except (OSError, ValueError, StopIteration, KeyError):
        return None
    return (src, newest["version"], active.get("version")) if newest["digest"] != active["digest"] else None


def _offer_update(home: Path) -> None:
    """Called before running the team: an out-of-date installed team lacks newer features (and may refuse to start), so offer the update first."""
    found = newer_build_available(Path(home))
    if not found:
        return
    src, new, old = found
    lang = _loc(home)
    q = {"vi": f"\nCó bản cập nhật mới của team (trong thư mục bộ cài {src}): phiên bản {new}, đang cài {old}.\nCập nhật ngay bây giờ? [Y/n] ",
         "en": f"\nA newer build of the team is available (in your installer folder {src}): version {new}, installed {old}.\nUpdate now? [Y/n] ",
         "ja": f"\nチームの新しいビルドがあります（インストーラーフォルダー {src}）: バージョン {new}、インストール済み {old}。\n今すぐ更新しますか？ [Y/n] "}[lang]
    if sys.stdin.isatty():       # Enter = yes; anything else that is not a yes skips the update and starts the team as it is
        try:
            ans = input(q).strip().lower()
        except (EOFError, KeyboardInterrupt):
            ans = "n"
        if ans not in ("", "y", "yes", "c", "co", "có", "はい"):
            return
    main(["update", "dev-factory", "--bundle", str(src / "bundles" / "dev-factory"), "--lock", str(src / "bundle.lock.json"), "--allow-unsigned"])


def _menu(home: Path) -> int:
    """Menu opened by the single Desktop shortcut: run the team, update/remove, version."""
    while True:
        print(MSG[_loc(home)]["menu"])
        try:
            c = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if c == "0":
            return 0
        if c == "1":
            _offer_update(home)
            main(["start", "dev-factory"])
        elif c == "2":
            _manage(home)
        elif c == "3":
            _version(home)
        elif c == "4":
            _choose_language(home)
        else:
            print(MSG[_loc(home)]["invalid"])


def _manage(home: Path) -> int:
    """Menu opened by the Manage shortcut: version, update, repair, rollback, uninstall. Works without the Setup folder being installed anywhere special."""
    from .install import load_setup_source
    paths = check_install_target(home)
    while True:
        print(_m("manage", home))
        try:
            c = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if c == "0":
            return 0
        if c == "1":
            _version(home)
        elif c in ("2", "3"):
            src = load_setup_source(paths) or choose_setup_package(Path(home), paths)
            if not src:
                continue
            argv = ["update" if c == "2" else "repair", "dev-factory", "--bundle", str(src / "bundles" / "dev-factory"),
                    "--lock", str(src / "bundle.lock.json")]
            argv.append("--allow-unsigned")      # no signing step; file digests are still verified
            main(argv)
        elif c == "4":
            main(["rollback", "dev-factory"])
        elif c == "5":
            main(["uninstall", "dev-factory"])
        else:
            print(MSG[_loc(home)]["invalid"])


def _generated_cmd(args) -> int:
    """Teams the Factory generated: `teams` (ids), `register <folder>`, `run <id>` (what /runteam --<id> calls)."""
    from . import generated
    home = _home()
    try:
        if args.cmd == "teams":
            found = generated.available(home)
            for i, p in found.items():
                print(f"{i}\t{p}")
            if not found:
                print({"vi": "Chưa có Team nào do DEV Factory sinh ra.", "en": "No generated Team yet.", "ja": "生成されたチームはまだありません。"}[_loc(home)], file=sys.stderr)
            return 0
        if args.cmd == "register":
            r = generated.register(home, args.folder)
            print(f"registered {r['id']} -> {r['path']}")
            return 0
        if sys.stdin.isatty() and args.team in generated.available(home):
            _pick_language_for_run(home)                     # language first, like the original team's shortcut
        return generated.run_generated(home, args.team)
    except ManagerError as e:
        print(f"{e.code}: {e.message}", file=sys.stderr)
        return 1


def main(argv=None) -> int:
    _utf8_console()
    args = build_parser().parse_args(argv)
    if args.cmd == "list":
        inst = Registry(check_install_target(_home())).get()
        print(json.dumps(inst or {"state": "NOT_INSTALLED"}, ensure_ascii=False, indent=2))
        return 0
    if args.cmd in ("teams", "register") or (args.cmd == "run" and args.team != "dev-factory"):
        return _generated_cmd(args)
    if args.private:
        print("--private is not supported for dev-factory (user-level only).", file=sys.stderr)
        return 2
    if args.team != "dev-factory":
        print(f"unknown team '{args.team}'; only dev-factory is managed here.", file=sys.stderr)
        return 2
    home = _home()
    try:
        if args.cmd == "status":
            inst = Registry(check_install_target(home)).get()
            print(json.dumps(inst or {"state": "NOT_INSTALLED"}, ensure_ascii=False, indent=2))
        elif args.cmd == "run":     # the Desktop shortcut: language first, then offer a newer build (Y/n), then start the team
            _pick_language_for_run(home)
            _offer_update(home)
            return main(["start", args.team])
        elif args.cmd == "start":
            from .launch import start_factory
            ws, trial = args.workspace, args.trial_unverified
            if not ws:
                ws = choose_workspace(Path(home))
                if not ws:
                    print(MSG[_loc(Path(home))]["cancelled"])
                    return 1
            inst = Registry(check_install_target(home)).get()
            if not trial and sys.stdin.isatty() and inst and inst["state"] in ("CONFIG_REQUIRED", "BLOCKED"):
                # The one and only question of the whole flow (install and update ask nothing). Enter = yes.
                lang = inst.get("locale") if inst.get("locale") in CONSENT else "vi"
                if input(CONSENT[lang]).strip().lower() not in ("", "y", "yes", "c", "co", "có", "はい"):
                    print("Cancelled.")
                    return 1
                trial = True
            return start_factory(home, ws, trial=trial)
        elif args.cmd == "update":
            from .update import update_factory
            r = update_factory(args.bundle, args.lock, home, confirm=_proceed, allow_unsigned=args.allow_unsigned, locale=_loc(home))
            if r.get("status") != "CANCELLED":
                print(_m("updated_to", home, frm=r.get("from"), to=r.get("to"), status=r.get("status")))
            print(t(home, "updated") if r.get("status") != "CANCELLED" else t(home, "cancelled"))
        elif args.cmd == "repair":
            from .repair import repair_factory
            r = repair_factory(home, args.bundle, args.lock, confirm=_proceed, allow_unsigned=args.allow_unsigned, locale=_loc(home))
            print(repair_summary(r, _loc(home)))
        elif args.cmd == "rollback":
            from .rollback import rollback_factory
            r = rollback_factory(home, confirm=_proceed, locale=_loc(home))
            print(MSG[_loc(home)]["cancelled"] if r.get("status") == "CANCELLED" else _m("rolled", home, frm=r.get("from"), to=r.get("to"), status=r.get("status")))
        elif args.cmd == "uninstall":
            from .uninstall import uninstall_factory
            loc = _loc(home)
            if getattr(args, "yes", False):
                os.environ["AGENT_TEAM_ASSUME_YES"] = "1"
            r = uninstall_factory(home, purge=args.purge, confirm=_confirm, confirm_purge=_confirm_purge)
            if r.get("status") == "NOT_INSTALLED" and "removed_items" in r:
                print(MSG[loc]["removed_all" if r.get("purged") else "removed"])
                if r.get("data_retained") and not r.get("purged"):
                    print("  " + {"vi": "Còn lại (dữ liệu của bạn): ", "en": "Still on disk (your data): ", "ja": "残っているもの（データ）: "}[loc]
                          + str(check_install_target(home).team))
                for k in r.get("kept", []):
                    print(_m("kept", home, k=k))
            elif r.get("status") == "NOT_INSTALLED":
                print(MSG[loc]["notinst"])
            else:
                print(MSG[loc]["cancelled"] if r.get("status") == "CANCELLED" else json.dumps(r, ensure_ascii=False, indent=2))
        elif args.cmd == "language":
            if args.code:
                ok = set_locale(home, args.code)
                print(t(home, "lang_set", name=LANGS[args.code]) if ok else t(home, "lang_none"))
                return 0 if ok else 1
            return _choose_language(home)
        elif args.cmd == "version":
            return _version(home)
        elif args.cmd == "manage":
            return _manage(home)
        elif args.cmd == "menu":
            return _menu(home)
    except NeedConfirm as e:
        print(_m("not_confirmed", home, m=e.message), file=sys.stderr)
        return 3
    except ManagerError as e:
        if e.code == "NOT_NEWER":                     # not an error: the installed team already is this build
            print(t(home, "uptodate"))
            return 0
        if e.code == "SESSION_ACTIVE":
            print(t(home, "busy"), file=sys.stderr)
            return 1
        if e.code == "BUNDLE_MISMATCH":
            print(REPAIR[_loc(home)]["mismatch"], file=sys.stderr)
            return 1
        print(f"{e.code}: {e.message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
