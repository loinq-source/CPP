#!/usr/bin/env python3
"""Staff profiles for the teams the Factory builds (the work of the staff-creator teammate). Stdlib only.

A profile is the PERSON of a team member: name, gender, age, title, personality, speaking style, language, voice, colour.
It is never configuration: skills, hooks, tools, permissions, MCP, model and the agent file belong to the team's own source and
are refused here by design (only the fields below are accepted, and a stored file with any other key is rejected).

  staff_profiles.py roster  --source <team source dir>       who is in a team (reads .claude/agents/*.md and manifest.json; read only)
  staff_profiles.py create  --team T --id I --name N --gender female --lang vi [--age 30 --title ... --personality ... --speech ...
                            --voice-engine ... --voice-id ... --voice-speed 1.0 --voice-pitch 0 --color #rrggbb --note ...]
  staff_profiles.py update  --team T --id I [any of the fields]
  staff_profiles.py show    --team T --id I
  staff_profiles.py list    --team T
  staff_profiles.py retire  --team T --id I                  marks the profile retired (nothing is ever deleted)

Profiles live in results/staff/<team>/<id>.json (under $AGENT_TEAM_STAFF_DIR when set; tests use it).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GENDERS = {"male", "female", "other"}
LANGS = {"vi", "en", "ja"}
ENGINES = {"vieneu", "voicevox", "browser", "none", "other"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
SECRET_RE = re.compile(r"(?i)(secret|token|passw(or)?d|api[_-]?key|bearer|private[_ -]?key)\s*[:=]|sk-[a-z0-9]{8,}|-----BEGIN")
TEXT_FIELDS = {"name": 60, "title": 80, "personality": 400, "speech": 400, "note": 600}
ALLOWED = {"id", "team", "name", "gender", "age", "title", "personality", "speech", "language", "voice", "color", "note", "status", "updated"}
VOICE_KEYS = {"engine", "voice_id", "speed", "pitch"}
FORBIDDEN_HINT = "skills, hooks, tools, permissions, MCP and model are the team's configuration, not part of a person; this tool never touches them"


class StaffError(Exception):
    pass


def base() -> Path:
    return Path(os.environ.get("AGENT_TEAM_STAFF_DIR") or ROOT / "results" / "staff")


def _check_id(kind: str, v: str) -> str:
    if not isinstance(v, str) or not ID_RE.fullmatch(v):
        raise StaffError(f"{kind} must be lowercase letters, digits and '-' (max 41 characters)")
    return v


def _path(team: str, mid: str) -> Path:
    return base() / _check_id("team", team) / (_check_id("id", mid) + ".json")


def validate(p: dict) -> dict:
    """Reject anything that is not a person's trait. Returns the profile."""
    extra = set(p) - ALLOWED
    if extra:
        raise StaffError(f"field(s) not allowed: {sorted(extra)}. {FORBIDDEN_HINT}")
    if p.get("gender") not in GENDERS:
        raise StaffError("gender must be male, female or other")
    if p.get("language") not in LANGS:
        raise StaffError("language must be vi, en or ja")
    if not p.get("name"):
        raise StaffError("name is required")
    for k, n in TEXT_FIELDS.items():
        v = p.get(k)
        if v is None:
            continue
        if not isinstance(v, str) or len(v) > n:
            raise StaffError(f"{k} must be text up to {n} characters")
        if SECRET_RE.search(v):
            raise StaffError(f"{k} looks like a secret; never put credentials in a profile")
    age = p.get("age")
    if age is not None and not (isinstance(age, int) and 16 <= age <= 80):
        raise StaffError("age must be a whole number from 16 to 80")
    if p.get("color") is not None and not COLOR_RE.fullmatch(str(p["color"])):
        raise StaffError("color must look like #1a2b3c")
    v = p.get("voice")
    if v is not None:
        if not isinstance(v, dict) or set(v) - VOICE_KEYS:
            raise StaffError(f"voice may only have {sorted(VOICE_KEYS)}")
        if v.get("engine") is not None and v["engine"] not in ENGINES:
            raise StaffError(f"voice engine must be one of {sorted(ENGINES)}")
        if v.get("voice_id") is not None and (not isinstance(v["voice_id"], str) or len(v["voice_id"]) > 80 or SECRET_RE.search(v["voice_id"])):
            raise StaffError("voice_id must be a short name")
        if v.get("speed") is not None and not (isinstance(v["speed"], (int, float)) and 0.5 <= v["speed"] <= 2.0):
            raise StaffError("voice speed must be between 0.5 and 2.0")
        if v.get("pitch") is not None and not (isinstance(v["pitch"], (int, float)) and -12 <= v["pitch"] <= 12):
            raise StaffError("voice pitch must be between -12 and 12")
    return p


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _fields(a) -> dict:
    out: dict = {}
    for k, key in (("name", "name"), ("gender", "gender"), ("lang", "language"), ("age", "age"), ("title", "title"), ("personality", "personality"),
                   ("speech", "speech"), ("color", "color"), ("note", "note")):
        v = getattr(a, k, None)
        if v is not None:
            out[key] = v
    voice = {k: v for k, v in (("engine", getattr(a, "voice_engine", None)), ("voice_id", getattr(a, "voice_id", None)),
                               ("speed", getattr(a, "voice_speed", None)), ("pitch", getattr(a, "voice_pitch", None))) if v is not None}
    if voice:
        out["voice"] = voice
    return out


