"""agent-team CLI. Install/update/repair/rollback run without a question; the one consent is asked when the team starts; uninstall (deleting) still needs a typed confirmation (no --yes)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .install import InstallError, NeedConfirm
from .registry import Registry
from .security import check_install_target
from .utils import ManagerError, read_json


def _confirm(preview: dict) -> bool:
    if not sys.stdin.isatty():
        print("Refusing: confirmation needs an interactive terminal.", file=sys.stderr)
        return False
    print(json.dumps(preview, ensure_ascii=False, indent=2))
    return input("Type 'dev-factory' to confirm: ").strip() == "dev-factory"


def _proceed(preview: dict) -> bool:
    """Install / update / repair / rollback run without a question (the user decided: one consent only, asked when the team starts)."""
    print("Applying: " + ", ".join(f"{k}={v}" for k, v in preview.items() if isinstance(v, (str, int)) and k in ("action", "from", "to", "version", "target"))[:200])
    return True


CONSENT = {
    "vi": "Team DEV Factory sẽ chạy Claude Code bằng quyền tài khoản của bạn, trong thư mục đã chọn. Máy chưa có sandbox nên team có thể truy cập mọi thứ mà tài khoản của bạn truy cập được "
          "(hook và luật chỉ là lớp bảo vệ thứ hai). Đừng dùng thư mục chứa bí mật.\nBạn có xác nhận cho team này truy cập toàn bộ máy tính để làm việc không? [y/N] ",
    "en": "The DEV Factory team runs Claude Code with your account's rights, in the folder you chose. There is no sandbox here, so the team can reach everything your account can reach "
          "(hooks and rules are only a second layer). Do not use a folder with secrets.\nDo you confirm that this team may access the whole computer to do its work? [y/N] ",
    "ja": "DEV Factory チームはあなたのアカウント権限で、選んだフォルダー内で Claude Code を実行します。サンドボックスが無いため、アカウントがアクセスできるものすべてに届き得ます"
          "（フック等は第二の防御層にすぎません）。機密のあるフォルダーは使わないでください。\nこのチームが作業のためにコンピューター全体へアクセスすることを承認しますか？ [y/N] ",
}


def _confirm_purge(preview: dict) -> bool:
    print(json.dumps(preview, ensure_ascii=False, indent=2))
    return sys.stdin.isatty() and input("Type 'purge' to DELETE data and backups: ").strip() == "purge"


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
    for name in ("status", "start", "run", "update", "repair", "rollback", "uninstall", "version", "manage", "menu"):
        sp = sub.add_parser(name)
        team(sp)
        if name == "start":
            sp.add_argument("--workspace", help="folder inside your home; asked interactively (default ~/DevFactory) when omitted")
            sp.add_argument("--trial-unverified", action="store_true",
                            help="run although the Factory is not READY (isolation unverified); asks for typed acceptance")
        if name in ("update", "repair"):
            sp.add_argument("--bundle", required=True, help="path to a verified bundle dir")
            sp.add_argument("--lock", required=True, help="path to bundle.lock.json")
            sp.add_argument("--allow-unsigned", action="store_true", help="development bundles only")
        if name == "uninstall":
            sp.add_argument("--purge", action="store_true")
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


def choose_workspace(home: Path) -> str | None:
    """Workspace chosen by number or a folder dialog; the default lives in the user's home (found automatically)."""
    default = home / "DevFactory"
    others = sorted(p for p in home.iterdir() if p.is_dir() and (p / "dev-factory" / "run-team.sh").is_file()) if home.is_dir() else []
    opts = [default] + [p for p in others if p != default]
    print("Choose where the team works (it only touches this folder):")
    for i, p in enumerate(opts, 1):
        print(f"  [{i}] {p}" + ("   (recommended, created if missing)" if p == default and not p.exists() else ""))
    print(f"  [{len(opts) + 1}] Pick another folder in a window\n  [0] Cancel")
    while True:
        c = input("> ").strip() or "1"
        if c == "0":
            return None
        if c.isdigit() and 1 <= int(c) <= len(opts):
            ws = opts[int(c) - 1]
        elif c == str(len(opts) + 1):
            got = pick_folder("Choose the DEV Team workspace folder (inside your home folder)")
            if not got:
                print("No folder chosen (window cancelled or unavailable).")
                continue
            ws = Path(got)
        else:
            print("Invalid choice.")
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
        print(f"Installer folder found: {found[0]}")
        return found[0]
    for i, p in enumerate(found, 1):
        print(f"  [{i}] {p}")
    print(f"  [{len(found) + 1}] Pick the installer folder in a window\n  [0] Cancel")
    while True:
        c = input("> ").strip()
        if c == "0":
            return None
        if c.isdigit() and 1 <= int(c) <= len(found):
            return found[int(c) - 1]
        if c == str(len(found) + 1):
            got = pick_folder("Choose the installer folder (contains install.ps1 and bundles)")
            if got and (Path(got) / "bundle.lock.json").is_file() and (Path(got) / "bundles" / "dev-factory").is_dir():
                return Path(got)
            print("That folder is not an installer package.")
            continue
        print("Invalid choice.")


