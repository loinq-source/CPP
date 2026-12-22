#!/usr/bin/env python3
"""Who speaks with which voice: a pure, deterministic function of the roster (config/roster.json).

assign_cast(roster) -> {"team_id", "vi": {id: preset}, "ja_core": {id: voice}, "ja_app": {id: character}, "speed": {id: float}, "credit": str}

- lead: male, voice 1 (VOICEVOX Core 男声1, app mode 青山龍星) at speed 1.25, in every team.
- dispatcher and research keep the built-in voices (by kind, whatever their ids are).
- every other member takes the next voice of its gender from the remaining pool (round robin; a member with no gender alternates
  female / male). With more members than voices the pool wraps, so two people may share a voice, never fail.
generate_team.py writes the result to voice/cast.json; voice_ja.py and voice_vi.py read it (no cast.json = the built-in tables).
"""
import re

LEAD = {"vi": "Phạm Tuyên", "ja_core": "男声1", "ja_app": "青山龍星", "speed": 1.25}
FIXED = {   # kind -> voice, the same in every team
    "lead": LEAD,
    "dispatcher": {"vi": "Quốc Tuấn", "ja_core": "剣崎雌雄", "ja_app": "剣崎雌雄", "speed": 1.0},
    "research": {"vi": "Trúc Ly", "ja_core": "女声2", "ja_app": "冥鳴ひまり", "speed": 1.0},
}
# the pool left for the other members: (vi preset, VOICEVOX Core voice, VOICEVOX app character)
POOL = {
    "female": [("Thùy Dung", "女声1", "春日部つむぎ"), ("Ngọc Huyền", "女声3", "波音リツ"), ("Đoan Trang", "女声5", "春日部つむぎ"),
               ("Trúc Ly", "女声4", "冥鳴ひまり")],
    "male": [("Minh Triết", "玄野武宏", "玄野武宏"), ("Adam", "男声2", "白上虎太郎"), ("Quốc Tuấn", "男声3", "青山龍星")],
}
# every voice of the pack / of the VOICEVOX app that a request may name (the engines' whitelist)
ALL_CORE = ("女声1", "女声2", "女声3", "女声4", "女声5", "女声6", "男声1", "男声2", "男声3", "玄野武宏", "剣崎雌雄")
ALL_APP = ("青山龍星", "冥鳴ひまり", "白上虎太郎", "玄野武宏", "春日部つむぎ", "波音リツ", "剣崎雌雄")
NEMO = ("女声", "男声")


def credit_for(names) -> str:
    named = sorted({n for n in names if not n.startswith(NEMO)})
    return ", ".join((["VOICEVOX Nemo"] if any(n.startswith(NEMO) for n in names) else []) + ["VOICEVOX:" + n for n in named])


def assign_cast(roster: dict) -> dict:
    out = {"team_id": roster.get("team_id", ""), "vi": {}, "ja_core": {}, "ja_app": {}, "speed": {}}
    used = {"female": 0, "male": 0}
    alt = 0
    for e in roster.get("cast", []):
        kind, rid = e.get("kind"), e.get("id")
        if kind == "boss" or not isinstance(rid, str):
            continue
        if kind in FIXED:
            v = FIXED[kind]
            vi, core, app, speed = v["vi"], v["ja_core"], v["ja_app"], v["speed"]
        else:
            g = e.get("gender")
            if g not in POOL:
                g = ("female", "male")[alt % 2]
                alt += 1
            vi, core, app = POOL[g][used[g] % len(POOL[g])]
            used[g] += 1
            speed = 1.0
        out["vi"][rid], out["ja_core"][rid], out["ja_app"][rid], out["speed"][rid] = vi, core, app, speed
    out["credit"] = credit_for(set(out["ja_core"].values()))
    return out


def render_readme(text: str, roster: dict, cast: dict) -> str:
    """The voice README with the cast lines of the template replaced by this team's cast (the voices actually used)."""
    names = {e["id"]: e["names"].get("en", e["id"]) for e in roster.get("cast", []) if isinstance(e.get("names"), dict)}
    vi = ", ".join(f"{r} {v}" for r, v in cast["vi"].items())
    ja = ", ".join(f"{r} {v}" for r, v in cast["ja_core"].items())
    ja_line = (f"**Cast** (this team, from `voice/cast.json`; a voice is shared when there are more people than voices): {ja}; "
               f"the lead speaks at 1.25x speed (natural conversational pace). Credit: {cast['credit']}.")
    text = re.sub(r"Cast: lead .*?release Quốc Tuấn\.", lambda m: "Cast (this team, voice/cast.json): " + vi + ".", text, flags=re.S)
    text = re.sub(r"^\*\*Cast\*\*.*$", lambda m: ja_line, text, flags=re.M)
    text = re.sub(r"\*\*Licence:\*\* voice use \*\*requires a credit\*\* \([^)]*\)",
                  lambda m: "**Licence:** voice use **requires a credit** (" + cast["credit"] + ")", text)
    text = re.sub(r"all (\d+|ten) preset voices", "all preset voices", text)
    return text