def create(a) -> dict:
    path = _path(a.team, a.id)
    if path.exists():
        raise StaffError("this profile already exists; use update")
    p = {"id": a.id, "team": a.team, "status": "active", **_fields(a)}
    p["updated"] = int(time.time())
    _write(path, validate(p))
    return p


def load(team: str, mid: str) -> dict:
    path = _path(team, mid)
    if not path.is_file():
        raise StaffError("no such profile")
    p = json.loads(path.read_text(encoding="utf-8"))
    validate(p)                                   # a hand-edited file with configuration keys is refused, not silently used
    return p


def update(a) -> dict:
    p = load(a.team, a.id)
    new = _fields(a)
    if not new:
        raise StaffError("nothing to change")
    voice = {**(p.get("voice") or {}), **new.pop("voice", {})}
    p.update(new)
    if voice:
        p["voice"] = voice
    p["updated"] = int(time.time())
    _write(_path(a.team, a.id), validate(p))
    return p


def retire(a) -> dict:
    p = load(a.team, a.id)
    p["status"] = "retired"
    p["updated"] = int(time.time())
    _write(_path(a.team, a.id), validate(p))
    return p


def listing(team: str) -> list[dict]:
    d = base() / _check_id("team", team)
    out = []
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            p = validate(json.loads(f.read_text(encoding="utf-8")))
        except (ValueError, StaffError):
            continue
        out.append({k: p.get(k) for k in ("id", "name", "gender", "language", "title", "status")})
    return out


def roster(source: str) -> list[dict]:
    """Who is in a team: the agent files of a team source folder. Read only; names, roles and descriptions, nothing else."""
    root = Path(source).resolve()
    cwd = Path.cwd().resolve()
    if cwd not in (root, *root.parents):
        raise StaffError("the team source must be inside the workspace")
    agents = root / ".claude" / "agents"
    out = []
    for f in sorted(agents.glob("*.md")) if agents.is_dir() else []:
        text = f.read_text(encoding="utf-8", errors="replace")
        m = re.match(r"^---\n(.*?)\n---", text, re.S)
        fm = {}
        for line in (m.group(1).splitlines() if m else []):
            if ":" in line:
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip()
        out.append({"id": fm.get("name", f.stem), "description": fm.get("description", "")[:200], "file": str(f.relative_to(root))})
    if not out and (root / "manifest.json").is_file():
        try:
            for ag in json.loads((root / "manifest.json").read_text(encoding="utf-8")).get("agents", []):
                out.append({"id": ag.get("id"), "description": "", "file": ag.get("path")})
        except ValueError:
            pass
    return out


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="staff_profiles", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def person(sp, required):
        sp.add_argument("--team", required=True)
        sp.add_argument("--id", required=True)
        sp.add_argument("--name", required=required)
        sp.add_argument("--gender", choices=sorted(GENDERS), required=required)
        sp.add_argument("--lang", choices=sorted(LANGS), required=required)
        sp.add_argument("--age", type=int)
        sp.add_argument("--title")
        sp.add_argument("--personality")
        sp.add_argument("--speech")
        sp.add_argument("--color")
        sp.add_argument("--note")
        sp.add_argument("--voice-engine", dest="voice_engine", choices=sorted(ENGINES))
        sp.add_argument("--voice-id", dest="voice_id")
        sp.add_argument("--voice-speed", dest="voice_speed", type=float)
        sp.add_argument("--voice-pitch", dest="voice_pitch", type=float)

    person(sub.add_parser("create"), True)
    person(sub.add_parser("update"), False)
    for n in ("show", "retire"):
        sp = sub.add_parser(n)
        sp.add_argument("--team", required=True)
        sp.add_argument("--id", required=True)
    sp = sub.add_parser("list")
    sp.add_argument("--team", required=True)
    sp = sub.add_parser("roster")
    sp.add_argument("--source", required=True)
    return p


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        if a.cmd == "create":
            out = create(a)
        elif a.cmd == "update":
            out = update(a)
        elif a.cmd == "retire":
            out = retire(a)
        elif a.cmd == "show":
            out = load(a.team, a.id)
        elif a.cmd == "list":
            out = listing(a.team)
        else:
            out = roster(a.source)
    except StaffError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