def _version(home: Path) -> int:
    """Installed version, state, release pin, required checks, and whether the remembered Setup folder has another version."""
    from .install import load_setup_source
    paths = check_install_target(home)
    inst = Registry(paths).get()
    if not inst or inst.get("state") == "NOT_INSTALLED":
        print("DEV Team is not installed.")
        return 1
    active = read_json(paths.active_json, {})
    print(f"DEV Team - Team Builder (dev-factory)\n  version : {inst.get('version') or active.get('version')}\n  state   : {inst.get('state')}")
    digest = active.get("digest") or ""
    print(f"  digest  : {digest[:16]}")
    for c in inst.get("checks", []):
        print(f"  check   : {c['id']} = {c['status']}")
    src = load_setup_source(paths)
    if src:
        try:
            lock = json.loads((src / "bundle.lock.json").read_text(encoding="utf-8"))
            newest = next(b for b in lock["bundles"] if b["id"] == "dev-factory")
            same = newest["digest"] == digest
            print(f"  setup   : {src} has version {newest['version']} " + ("(same build: up to date)" if same else "(different build: choose Update in Manage)"))
        except (OSError, ValueError, StopIteration, KeyError):
            print(f"  setup   : {src} (cannot read its bundle.lock.json)")
    else:
        print("  setup   : Setup folder not remembered (Update will ask for it)")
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
    print(f"\nA newer build of the team is in your installer folder ({src}): version {new}, installed {old}.")
    print("Updating it now (no question asked).")
    main(["update", "dev-factory", "--bundle", str(src / "bundles" / "dev-factory"), "--lock", str(src / "bundle.lock.json"), "--allow-unsigned"])


def _menu(home: Path) -> int:
    """Menu opened by the single Desktop shortcut: run the team, update/remove, version."""
    while True:
        print("\nDEV TEAM - TEAM BUILDER\n[1] Run the team\n[2] Update / repair / uninstall\n[3] Check version\n[0] Close")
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
        else:
            print("Invalid choice.")


def _manage(home: Path) -> int:
    """Menu opened by the Manage shortcut: version, update, repair, rollback, uninstall. Works without the Setup folder being installed anywhere special."""
    from .install import load_setup_source
    paths = check_install_target(home)
    while True:
        print("\nDEV TEAM - MANAGE\n[1] Version / status\n[2] Update\n[3] Repair\n[4] Roll back\n[5] Uninstall\n[0] Close")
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
            print("Invalid choice.")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "list":
        inst = Registry(check_install_target(_home())).get()
        print(json.dumps(inst or {"state": "NOT_INSTALLED"}, ensure_ascii=False, indent=2))
        return 0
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
        elif args.cmd == "run":     # the Desktop shortcut: pick up a newer build (no question), then start the team
            _offer_update(home)
            return main(["start", args.team])
        elif args.cmd == "start":
            from .launch import start_factory
            ws, trial = args.workspace, args.trial_unverified
            if not ws:
                ws = choose_workspace(Path(home))
                if not ws:
                    print("Cancelled.")
                    return 1
            inst = Registry(check_install_target(home)).get()
            if not trial and sys.stdin.isatty() and inst and inst["state"] in ("CONFIG_REQUIRED", "BLOCKED"):
                # The one and only question of the whole flow (install and update ask nothing).
                lang = inst.get("locale") if inst.get("locale") in CONSENT else "vi"
                if input(CONSENT[lang]).strip().lower() not in ("y", "yes", "c", "co", "có"):
                    print("Cancelled.")
                    return 1
                trial = True
            return start_factory(home, ws, trial=trial)
        elif args.cmd == "update":
            from .update import update_factory
            r = update_factory(args.bundle, args.lock, home, confirm=_proceed, allow_unsigned=args.allow_unsigned)
            print(json.dumps({k: v for k, v in r.items() if k != "checks"}, ensure_ascii=False, indent=2))
        elif args.cmd == "repair":
            from .repair import repair_factory
            r = repair_factory(home, args.bundle, args.lock, confirm=_proceed, allow_unsigned=args.allow_unsigned)
            print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
        elif args.cmd == "rollback":
            from .rollback import rollback_factory
            print(json.dumps(rollback_factory(home, confirm=_proceed), ensure_ascii=False, indent=2))
        elif args.cmd == "uninstall":
            from .uninstall import uninstall_factory
            r = uninstall_factory(home, purge=args.purge, confirm=_confirm, confirm_purge=_confirm_purge)
            print(json.dumps(r, ensure_ascii=False, indent=2))
        elif args.cmd == "version":
            return _version(home)
        elif args.cmd == "manage":
            return _manage(home)
        elif args.cmd == "menu":
            return _menu(home)
    except NeedConfirm as e:
        print(f"Not confirmed: {e.message}", file=sys.stderr)
        return 3
    except ManagerError as e:
        print(f"{e.code}: {e.message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
