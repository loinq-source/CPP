#!/usr/bin/env python3
"""Merge tools/avatars/_build/*.json (written by build_avatars.py, one per gender) with the catalogue in wardrobe.py into web/static/models/wardrobe.json,
the file the page and the server read. Plain Python, no Blender needed."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wardrobe as W

OUT = os.environ.get("AVATAR_OUT") or os.path.normpath(os.path.join(HERE, "..", "..", "web", "static", "models"))
STATE = os.path.join(HERE, "_build")


def main():
    parts = {}
    for g in ("male", "female"):
        merged = {"files": {}, "hide": {}}
        for suffix in ("", "-base", "-pieces", "-shells"):
            f = os.path.join(STATE, f"{g}{suffix}.json")
            if os.path.isfile(f):
                d = json.load(open(f))
                for k in ("files", "hide"):
                    merged[k].update(d.get(k, {}))
                for k in ("skin_ref", "base", "height", "base_hide"):
                    if k in d and (k != "base_hide" or suffix == "-base"):      # only the full base build knows the whole bra
                        merged[k] = d[k]
        parts[g] = merged
    items = {}
    for it in W.ITEMS:
        files = {g: parts[g]["files"][it["id"]] for g in parts if it["id"] in parts[g]["files"]}
        if not files:
            continue
        e = {"slot": it["slot"], "names": it["names"], "files": files}
        if isinstance(it["src"], tuple):
            e["shell"] = 1
        if it.get("colours"):
            e["colours"] = it["colours"]
        hide = {g: parts[g]["hide"][it["id"]] for g in parts if it["id"] in parts[g]["hide"]}
        if hide:
            e["hide"] = hide
        items[it["id"]] = e
    m = {"version": 1, "base": {g: parts[g].get("base") for g in parts}, "skin_ref": {g: parts[g].get("skin_ref") for g in parts}, "height": {g: parts[g].get("height") for g in parts}, "base_hide": {g: parts[g].get("base_hide", []) for g in parts},
         "sliders": {k: list(v) for k, v in W.SLIDERS.items()}, "slots": W.SLOT_NAMES, "order": [it["id"] for it in W.ITEMS if it["id"] in items], "items": items, "legacy": W.LEGACY}
    json.dump(m, open(os.path.join(OUT, "wardrobe.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    print("wardrobe.json:", len(items), "pieces")


main()
