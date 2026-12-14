#!/usr/bin/env python3
"""The cast of a team: config/roster.json is the single source (the Boss, the Lead and every member). Stdlib only.

Every part that needs to know who is on the team (the page, the chat, the voices, the hooks, the validator) reads it here, so no
role id is written into code. A reader that finds no roster.json (an old team) falls back to the ids it was written for.

config/roster.json:
  {"schema_version": 1, "team_id": "...", "cast": [ENTRY, ...]}
ENTRY (kind: boss | lead | dispatcher | research | member):
  id, kind, colour "#rrggbb", seat {"row": n, "col": n} (the Boss has {"row": "boss", "col": 0}: his own office),
  names {en, vi, ja}   first names,   titles {en, vi, ja},   gender male|female,   age,
  traits {en, vi, ja}  character,     speech {en, vi, ja}    way of talking,
  duty (optional)      "mcp" | "staff": the member who runs MCP proposals / staff profiles (the hooks gate those commands on it),
  voice (lead and members) {"vi": preset, "ja_core": VOICEVOX Core voice, "ja_app": VOICEVOX app voice, "speed": 1.0}
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("vi", "en", "ja")
KINDS = ("boss", "lead", "dispatcher", "research", "member")
BOSS_NAMES = {"en": "Boss", "vi": "Sếp tổng", "ja": "社長"}
GENDER_WORD = {"vi": {"male": "nam", "female": "nữ"}, "en": {"male": "male", "female": "female"},
               "ja": {"male": "男性", "female": "女性"}}
COLOUR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def path(root: Path | None = None) -> Path:
    return (root or ROOT) / "config" / "roster.json"


def load(root: Path | None = None) -> dict | None:
    """The roster, or None when the team has none (or it is unreadable)."""
    try:
        r = json.loads(path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return r if isinstance(r, dict) and isinstance(r.get("cast"), list) else None


def cast(root: Path | None = None) -> list[dict]:
    r = load(root)
    return [e for e in r["cast"] if isinstance(e, dict) and isinstance(e.get("id"), str)] if r else []


def ids_of_kind(kind: str, root: Path | None = None) -> list[str]:
    return [e["id"] for e in cast(root) if e.get("kind") == kind]


def id_of_kind(kind: str, root: Path | None = None, default: str | None = None) -> str | None:
    """The id of the (single) member of this kind; `default` when there is no roster (the id the old code used)."""
    if load(root) is None:
        return default
    ids = ids_of_kind(kind, root)
    return ids[0] if ids else None


def id_of_duty(duty: str, root: Path | None = None, default: str | None = None) -> str | None:
    """The id of the member with this duty ("mcp" or "staff"); `default` when there is no roster; None when the team has nobody for it."""
    if load(root) is None:
        return default
    for e in cast(root):
        if e.get("duty") == duty:
            return e["id"]
    return None


def names(lang: str, root: Path | None = None) -> dict[str, str]:
    """id -> first name in `lang` for the Lead and the members (the Boss is not an agent). Empty without a roster."""
    out = {}
    for e in cast(root):
        if e.get("kind") != "boss":
            n = (e.get("names") or {}).get(lang) or (e.get("names") or {}).get("en")
            if isinstance(n, str) and n:
                out[e["id"]] = n
    return out


def validate(r: dict | None, agent_ids: list[str], max_members: int = 12) -> list[str]:
    """Problems of a roster against the team's agents (manifest agent ids == agent files). Empty list = fine."""
    if r is None:
        return ["config/roster.json missing or unreadable"]
    bad: list[str] = []
    entries = [e for e in r.get("cast", []) if isinstance(e, dict)]
    ids = [e.get("id") for e in entries]
    if len(set(ids)) != len(ids):
        bad.append("duplicate id in the roster")
    for e in entries:
        i = e.get("id")
        if e.get("kind") not in KINDS:
            bad.append(f"{i}: kind must be one of {KINDS}")
        if not (isinstance(e.get("colour"), str) and COLOUR_RE.match(e["colour"])):
            bad.append(f"{i}: colour must be #rrggbb")
        for k in ("names", "titles"):
            if not all(isinstance((e.get(k) or {}).get(lg), str) and e[k][lg].strip() for lg in LANGS):
                bad.append(f"{i}: {k} needs vi, en and ja")
        seat = e.get("seat")
        if not (isinstance(seat, dict) and "row" in seat and isinstance(seat.get("col"), int)):
            bad.append(f"{i}: seat needs row and col")
        if e.get("kind") not in ("boss",):
            if e.get("gender") not in ("male", "female"):
                bad.append(f"{i}: gender must be male or female")
            v = e.get("voice")
            if not (isinstance(v, dict) and all(isinstance(v.get(k), str) and v[k] for k in ("vi", "ja_core", "ja_app"))
                    and isinstance(v.get("speed"), (int, float))):
                bad.append(f"{i}: voice needs vi, ja_core, ja_app and speed")
    for kind, n in (("boss", 1), ("lead", 1), ("dispatcher", 1), ("research", 1)):
        if sum(1 for e in entries if e.get("kind") == kind) != n:
            bad.append(f"the roster needs exactly one {kind}")
    seats = [(e["seat"]["row"], e["seat"]["col"]) for e in entries
             if e.get("kind") != "boss" and isinstance(e.get("seat"), dict) and "row" in e["seat"] and "col" in e["seat"]]
    if len(set(seats)) != len(seats):
        bad.append("two people share a seat")
    for lg in LANGS:       # each member needs a distinct first name per language (the chat @name relies on it)
        ns = [(e.get("names") or {}).get(lg) for e in entries]
        if len(set(ns)) != len(ns):
            bad.append(f"first names must be distinct in {lg}")
    members = [e["id"] for e in entries if e.get("kind") not in ("boss", "lead")]
    if len(members) > max_members:
        bad.append(f"team size limit is {max_members} members")
    if sorted(members) != sorted(agent_ids):
        bad.append(f"roster members {sorted(members)} differ from the manifest agents {sorted(agent_ids)}")
    return bad


