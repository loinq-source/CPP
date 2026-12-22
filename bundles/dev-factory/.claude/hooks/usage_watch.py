#!/usr/bin/env python3
"""Status line command: watches the plan usage limits (5-hour and 7-day) that Claude Code passes on stdin and tells the user in the
team chat, as the Lead, when usage gets high or runs out, with the time it comes back. Claude Code does not give hooks this data and
the Lead cannot see it while the limit is hit, so this is the one place that can.
Writes only inside $AGENT_TEAM_CHAT_DIR (usage.json = what the page shows, usage-state.json = what was already announced).
Reads only the numbers rate_limits.<window>.used_percentage / resets_at, and the model's short name (model.display_name / model.id, text of
at most 40 safe characters, saved as model.json so the page can show which model the Lead runs on); nothing else from stdin is stored.
Prints one short status line. Never fails (a status line must not break the session)."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "web"))

WINDOWS = {"five_hour": {"vi": "5 giờ", "en": "5-hour", "ja": "5時間"}, "seven_day": {"vi": "7 ngày", "en": "7-day", "ja": "7日間"}}
LEVELS = (80, 95, 100)

MSG = {
    "vi": {
        80: "Sếp tổng ơi, hạn mức dùng Claude (%s) đã dùng %d%%. Sắp hết rồi ạ. Hạn mức hồi lúc %s (%s nữa).",
        95: "Sếp tổng ơi, hạn mức dùng Claude (%s) đã dùng %d%%, gần hết hẳn rồi. Team có thể dừng bất cứ lúc nào. Hạn mức hồi lúc %s (%s nữa).",
        100: "Sếp tổng ơi, hạn mức dùng Claude (%s) đã HẾT. Team tạm dừng cho tới khi hạn mức hồi lúc %s (%s nữa).",
        "back": "Hạn mức dùng Claude (%s) đã hồi. Team làm việc tiếp được rồi ạ.",
    },
    "en": {
        80: "Boss, your Claude usage limit (%s) is at %d%%. It is running low. It resets at %s (in %s).",
        95: "Boss, your Claude usage limit (%s) is at %d%%, almost gone. The team may stop at any moment. It resets at %s (in %s).",
        100: "Boss, your Claude usage limit (%s) is USED UP. The team is paused until it resets at %s (in %s).",
        "back": "Your Claude usage limit (%s) is back. The team can work again.",
    },
    "ja": {
        80: "社長、Claude の利用上限（%s）を %d%% 使いました。残りわずかです。%s に回復します（あと%s）。",
        95: "社長、Claude の利用上限（%s）を %d%% 使い、ほぼ上限です。チームはいつ止まってもおかしくありません。%s に回復します（あと%s）。",
        100: "社長、Claude の利用上限（%s）を使い切りました。%s に回復するまでチームは一時停止します（あと%s）。",
        "back": "Claude の利用上限（%s）が回復しました。チームは作業を再開できます。",
    },
}


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def span(secs: int, lang: str) -> str:
    secs = max(int(secs), 0)
    d, h, m = secs // 86400, secs % 86400 // 3600, secs % 3600 // 60
    if lang == "vi":
        return " ".join(x for x in (f"{d} ngày" if d else "", f"{h} giờ" if h else "", f"{m} phút" if (m or not (d or h)) else "") if x)
    if lang == "ja":
        return "".join(x for x in (f"{d}日" if d else "", f"{h}時間" if h else "", f"{m}分" if (m or not (d or h)) else "") if x)
    return " ".join(x for x in (f"{d}d" if d else "", f"{h}h" if h else "", f"{m}m" if (m or not (d or h)) else "") if x)


def clock(ts: int, now: int) -> str:
    t = time.localtime(ts)
    return time.strftime("%H:%M", t) if ts - now < 86400 else time.strftime("%d/%m %H:%M", t)


def level_of(p: float) -> int:
    return max([lv for lv in LEVELS if p >= lv] or [0])


def run(ev: dict, chat_dir: Path, now: int | None = None) -> str:
    import chat
    now = int(now if now is not None else time.time())
    lang = chat.get_lang(chat_dir)
    rl = ev.get("rate_limits") if isinstance(ev, dict) else None
    seen: dict = {}
    for w in WINDOWS:
        d = (rl or {}).get(w) if isinstance(rl, dict) else None
        p = _num((d or {}).get("used_percentage")) if isinstance(d, dict) else None
        r = _num((d or {}).get("resets_at")) if isinstance(d, dict) else None
        if p is not None and r is not None:
            seen[w] = {"pct": round(min(max(p, 0.0), 100.0), 1), "resets_at": int(r)}
    chat_dir.mkdir(parents=True, exist_ok=True)
    sf = chat_dir / "usage-state.json"
    try:
        state = json.loads(sf.read_text(encoding="utf-8"))
        state = state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        state = {}
    for w, v in seen.items():
        lv = level_of(v["pct"])
        key = f"{w}:{v['resets_at']}"                      # a new window (new reset time) starts the announcements again
        done = state.get(key, 0)
        if lv > done:
            text = MSG[lang][lv]
            name = WINDOWS[w][lang]
            if lv == 100:
                text = text % (name, clock(v["resets_at"], now), span(v["resets_at"] - now, lang))
            else:
                text = text % (name, int(v["pct"]), clock(v["resets_at"], now), span(v["resets_at"] - now, lang))
            chat.post(text, "lead", chat_dir)
            state[key] = lv
    for key, lv in list(state.items()):                    # a window that ended after it was used up: say it is back
        w, _, r = key.partition(":")
        if w in WINDOWS and r.isdigit() and int(r) <= now:
            if lv == 100:
                chat.post(MSG[lang]["back"] % WINDOWS[w][lang], "lead", chat_dir)
            del state[key]
    sf.write_text(json.dumps(state), encoding="utf-8")
    (chat_dir / "usage.json").write_text(json.dumps({"t": now, "windows": seen}), encoding="utf-8")
    m = ev.get("model") if isinstance(ev, dict) else None
    if isinstance(m, dict):
        name = next((str(m[k]).strip() for k in ("display_name", "id") if isinstance(m.get(k), str) and m[k].strip()), "")
        if name and re.fullmatch(r"[A-Za-z0-9 ._:/()\[\]-]{1,40}", name):
            (chat_dir / "model.json").write_text(json.dumps({"t": now, "name": name}), encoding="utf-8")
    if not seen:
        return ""
    worst = max(seen.items(), key=lambda kv: kv[1]["pct"])
    w, v = worst
    return f"{WINDOWS[w][lang]} {int(v['pct'])}% · {clock(v['resets_at'], now)}"


def main() -> None:
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        d = os.environ.get("AGENT_TEAM_CHAT_DIR")
        line = run(ev, Path(d) if d else ROOT / ".chat")
    except Exception:
        line = ""
    sys.stdout.write(line + "\n")


if __name__ == "__main__":
    main()
