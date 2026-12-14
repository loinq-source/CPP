#!/usr/bin/env python3
"""Pick the id of a Team the Factory generates (the id used by `/runteam --<id>`). Stdlib only, read only.

  team_id.py suggest --domain "<text>" [--want <id>] [--home <dir>]   -> JSON {id, reason, taken}
  team_id.py check <id> [--home <dir>]                                -> JSON {id, ok, reason, taken}  (exit 0 only when valid and free)

The rules mirror the Manager (manager/generated.py: ID_RE, RESERVED, registry file, ~/DevFactory scan). This team is standalone, so the
constants are declared here; keep them in step with the Manager.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ID_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")           # same as manager/generated.py
RESERVED = {"dev-factory", "run-team", "runteam", "agent-team"}          # same as manager/generated.py
SCAN_ROOTS = ("DevFactory",)                                              # same as manager/generated.py (depth 2 under HOME)
REGISTRY = Path(".claude") / "agent-team" / "registry" / "generated-teams.json"
SLUG_MAX = 24


def slugify(text) -> str:
    """kebab-case [a-z0-9-], accents removed (Vietnamese đ -> d), at most 24 characters; 'team' when nothing usable is left."""
    s = unicodedata.normalize("NFKD", str(text or "").replace("đ", "d").replace("Đ", "D")).lower()
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:SLUG_MAX].strip("-")
    return s or "team"


def validate(tid) -> tuple[bool, str]:
    if not isinstance(tid, str) or not tid:
        return False, "the id is empty"
    if tid in RESERVED:
        return False, f"'{tid}' is reserved (the original team and the commands use it)"
    if tid.startswith("-") or tid.endswith("-"):
        return False, "the id must not start or end with '-'"
    if not ID_RE.fullmatch(tid):
        return False, "use lowercase letters, digits and '-' only (at most 40 characters)"
    return True, "ok"


def _manifest_id(folder: Path):
    try:
        m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    i = m.get("id") if isinstance(m, dict) else None
    return i if isinstance(i, str) and validate(i)[0] else None


def taken_ids(home=None) -> set:
    """Ids already used by generated Teams: the Manager's registry (entries whose folder still holds that id) plus a scan of
    ~/DevFactory two levels deep. Read only; a broken file is skipped."""
    home = Path(home) if home else Path.home()
    out: set = set()
    try:
        reg = json.loads((home / REGISTRY).read_text(encoding="utf-8"))
        teams = reg.get("teams") if isinstance(reg, dict) else None
        for tid, e in (teams.items() if isinstance(teams, dict) else []):
            p = e.get("path") if isinstance(e, dict) else None
            if validate(tid)[0] and isinstance(p, str) and _manifest_id(Path(p)) == tid:
                out.add(tid)
    except (OSError, ValueError):
        pass
    for root in SCAN_ROOTS:
        base = home / root
        try:
            level1 = sorted(base.iterdir()) if base.is_dir() else []
            for d1 in level1:
                for cand in (d1, *(sorted(d1.iterdir()) if d1.is_dir() and not d1.is_symlink() else [])):
                    tid = _manifest_id(cand) if cand.is_dir() else None
                    if tid:
                        out.add(tid)
        except OSError:
            continue
    return out


def suggest(base, taken) -> str:
    """base when it is free and valid; otherwise the stem (base without trailing digits) with the next free number: dev, dev2, dev3 / devinter, devinter2."""
    taken = set(taken)
    base = slugify(base)
    if validate(base)[0] and base not in taken:
        return base
    stem = re.sub(r"\d+$", "", base).strip("-") or base
    n = 2
    while True:
        suffix = str(n)
        cand = stem[: SLUG_MAX - len(suffix)].rstrip("-") + suffix
        if validate(cand)[0] and cand not in taken:
            return cand
        n += 1


def decide(domain="", want=None, home=None) -> dict:
    taken = taken_ids(home)
    reason = ""
    if want:
        ok, why = validate(want)
        if ok and want not in taken:
            return {"id": want, "reason": "the id you asked for is valid and free", "taken": sorted(taken)}
        base = slugify(want) if not ok else want
        reason = ("the id you asked for is not valid (" + why + ")" if not ok else f"'{want}' is already used") + "; "
    else:
        base = slugify(domain)
    tid = suggest(base, taken)
    reason += "free id from the domain" if tid == base and not want else f"next free id for '{base}'"
    return {"id": tid, "reason": reason, "taken": sorted(taken)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="team_id", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("suggest")
    s.add_argument("--domain", default="")
    s.add_argument("--want")
    s.add_argument("--home")
    c = sub.add_parser("check")
    c.add_argument("id")
    c.add_argument("--home")
    a = p.parse_args(argv)
    if a.cmd == "suggest":
        print(json.dumps(decide(a.domain, a.want, a.home), ensure_ascii=False, indent=2))
        return 0
    ok, why = validate(a.id)
    taken = taken_ids(a.home)
    free = ok and a.id not in taken
    print(json.dumps({"id": a.id, "ok": free, "reason": why if not ok else ("ok" if free else "already used by another generated Team"), "taken": sorted(taken)}, ensure_ascii=False, indent=2))
    return 0 if free else 1


if __name__ == "__main__":
    sys.exit(main())
