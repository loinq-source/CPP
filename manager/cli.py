"""agent-team CLI. Destructive operations always preview and need typed confirmation (no --yes)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .install import InstallError, NeedConfirm
from .registry import Registry
from .security import check_install_target
from .utils import ManagerError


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
    for name in ("status", "start", "update", "repair", "rollback", "uninstall"):
        sp = sub.add_parser(name)
        team(sp)
        if name == "start":
            sp.add_argument("--workspace", required=True)
            sp.add_argument("--trial-unverified", action="store_true",
                            help="run although the Factory is not READY (isolation unverified); asks for typed acceptance")
        if name in ("update", "repair"):
            sp.add_argument("--bundle", required=True, help="path to a verified bundle dir")
            sp.add_argument("--lock", required=True, help="path to bundle.lock.json")
            sp.add_argument("--allow-unsigned", action="store_true", help="development bundles only")
        if name == "uninstall":
            sp.add_argument("--purge", action="store_true")
    return p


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
            return start_factory(home, args.workspace, trial=args.trial_unverified)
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
    except NeedConfirm as e:
        print(f"Not confirmed: {e.message}", file=sys.stderr)
        return 3
    except ManagerError as e:
        print(f"{e.code}: {e.message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
