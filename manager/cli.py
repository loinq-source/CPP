"""agent-team CLI. Destructive operations always preview and need typed confirmation (no --yes)."""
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
    for name in ("status", "start", "update", "repair", "rollback", "uninstall", "version", "manage", "menu"):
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
            src = load_setup_source(paths)
            if not src:
                typed = input("Folder of the Setup package (contains bundles/ and bundle.lock.json): ").strip()
                src = Path(typed) if typed else None
            if not src or not (src / "bundle.lock.json").is_file() or not (src / "bundles" / "dev-factory").is_dir():
                print("That folder is not a Setup package.")
                continue
            argv = ["update" if c == "2" else "repair", "dev-factory", "--bundle", str(src / "bundles" / "dev-factory"),
                    "--lock", str(src / "bundle.lock.json")]
            if input("This bundle is not signed (no trust root yet). Allow it? [y/N] ").strip().lower() in ("y", "yes"):
                argv.append("--allow-unsigned")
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
        elif args.cmd == "start":
            from .launch import start_factory
            ws, trial = args.workspace, args.trial_unverified
            if not ws:
                default = Path(home) / "DevFactory"
                ws = input(f"Workspace folder (inside your home) [{default}]: ").strip() or str(default)
                if not Path(ws).exists():
                    if input(f"{ws} does not exist. Create it? [y/N] ").strip().lower() not in ("y", "yes"):
                        print("Cancelled.")
                        return 1
                    Path(ws).mkdir(parents=True)
            inst = Registry(check_install_target(home)).get()
            if not trial and sys.stdin.isatty() and inst and inst["state"] in ("CONFIG_REQUIRED", "BLOCKED"):
                print("The DEV Team is NOT READY: strict isolation (sandbox/ACL) is unverified.\n"
                      "A trial run is protected only by permission prompts, deny rules and hooks (a second layer, not a sandbox).\n"
                      "Do not use a folder with secrets or important data. The install state is not changed.")
                if input("Run the trial with this risk? [y/N] ").strip().lower() not in ("y", "yes"):
                    print("Cancelled.")
                    return 1
                trial = True
            return start_factory(home, ws, trial=trial)
        elif args.cmd == "update":
            from .update import update_factory
            r = update_factory(args.bundle, args.lock, home, confirm=_confirm, allow_unsigned=args.allow_unsigned)
            print(json.dumps({k: v for k, v in r.items() if k != "checks"}, ensure_ascii=False, indent=2))
        elif args.cmd == "repair":
            from .repair import repair_factory
            r = repair_factory(home, args.bundle, args.lock, confirm=_confirm, allow_unsigned=args.allow_unsigned)
            print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
        elif args.cmd == "rollback":
            from .rollback import rollback_factory
            print(json.dumps(rollback_factory(home, confirm=_confirm), ensure_ascii=False, indent=2))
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
