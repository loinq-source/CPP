#!/usr/bin/env python3
"""The Agent dialog of the team page: change who a team member is and how they look. Stdlib only.

What can change: name and character (for one language at a time), age, gender, outfit colour, height and build, of the Boss, the Lead or any member
listed in config/roster.json. Everything is stored in <chat dir>/agents.json (workspace data); the team release and its roster.json are never touched.
Nothing here can reach skills, hooks, tools, permissions, MCP or the model: the fields are a fixed list and every value is checked on the server.
The page shows the merged cast; the chat takes the new names for @mentions; .chat/language.md gets a short "cast changes" section so the team
uses the new names and characters (see chat.write_language).
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path


LANGS = ("vi", "en", "ja")
GENDERS = ("male", "female")
TEXT_BAD = re.compile(r"[\x00-\x1f\x7f|`<>]")
COLOUR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
HEIGHT = (145, 200)      # cm
BUILD = (0.75, 1.4)      # 1.0 = average
AGE = (18, 70)
# The wardrobe is the catalogue of 3D pieces the page draws: static/models/wardrobe.json (built by tools/avatars; the page reads the same file). A saved Agent of the
# first studio (drawn figure) may still name an old piece: those names stay valid ("legacy") and the page shows the nearest 3D piece, so nothing saved is lost.
MANIFEST = Path(__file__).resolve().parent / "static" / "models" / "wardrobe.json"
_CACHE: dict = {"stamp": None, "choices": None}
SLOT_KEYS = {"top": "top", "outer": "outer", "dress": "dress", "bottom": "bottom", "socks": "socks", "shoe": "shoe", "acc": "acc", "hat": "hat", "hair": "hair_style", "beard": "beard", "glasses": "glasses"}
OPTIONAL = ("outer", "dress", "socks", "acc", "hat", "hair_style", "beard", "glasses")
ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,23}$")


def choices() -> dict:
    """look key -> the ids that may be saved (the catalogue's pieces, the old drawn-figure names, and "none" where nothing can be worn)."""
    try:
        stamp = MANIFEST.stat().st_mtime_ns
    except OSError:
        stamp = None
    if _CACHE["choices"] is not None and _CACHE["stamp"] == stamp:
        return _CACHE["choices"]
    out = {k: set() for k in SLOT_KEYS.values()}
    try:
        m = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for iid, it in m.get("items", {}).items():
            key = SLOT_KEYS.get(it.get("slot"))
            if key:
                out[key].add(iid)
        for key, mp in (m.get("legacy") or {}).items():
            if key in out:
                out[key].update(mp)
    except (OSError, ValueError, AttributeError):
        pass
    for k in OPTIONAL:
        out[k].add("none")
    _CACHE.update(stamp=stamp, choices=out)
    return out


LOOK_COLOURS = ("skin", "hair", "hat_colour", "pants", "shoes", "outer_colour", "dress_colour", "socks_colour", "acc_colour", "eye_colour", "lip_colour")
LOOK_RANGES = {"shoulders": (.85, 1.2), "legs": (.9, 1.1), "head": (.9, 1.12),      # body proportions around 1.0
               "bust": (.6, 1.5), "waist": (.8, 1.2), "hips": (.85, 1.25), "thighs": (.85, 1.3), "calves": (.85, 1.2), "arms": (.8, 1.3), "neck": (.85, 1.25), "feet": (.85, 1.2),
               "face": (.9, 1.12), "jaw": (.85, 1.2), "eyes": (.8, 1.3), "lips": (.7, 1.5), "nose": (.8, 1.3), "brows": (.7, 1.5)}


class AgentError(ValueError):
    pass


def file(chat_dir: Path) -> Path:
    return chat_dir / "agents.json"


def load(chat_dir: Path) -> dict:
    """id -> overrides. Anything unreadable or out of range is ignored, so a broken file never breaks the page."""
    try:
        d = json.loads(file(chat_dir).read_text(encoding="utf-8"))
        raw = d.get("agents") if isinstance(d, dict) else None
    except (OSError, ValueError):
        return {}
    out = {}
    for aid, ov in (raw.items() if isinstance(raw, dict) else []):
        if not isinstance(aid, str) or not isinstance(ov, dict):
            continue
        try:
            out[aid] = _clean(ov)
        except AgentError:
            continue
    return out


def _text(v, what: str, limit: int) -> str:
    if not isinstance(v, str):
        raise AgentError(f"{what} must be text")
    v = " ".join(v.split())
    if not 1 <= len(v) <= limit or TEXT_BAD.search(v) or (what == "name" and "@" in v):
        raise AgentError(f"{what}: 1 to {limit} characters, no @ | ` < > or control characters" if what == "name" else f"{what}: 1 to {limit} characters, no | ` < > or control characters")
    return v


def _clean(ov: dict) -> dict:
    out: dict = {}
    for key, limit in (("names", 24), ("traits", 160)):
        v = ov.get(key)
        if isinstance(v, dict):
            d = {l: _text(v[l], "name" if key == "names" else "character", limit) for l in LANGS if l in v}
            if d:
                out[key] = d
    if "age" in ov:
        if isinstance(ov["age"], bool) or not isinstance(ov["age"], int) or not AGE[0] <= ov["age"] <= AGE[1]:
            raise AgentError(f"age: a whole number from {AGE[0]} to {AGE[1]}")
        out["age"] = ov["age"]
    if "gender" in ov:
        if ov["gender"] not in GENDERS:
            raise AgentError("gender: male or female")
        out["gender"] = ov["gender"]
    if "outfit" in ov:
        if not isinstance(ov["outfit"], str) or not COLOUR_RE.match(ov["outfit"]):
            raise AgentError("outfit: a colour like #3b82f6")
        out["outfit"] = ov["outfit"].lower()
    if "height" in ov:
        if isinstance(ov["height"], bool) or not isinstance(ov["height"], (int, float)) or not HEIGHT[0] <= ov["height"] <= HEIGHT[1]:
            raise AgentError(f"height: {HEIGHT[0]} to {HEIGHT[1]} cm")
        out["height"] = round(float(ov["height"]), 1)
    if "build" in ov:
        if isinstance(ov["build"], bool) or not isinstance(ov["build"], (int, float)) or not BUILD[0] <= ov["build"] <= BUILD[1]:
            raise AgentError(f"build: {BUILD[0]} to {BUILD[1]}")
        out["build"] = round(float(ov["build"]), 2)
    if "look" in ov:
        out["look"] = _look(ov["look"])
    return out


def _look(v) -> dict:
    """The character-creator part: looks only (hair, skin, clothes, body proportions). Every key is optional and checked."""
    if not isinstance(v, dict):
        raise AgentError("look: an object")
    out: dict = {}
    for k, val in v.items():
        ch = choices()
        if k in ch:
            if not isinstance(val, str) or not ID_RE.match(val) or (ch[k] and val not in ch[k]):
                raise AgentError(f"{k}: not a piece of the wardrobe")
            out[k] = val
        elif k in LOOK_COLOURS:
            if not isinstance(val, str) or not COLOUR_RE.match(val):
                raise AgentError(f"{k}: a colour like #3b82f6")
            out[k] = val.lower()
        elif k in LOOK_RANGES:
            lo, hi = LOOK_RANGES[k]
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not lo <= val <= hi:
                raise AgentError(f"{k}: {lo} to {hi}")
            out[k] = round(float(val), 2)
        else:
            raise AgentError(f"unknown look field: {k}")
    return out


def save(root: Path, chat_dir: Path, req: dict) -> dict:
    """req: {"id", "lang", "reset": true} or {"id", "lang", "name"?, "trait"?, "age"?, "gender"?, "outfit"?, "height"?, "build"?, "look"?: {hair_style, hair, skin, beard, glasses, hat, hat_colour, top, outer, dress, bottom, socks, shoe, acc, their colours, eye/lip colour, body and face proportions}}. Returns every override."""
    import roster as _roster
    aid, lang = req.get("id"), req.get("lang")
    if aid == "user":                       # the page calls the Boss "user"; the roster calls the Boss "boss"
        aid = req["id"] = "boss"
    if not isinstance(aid, str) or aid not in {e["id"] for e in _roster.cast(root)}:
        raise AgentError("unknown member")
    if lang not in LANGS:
        raise AgentError("unknown language")
    allv = load(chat_dir)
    if req.get("reset") is True:
        allv.pop(aid, None)
    else:
        ov = dict(allv.get(aid, {}))
        for key, sub in (("name", "names"), ("trait", "traits")):
            if key in req:
                ov[sub] = {**ov.get(sub, {}), lang: _text(req[key], "name" if key == "name" else "character", 24 if key == "name" else 160)}
        for key in ("age", "gender", "outfit", "height", "build"):
            if key in req:
                ov[key] = req[key]
        if "look" in req:
            ov["look"] = {**ov.get("look", {}), **_look(req["look"])}
        allv[aid] = _clean(ov)
        if not allv[aid]:
            allv.pop(aid)
    data = json.dumps({"agents": allv}, ensure_ascii=False, indent=1).encode("utf-8")
    chat_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=chat_dir, prefix=".agents-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, file(chat_dir))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return allv


def merge(entry: dict, ov: dict | None) -> dict:
    """A roster entry with the Boss's changes applied (a copy)."""
    e = dict(entry)
    ov = ov or {}
    for key in ("names", "traits"):
        if ov.get(key):
            e[key] = {**(e.get(key) or {}), **ov[key]}
    for key in ("age", "gender", "outfit", "height", "build"):
        if key in ov:
            e[key] = ov[key]
    if ov.get("look"):
        e["look"] = {**(e.get("look") or {}), **ov["look"]}
    return e