def table_row(e: dict, lang: str) -> str:
    g = GENDER_WORD[lang].get(e.get("gender"), "")
    return "| " + " | ".join([e["id"], e["names"][lang], g, e["titles"][lang], str(e.get("age", "")),
                              (e.get("traits") or {}).get(lang, ""), (e.get("speech") or {}).get(lang, "")]) + " |"


def _rename_factory_names(text: str, r: dict, lang: str, factory: dict) -> str:
    """Names of the factory's cast written in the template's prose (examples, @mentions, quotes) become names of THIS team's cast:
    the person of the same id when there is one, else a member in turn. Table rows are left alone."""
    team = [e for e in r["cast"] if e.get("kind") not in ("boss", "lead")]
    mine = {e["names"][lang] for e in r["cast"] if e.get("kind") != "boss"}
    by_id = {e["id"]: e["names"][lang] for e in team}
    kinds = {e["kind"]: e["names"][lang] for e in team if e["kind"] in ("dispatcher", "research")}
    mapping, n = {}, 0
    for fe in factory.get("cast", []):
        old = (fe.get("names") or {}).get(lang)
        if fe.get("kind") in ("boss", "lead") or not old or old in mine:
            continue
        new = by_id.get(fe["id"]) or kinds.get(fe.get("kind")) or (team[n % len(team)]["names"][lang] if team else old)
        if fe.get("kind") == "member":
            n += 1
        mapping[old] = new
    if not mapping:
        return text
    pat = re.compile("|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True))) if lang == "ja" else \
        re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)) + r")(?!\w)")
    return "\n".join(ln if ln.startswith("|") else pat.sub(lambda m: mapping[m.group(0)], ln) for ln in text.split("\n"))


def render_language(template: str, r: dict, lang: str, factory: dict | None = None) -> str:
    """A language file (.claude/languages/<lang>.md) of this team: the template's text, with the cast table made from the roster and the
    ages in the Vietnamese form-of-address line replaced. The text stays in the format chat.roster() and the language switch parse."""
    lines = template.splitlines()
    out, i, done = [], 0, False
    rows = [table_row(e, lang) for e in r["cast"] if e.get("kind") != "boss"]
    while i < len(lines):
        ln = lines[i]
        out.append(ln)
        if not done and ln.startswith("| id |"):
            out.append(lines[i + 1])            # the |---| line
            i += 2
            out.extend(rows)
            while i < len(lines) and lines[i].startswith("|"):
                i += 1
            done = True
            continue
        i += 1
    text = "\n".join(out) + ("\n" if template.endswith("\n") else "")
    if factory:
        text = _rename_factory_names(text, r, lang, factory)
    ages = ", ".join(f"{e['names'][lang]} {e['age']}" for e in sorted(
        (e for e in r["cast"] if e.get("kind") != "boss"), key=lambda e: -int(e.get("age") or 0)))
    return re.sub(r"(?m)^(- Address by age[^\n]*?\()[^()\n]*\d[^()\n]*(\))", lambda m: m.group(1) + ages + m.group(2), text)


def main(argv=None) -> int:
    import sys
    r = load()
    print(json.dumps({"team_id": (r or {}).get("team_id"), "ids": [e["id"] for e in cast()]}, ensure_ascii=False))
    return 0 if r else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
