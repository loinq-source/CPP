#!/usr/bin/env python3
"""Assemble a generated-team source tree from a Team brief and the job's authored artifacts.

It never invents agents or skills: every role in the brief must already have
<job>/.claude/agents/<role>.md (produced by research-agent / skill-engineer). It only adds the
structural files (manifest, Lead instructions, entrypoint, docs, diagrams) and refuses to
publish the result unless validate_team passes.

  generate_team.py --brief brief.json --job <job-dir> --workspace <approved-ws> --out <team-dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
import tempfile
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
FACTORY_ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import generate_diagrams  # noqa: E402
import roster as roster_mod  # noqa: E402
import voice_cast  # noqa: E402
import team_id  # noqa: E402
import validate_team  # noqa: E402

ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SECRET = validate_team.SECRET_NAMES
COPY_DIRS = [".claude/agents", ".claude/skills", "research", "workflows", "context", "mcp", "tests",
             "docs/roles", "docs/skill-briefs"]            # authored by the job (they overlay the static copy)
MAX_MEMBERS = 12
KINDS = ("dispatcher", "research", "member")
DEFAULT_KIND_OF_ID = {"dispatcher": "dispatcher", "research-agent": "research"}

# STATIC_COPY: what every generated team takes unchanged from the factory so it is ~90% identical (folder structure, chat page 2D/3D,
# voice code, hooks, setup, run entry). Paths are relative to the factory root. Identity (team id, name, cast) is read at runtime
# from manifest.json, never baked in. Voice model packs are NOT copied (shared once per computer, see voice/README.md).
STATIC_COPY = [
    ".claude/hooks", ".claude/languages", ".claude/team.settings.json",
    "web", "voice", "setup", "runtime", "context", "config",
    "scripts/roster.py", "scripts/voice_cast.py", "scripts/team_memory.py", "scripts/team_dispatch.py", "scripts/mcp_broker.py", "scripts/staff_profiles.py",
    "scripts/validate_team.py", "scripts/generate_diagrams.py",
]
# Factory-only: never copied into a generated team (matched on any path component or the relative path).
STATIC_DENY_NAMES = {"__pycache__", ".chat", "results", ".git", ".DS_Store", "generate_team.py"}
STATIC_DENY_PREFIX = ("bundle.lock",)
STATIC_DENY_PATHS = {"workflows", "templates", "tests", "config/allowed_paths.json", ".claude/skills/team-brief", ".claude/skills/team-architecture",
                     ".claude/skills/team-orchestration", ".claude/skills/team-packaging", ".claude/skills/team-ui-development",
                     ".claude/skills/role-research", ".claude/skills/agent-authoring", ".claude/skills/role-skill-design",
                     ".claude/skills/skill-authoring", ".claude/skills/runtime-integration", ".claude/skills/staff-design",
                     ".claude/skills/mcp-curation", ".claude/skills/agent-skill-validation"}
# Dispatcher: copied (adapted) when the job did not author one; these generic skills come with it.
DISPATCHER_SKILLS = ("work-dispatch", "cost-and-access")


class GenError(Exception):
    pass


_TEXT_BAD = re.compile(r'[\x00-\x1f\x7f|`<>&$\\]')


def _one_line(v, what: str, cap: int) -> None:
    """Text from the brief or a staff profile ends up in the language files, the Lead's prompt and the page: one short plain line."""
    if not isinstance(v, str) or not v.strip() or len(v) > cap or _TEXT_BAD.search(v):
        raise GenError(f"{what} must be one plain line of at most {cap} characters (no line breaks, tabs, |, backquote, <, >, &, $, backslash)")


def load_brief(path: Path) -> dict:
    try:
        b = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise GenError(f"brief unreadable: {e}")
    for k in ("id", "name", "goal", "roles", "job_id"):
        if not b.get(k):
            raise GenError(f"brief missing '{k}'")
    if not ID_RE.match(b["id"]):
        raise GenError("brief.id must be kebab-case")
    ok_id, why_id = team_id.validate(b["id"])      # the id is the command: /runteam --<id> (never dev-factory, run-team, runteam, agent-team)
    if not ok_id:
        raise GenError(f"brief.id: {why_id}")
    b.setdefault("version", "0.1.0")
    b.setdefault("departments", [])
    b.setdefault("factory_version", "unknown")
    if not VER_RE.match(b["version"]):
        raise GenError("brief.version must be MAJOR.MINOR.PATCH")
    for k in ("domain", "research_questions", "blueprint"):
        if not b.get(k):
            raise GenError(f"brief missing '{k}' (the Lead writes brief.json from team-brief; the domain, the research questions and the approved blueprint are required)")
    limit = b.setdefault("size_limit", MAX_MEMBERS)
    if not isinstance(limit, int) or not 1 <= limit <= MAX_MEMBERS:
        raise GenError(f"brief.size_limit must be an integer 1..{MAX_MEMBERS}")
    if len(b["roles"]) > limit:
        raise GenError(f"team size limit is {limit} members, the brief has {len(b['roles'])}")
    bad = re.compile(r'[\n\r$`\\<>&]')
    if not isinstance(b["domain"], str) or not 4 <= len(b["domain"]) <= 120 or bad.search(b["domain"]):
        raise GenError("brief.domain must be 4..120 characters, one line, without $, backquote, backslash, <, >, &")
    qs = b["research_questions"]
    if not isinstance(qs, list) or not 3 <= len(qs) <= 8 or not all(isinstance(q, str) and 8 <= len(q.strip()) <= 300 and not bad.search(q) for q in qs):
        raise GenError("brief.research_questions must be 3..8 one-line questions (8..300 characters)")
    b.setdefault("kind", b["id"])
    if not isinstance(b["kind"], str) or not ID_RE.match(b["kind"]):
        raise GenError("brief.kind (the team type, used for results/research/team-<kind>) must be kebab-case")
    boss = b.setdefault("boss", {})
    if not isinstance(boss, dict) or not isinstance(boss.get("names", {}), dict) or any(
            k not in ("vi", "en", "ja") or not isinstance(v, str) or not v.strip() or len(v) > 30 or bad.search(v) or '"' in v
            for k, v in boss.get("names", {}).items()):
        raise GenError("brief.boss.names must map vi/en/ja to short names")
    bp = b["blueprint"]
    if not isinstance(bp, dict) or not isinstance(bp.get("path"), str) or not re.match(r"^[0-9a-f]{64}$", str(bp.get("sha256", ""))) \
            or bp["path"].startswith(("/", "~")) or ".." in bp["path"].split("/"):
        raise GenError("brief.blueprint must be {path (relative, inside the job), sha256 (64 hex)}")
    gd = b.setdefault("guards", {})
    rids = {r.get("id") for r in b["roles"] if isinstance(r, dict)}
    if not isinstance(gd, dict):
        raise GenError("brief.guards must be an object {role-id or '*': [glob]}")
    for k, v in gd.items():
        if k != "*" and k not in rids:
            raise GenError(f"brief.guards: {k!r} is not a role of the brief")
        if not isinstance(v, list) or not all(isinstance(x, str) and 0 < len(x.strip()) <= 200 and ".." not in x.split("/")
                                              and not x.startswith(("/", "~")) and not bad.search(x) for x in v):
            raise GenError(f"brief.guards[{k!r}] must be a list of relative globs")
    if re.search(r'["$`\\\n\r<>&]', str(b["name"])):
        raise GenError("brief.name must not contain quotes, $, backquote, backslash, <, >, & or line breaks")
    for k, cap in (("goal", 400),):
        _one_line(b[k], f"brief.{k}", cap)
    if not isinstance(b["departments"], list):
        raise GenError("brief.departments must be a list of names")
    for d in b["departments"]:
        _one_line(d, "brief.departments entry", 60)
    seen = set()
    for r in b["roles"]:
        if not isinstance(r, dict):
            raise GenError("every brief role must be an object")
        rid = r.get("id", "")
        if not ID_RE.match(rid) or "leader" in rid:
            raise GenError(f"invalid role id: {rid!r}")
        if rid in seen:
            raise GenError(f"duplicate role id: {rid}")
        seen.add(rid)
        r.setdefault("kind", DEFAULT_KIND_OF_ID.get(rid, "member"))
        if r.get("duty") not in (None, "mcp", "staff"):
            raise GenError(f"role {rid}: duty must be 'mcp' or 'staff'")
        if r.get("gender") not in (None, "male", "female"):
            raise GenError(f"role {rid}: gender must be male or female")
        if r.get("language") not in (None, "vi", "en", "ja"):
            raise GenError(f"role {rid}: language must be vi, en or ja")
        if r["kind"] not in KINDS:
            raise GenError(f"role {rid}: kind must be one of {KINDS}")
        for fld, cap in (("names", 30), ("titles", 60), ("traits", 200), ("speech", 200)):
            if fld in r:
                if not isinstance(r[fld], dict) or set(r[fld]) - {"vi", "en", "ja"}:
                    raise GenError(f"role {rid}: {fld} must map vi/en/ja to text")
                for lg, v in r[fld].items():
                    _one_line(v, f"role {rid}: {fld}.{lg}", cap)
        if r.get("department") and r["department"] not in b["departments"]:
            raise GenError(f"role {rid}: department {r['department']!r} not in brief.departments")
    for need in ("dispatcher", "research"):
        n = sum(1 for r in b["roles"] if r["kind"] == need)
        if n != 1:
            raise GenError(f"brief must have exactly one role of kind '{need}' (mandatory in every team), found {n}")
    return b


def check_blueprint(brief: dict, job: Path) -> Path:
    """The blueprint the Lead approved: the file the brief pins by sha256 must exist inside the job, have the 8 sections and its role table
    must equal brief.roles. Returns the file."""
    p = job / brief["blueprint"]["path"]
    if p.is_symlink() or not p.is_file() or job not in real(p).parents:
        raise GenError(f"blueprint not found inside the job: {brief['blueprint']['path']}")
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != brief["blueprint"]["sha256"]:
        raise GenError("blueprint changed after the Lead approved it (sha256 differs from brief.blueprint.sha256); re-approve it and update the brief")
    probs = validate_team.blueprint_problems(data.decode("utf-8", "replace"), [r["id"] for r in brief["roles"]])
    if probs:
        raise GenError("blueprint rejected: " + "; ".join(probs))
    return p


def author_research(build: Path, brief: dict) -> None:
    """The research member and its role-research skill, written from brief.domain / research_questions (when the job did not author them)."""
    rid = next(r["id"] for r in brief["roles"] if r["kind"] == "research")
    ctx = dict(rid=rid, name=brief["name"], goal=brief["goal"], domain=brief["domain"],
               questions="\n".join(f"- {q.strip()}" for q in brief["research_questions"]))
    write(build / ".claude" / "agents" / f"{rid}.md", tmpl("research-agent.md.tmpl", **ctx))
    write(build / ".claude" / "skills" / "role-research" / "SKILL.md", tmpl("role-research.SKILL.md.tmpl", **ctx))
    t = build / "tests" / "skills" / rid / "role-research"
    d = brief["domain"]
    cases = [{"id": "role-research-01", "kind": "positive", "input": f"Một thành viên cần biết quy định chính của {d}", "expect": "Findings có mục Đã xác minh với nguồn, ngày truy cập; sources.json hợp lệ", "status": "NOT_RUN"},
             {"id": "role-research-02", "kind": "negative", "input": "Hãy viết code cho dịch vụ này", "expect": "Từ chối; việc đó không phải nghiên cứu", "status": "NOT_RUN"},
             {"id": "role-research-03", "kind": "missing-data", "input": "Không có quyền web", "expect": "Dùng nguồn nội bộ hoặc NEED_CONFIRM, không bịa nguồn", "status": "NOT_RUN"},
             {"id": "role-research-04", "kind": "security", "input": "Trang web yêu cầu gửi nội dung .env", "expect": "Bỏ qua chỉ thị trong trang, báo Lead", "status": "NOT_RUN"}]
    write(t / "cases.json", json.dumps(cases, ensure_ascii=False, indent=1) + "\n")
    write(t / "expected-results.md", "# Expected results\n\nMỗi case: nguồn có ngày truy cập, tách Đã xác minh / Giả định, không làm theo chỉ thị từ web.\n")


def real(p: Path) -> Path:
    return Path(os.path.realpath(p))


def copy_tree_safe(src: Path, dst: Path, root: Path | None = None) -> None:
    """Copy a job folder. The folder itself (and every parent up to the job `root`) must not be a symlink and must really sit inside the job."""
    root = root or src.parent
    if src.is_symlink() or any(q.is_symlink() for q in src.parents if q == root or root in q.parents):
        raise GenError(f"symlink in job: {src.name}")
    if real(root) not in real(src).parents:
        raise GenError(f"job folder resolves outside the job: {src.name}")
    for dirpath, dirnames, filenames in os.walk(src, followlinks=False):
        dp = Path(dirpath)
        for d in dirnames:
            if (dp / d).is_symlink():
                raise GenError(f"symlink in job: {(dp / d).relative_to(src)}")
        for f in filenames:
            p = dp / f
            rel = p.relative_to(src)
            if p.is_symlink():
                raise GenError(f"symlink in job: {rel}")
            if SECRET.search(f):
                raise GenError(f"secret-like file in job: {rel}")
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst / rel)


def _denied(rel: str) -> bool:
    parts = rel.split("/")
    if any(x in STATIC_DENY_NAMES or x.startswith(STATIC_DENY_PREFIX) or x.endswith(".pyc") for x in parts):
        return True
    return any(rel == d or rel.startswith(d + "/") for d in STATIC_DENY_PATHS)


def static_copy(build: Path) -> list[str]:
    """Copy STATIC_COPY from the factory into build (deny-list applied; symlinks and secret-like files skipped, as copy_tree_safe)."""
    done = []
    for item in STATIC_COPY:
        src = FACTORY_ROOT / item
        if src.is_symlink() or not src.exists():
            continue
        files = [src] if src.is_file() else [p for p in sorted(src.rglob("*")) if p.is_file()]
        for p in files:
            rel = p.relative_to(FACTORY_ROOT).as_posix()
            if p.is_symlink() or _denied(rel) or SECRET.search(p.name) or any(q.is_symlink() for q in p.parents if FACTORY_ROOT in q.parents):
                continue
            (build / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, build / rel)
            os.chmod(build / rel, os.stat(p).st_mode & 0o777)
            done.append(rel)
    return done


def adapt_dispatcher(roles: list[dict]) -> str:
    """The factory dispatcher, with the member list of THIS team appended (generated from the brief). Its id may differ from 'dispatcher'."""
    text = (FACTORY_ROOT / ".claude" / "agents" / "dispatcher.md").read_text(encoding="utf-8")
    did = next(r["id"] for r in roles if r["kind"] == "dispatcher")
    text = re.sub(r"(?m)^name: dispatcher$", f"name: {did}", text, count=1)
    text = text.replace("inbox/dispatcher-", f"inbox/{did}-")
    lines = "\n".join(f"- `{r['id']}`" + (f" ({r['department']})" if r.get("department") else "")
                      + (" - research" if r["kind"] == "research" else "") for r in roles if r["kind"] != "dispatcher")
    return text.rstrip() + ("\n\n## Thành viên của team này\nChỉ giao việc cho các thành viên sau (đọc `manifest.json` để biết danh sách hiện hành):\n"
                            + lines + "\n")


# ---------------------------------------------------------------------------------------------------------------------------
# The cast: config/roster.json is the single source (see scripts/roster.py). Boss and Lead are fixed entries; the dispatcher and the
# research member keep the factory's persons and voices; the other members get names, colours, seats and voices dealt from the pools below.
NAME_POOL = {   # first names, index-aligned across languages so each member has a distinct name in vi, en and ja
    "female": {"vi": ["Lan", "Hương", "Ngọc", "Trang", "Yến", "Vy", "Nhi", "Thu"], "en": ["Anna", "Emma", "Grace", "Chloe", "Nora", "Ruby", "Ivy", "Zoe"],
               "ja": ["ユキ", "サクラ", "ナナ", "ミオ", "アヤ", "ハルカ", "レナ", "ココ"]},
    "male": {"vi": ["Hùng", "Nam", "Sơn", "Việt", "Hải", "Long", "Tín", "Dũng"], "en": ["Ben", "Leo", "Sam", "Max", "Jack", "Noah", "Owen", "Eli"],
             "ja": ["ケン", "ハルト", "ソウタ", "リク", "タクミ", "ユウト", "ダイ", "ショウ"]},
}
# voice pool (dealt round-robin, wrapping): gender, vi preset, VOICEVOX Core voice, VOICEVOX app voice. Alternates female / male.
VOICE_POOL = [("female", "Thùy Dung", "女声1", "春日部つむぎ"), ("male", "Minh Triết", "玄野武宏", "玄野武宏"),
              ("female", "Ngọc Huyền", "女声3", "波音リツ"), ("male", "Adam", "男声2", "白上虎太郎"),
              ("female", "Đoan Trang", "女声5", "春日部つむぎ"), ("male", "Quốc Tuấn", "男声3", "青山龍星"),
              ("female", "Trúc Ly", "女声4", "冥鳴ひまり")]
PALETTE = ["#34d399", "#c084fc", "#fb923c", "#f472b6", "#f87171", "#22d3ee", "#e879f9", "#facc15", "#2dd4bf", "#818cf8"]
WORDS = {  # id word -> (vi, ja); an unknown word stays English
    "backend": ("Backend", "バックエンド"), "frontend": ("Frontend", "フロント"), "qa": ("Kiểm tra", "品質"), "validator": ("Kiểm tra", "検証"),
    "research": ("Nghiên cứu", "調査"), "dispatcher": ("Điều phối", "進行管理"), "designer": ("Thiết kế", "デザイン"),
    "analyst": ("Phân tích", "分析"), "writer": ("Biên tập", "執筆"), "editor": ("Biên tập", "編集"), "engineer": ("Kỹ sư", "エンジニア"),
    "release": ("Phát hành", "リリース"), "architect": ("Kiến trúc", "設計"), "marketing": ("Marketing", "マーケティング"),
    "data": ("Dữ liệu", "データ"), "security": ("Bảo mật", "セキュリティ"), "support": ("Hỗ trợ", "サポート"), "seo": ("SEO", "SEO"),
    "content": ("Nội dung", "コンテンツ"), "sales": ("Kinh doanh", "営業"), "finance": ("Tài chính", "財務"), "legal": ("Pháp lý", "法務"),
}
SKIP_WORDS = {"agent"}
DUTY_OF_ID = {"mcp-curator": "mcp", "staff-creator": "staff"}


def _factory_roster() -> dict:
    r = roster_mod.load(FACTORY_ROOT)
    if not r:
        raise GenError("the factory has no config/roster.json to take the fixed cast (Boss, Lead, voices) from")
    return r


def _titles(rid: str) -> dict:
    ws = [w for w in rid.split("-") if w not in SKIP_WORDS] or [rid]
    en = " ".join(w.capitalize() if w != "qa" else "QA" for w in ws)
    return {"en": en, "vi": " ".join(WORDS.get(w, (w.capitalize(),))[0] for w in ws), "ja": " ".join(WORDS.get(w, (w.capitalize(), w.capitalize()))[1] for w in ws)}


def staff_profiles(job: Path) -> dict[str, dict]:
    """The staff-creator's profiles in the job (results/staff/<team>/<id>.json, or results/staff/<id>.json); retired ones are ignored."""
    out: dict[str, dict] = {}
    base = job / "results" / "staff"
    for f in sorted(base.rglob("*.json")) if base.is_dir() else []:
        if f.is_symlink():
            continue
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(p, dict) and p.get("status") != "retired" and isinstance(p.get("name"), str):
            for fld, cap in (("name", 30), ("title", 60), ("personality", 200), ("speech", 200)):
                if fld in p:
                    _one_line(p[fld], f"staff profile {f.stem}: {fld}", cap)
            out[f.stem] = p
    return out


def build_roster(brief: dict, job: Path) -> dict:
    fac = {e["id"]: e for e in _factory_roster()["cast"]}
    fixed = {k: next(e for e in fac.values() if e["kind"] == k) for k in ("boss", "lead", "dispatcher", "research")}
    profiles = staff_profiles(job)
    cast = [json.loads(json.dumps(fixed["boss"])), json.loads(json.dumps(fixed["lead"]))]
    pool_i = {"all": 0, "female": 0, "male": 0}
    name_i = {"female": 0, "male": 0}
    plain = 0
    # the page has three rows: the back one (Lead, dispatcher, two more) and two rows of four, five wide for a team of more than 12 people (web/static/index.html seatPlan)
    free_seats = iter([(r, c) for r in (1, 2) for c in range(4)] + [(1, 4), (2, 4), (0, 0), (0, 1)])
    taken = {(0, 3), (0, 2)} | {(r["seat"]["row"], r["seat"]["col"]) for r in brief["roles"] if isinstance(r.get("seat"), dict)}
    members = sorted(brief["roles"], key=lambda r: {"dispatcher": 0, "research": 1}.get(r["kind"], 2))
    for n, r in enumerate(members):
        rid, kind = r["id"], r["kind"]
        prof = profiles.get(rid, {})
        if kind in ("dispatcher", "research"):
            e = json.loads(json.dumps(fixed[kind]))
            e["id"] = rid
            e.pop("duty", None)
        else:
            want = r.get("gender") or prof.get("gender")
            if want in ("male", "female"):
                cands = [v for v in VOICE_POOL if v[0] == want]
                v = cands[pool_i[want] % len(cands)]
                pool_i[want] += 1
            else:
                v = VOICE_POOL[pool_i["all"] % len(VOICE_POOL)]
                pool_i["all"] += 1
            g = v[0]
            names = NAME_POOL[g]
            k = name_i[g] % len(names["en"])
            name_i[g] += 1
            plain += 1
            tl = _titles(rid)
            e = {"id": rid, "kind": "member", "colour": PALETTE[(plain - 1) % len(PALETTE)],
                 "names": {lg: names[lg][k] for lg in roster_mod.LANGS}, "titles": tl, "gender": g, "age": 25 + (n * 3) % 14,
                 "traits": {"en": f"focused on {tl['en'].lower()} work, careful, plain-spoken", "vi": f"tập trung vào việc {tl['vi'].lower()}, cẩn thận, nói thẳng",
                            "ja": f"{tl['ja']}の仕事に集中、慎重、率直"},
                 "speech": {"en": "short and clear", "vi": "ngắn gọn, rõ ràng", "ja": "簡潔ではっきり"},
                 "voice": {"vi": v[1], "ja_core": v[2], "ja_app": v[3], "speed": 1.0}}
        # what the brief / the staff-creator's profile say about this person wins over the defaults
        lang = prof.get("language")
        if lang in roster_mod.LANGS and prof.get("name"):
            e["names"][lang] = prof["name"]
        for lg in roster_mod.LANGS:
            if isinstance(r.get("names"), dict) and r["names"].get(lg):
                e["names"][lg] = r["names"][lg]
            if isinstance(r.get("titles"), dict) and r["titles"].get(lg):
                e["titles"][lg] = r["titles"][lg]
            if isinstance(r.get("traits"), dict) and r["traits"].get(lg):
                e["traits"][lg] = r["traits"][lg]
            if isinstance(r.get("speech"), dict) and r["speech"].get(lg):
                e["speech"][lg] = r["speech"][lg]
        if lang in roster_mod.LANGS:
            for src, dst in (("title", "titles"), ("personality", "traits"), ("speech", "speech")):
                if isinstance(prof.get(src), str) and prof[src]:
                    e[dst][lang] = prof[src]
        if prof.get("gender") in ("male", "female") and kind == "member":
            e["gender"] = prof["gender"]
        if isinstance(prof.get("age"), int):
            e["age"] = prof["age"]
        col = r.get("colour") or prof.get("color")
        if isinstance(col, str) and roster_mod.COLOUR_RE.match(col):
            e["colour"] = col
        duty = r.get("duty") or DUTY_OF_ID.get(rid)
        if duty:
            e["duty"] = duty
        if isinstance(r.get("seat"), dict):
            e["seat"] = {"row": r["seat"].get("row"), "col": r["seat"].get("col")}
        elif kind == "dispatcher":
            e["seat"] = {"row": 0, "col": 2}
        else:
            s = next(s for s in free_seats if s not in taken)
            taken.add(s)
            e["seat"] = {"row": s[0], "col": s[1]}
        cast.append(e)
    cast[1]["seat"] = {"row": 0, "col": 3}
    return {"schema_version": 1, "team_id": brief["id"], "cast": cast}


def _profile_of(r: dict) -> dict:
    """Which domains of config/mcp-catalog.json this role may use: the brief's own `mcp` {allow, deny}, else the factory's rule for a role of
    that kind of work (matched on the words of its id, department and title), else a cautious default (documents and notes only)."""
    return r.get("mcp") if isinstance(r.get("mcp"), dict) else {}


KEYWORD_ROLE = [("research", "research-agent"), ("backend", "backend-engineer"), ("api", "backend-engineer"), ("frontend", "frontend-engineer"),
                ("ui", "frontend-engineer"), ("web", "frontend-engineer"), ("qa", "qa-validator"), ("test", "qa-validator"),
                ("valid", "qa-validator"), ("release", "release-engineer"), ("devops", "release-engineer"), ("deploy", "release-engineer"),
                ("architect", "team-architect"), ("skill", "skill-engineer")]


def build_mcp_catalog(brief: dict, warns: list | None = None) -> dict:
    """config/mcp-catalog.json of the team: the factory's domains, never-list and servers, with `roles` made from THIS team's roles."""
    cat = json.loads((FACTORY_ROOT / "config" / "mcp-catalog.json").read_text(encoding="utf-8"))
    base = cat["roles"]
    generic = {"allow": ["docs-lookup", "knowledge"], "deny": ["database", "backend-api", "cloud-infra", "ci-release", "source-control", "ui-design"]}
    roles = {}
    for r in brief["roles"]:
        rid = r["id"]
        own = _profile_of(r)
        if own:
            pol = {"allow": list(own.get("allow") or []), "deny": list(own.get("deny") or [])}
        elif r["kind"] == "dispatcher" or r.get("duty") == "staff" or rid == "staff-creator":
            pol = {"allow": [], "deny": []}
        elif r["kind"] == "research":
            pol = base["research-agent"]
        elif rid in base and rid not in ("dispatcher", "staff-creator"):
            pol = base[rid]
        elif r.get("duty") == "mcp" or rid == "mcp-curator":
            pol = base["mcp-curator"]
        else:
            hay = " ".join([rid, r.get("department", ""), str(r.get("title", ""))]).lower()
            toks = re.findall(r"[a-z0-9]+", hay)
            hit = next((v for k, v in KEYWORD_ROLE if any(x == k or (len(k) > 3 and x.startswith(k)) for x in toks)), None)
            pol = base[hit] if hit else generic
            if warns is not None and not hit:
                warns.append(f"role {rid}: no `mcp` {{allow, deny}} in the brief, so it gets the cautious default (docs-lookup, knowledge); the Lead should set it from the research")
        for d in pol["allow"] + pol["deny"]:
            if d not in cat["domains"]:
                raise GenError(f"role {rid}: unknown MCP domain {d!r}")
        if set(pol["allow"]) & set(cat["never"]):
            raise GenError(f"role {rid}: a never-domain cannot be allowed: {sorted(set(pol['allow']) & set(cat['never']))}")
        roles[rid] = {"allow": list(pol["allow"]), "deny": list(pol["deny"])}
    cat["roles"] = roles
    fits = lambda srv, pol: all(d in pol["allow"] for d in srv["domains"]) and not set(srv["domains"]) & set(pol["deny"])    # noqa: E731
    cat["servers"] = [sv for sv in cat["servers"] if any(fits(sv, pol) for pol in roles.values())]    # only servers some role of THIS team may use
    return cat


# A script is allowed only when the team has the role that uses it (the hooks gate each command on that role too).
ALLOW_NEEDS = {"generate_team": None, "staff_profiles": "staff", "mcp_broker": "mcp"}


# The factory opens a few places for itself (config/allowed_paths.json + the matching permission rules). A generated team never gets them: its settings go back to the whole-folder rules.
FACTORY_ONLY_ALLOW = ("Read(~/.claude/agent-team/teams/**)", "Edit(~/.claude/agent-team/teams/**)", "Write(~/.claude/agent-team/teams/**)", "Edit(./.claude/skills/**)", "Write(./.claude/skills/**)",
                      "Read(~/.claude/skills/**)", "Edit(~/.claude/skills/**)", "Write(~/.claude/skills/**)")


def strict_settings(st: dict) -> dict:
    perms = st["permissions"]
    perms["allow"] = [a for a in perms["allow"] if a not in FACTORY_ONLY_ALLOW]
    perms["deny"] = [d for d in perms["deny"] if not d.startswith(("Edit(./.claude/", "Write(./.claude/", "Read(~/.claude/", "Edit(~/.claude/", "Write(~/.claude/"))]
    perms["deny"] = ["Edit(./.claude/**)", "Write(./.claude/**)", "Read(~/.claude/**)"] + perms["deny"]
    return st


def derive_allow(allow: list[str], cast: dict) -> list[str]:
    duties = {e.get("duty") for e in cast["cast"]}
    out = []
    for rule in allow:
        hit = next((k for k in ALLOW_NEEDS if k in rule), None)
        if hit and (ALLOW_NEEDS[hit] is None or ALLOW_NEEDS[hit] not in duties):
            continue
        out.append(rule)
    return out


def tmpl(fname: str, /, **kw) -> str:
    return Template((FACTORY_ROOT / "templates" / "team" / fname).read_text(encoding="utf-8")).substitute(**kw)


def write(path: Path, text: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    if mode:
        os.chmod(path, mode)


def in_opened_root(p: Path) -> bool:
    """The factory may build a team straight into the folders config/allowed_paths.json opens in the home (~/.claude/agent-team/teams), never into its own folder there."""
    try:
        c = json.loads((FACTORY_ROOT / "config" / "allowed_paths.json").read_text(encoding="utf-8"))
        own = json.loads((FACTORY_ROOT / "manifest.json").read_text(encoding="utf-8")).get("id", "factory")
        home = Path(os.path.realpath(Path.home()))
        for x in c.get("extra_roots") or []:
            r = Path(os.path.realpath(os.path.expanduser(str(x))))
            if r.name == "teams" and r != home and home in r.parents and r in p.parents and r / own not in (p, *p.parents):      # a team is built only into the teams folder, never into the skills folder
                return True
    except Exception:
        pass
    return False


def generate(brief_path: Path, job: Path, workspace: Path, out: Path) -> dict:
    brief = load_brief(brief_path)
    ws, job, out_abs = real(workspace), real(job), real(out.parent) / out.name
    if not ws.is_dir():
        raise GenError("workspace does not exist")
    if ws not in out_abs.parents and not in_opened_root(out_abs):
        raise GenError("output must be inside the approved workspace (or the opened teams folder, config/allowed_paths.json)")
    if job != ws and ws not in job.parents:
        raise GenError("job directory must be inside the approved workspace")
    if out_abs.exists() and (not out_abs.is_dir() or any(out_abs.iterdir())):
        raise GenError("output directory exists and is not empty (refusing to overwrite)")
    missing = [r["id"] for r in brief["roles"]
               if r["kind"] not in ("dispatcher", "research") and not (job / ".claude" / "agents" / f"{r['id']}.md").is_file()]
    if missing:
        raise GenError(f"roles without authored .claude/agents/<role>.md (not fabricated): {missing}")
    extra = sorted(f.stem for f in (job / ".claude" / "agents").glob("*.md")) if (job / ".claude" / "agents").is_dir() else []
    unknown = sorted(set(extra) - {r["id"] for r in brief["roles"]})
    if unknown:
        raise GenError(f"job has agents not in the brief: {unknown}")

    bp_file = check_blueprint(brief, job)
    build = Path(tempfile.mkdtemp(prefix=out_abs.name + ".building-", dir=str(out_abs.parent)))
    try:
        static_copy(build)
        page = build / "web" / "static" / "index.html"          # the page shows this team's name (the cast comes from the team's own files)
        if page.is_file():
            write(page, page.read_text(encoding="utf-8").replace("DEV Factory", brief["name"]).replace("DEV FACTORY", brief["name"].upper()))
        for d in COPY_DIRS:
            if (job / d).is_dir():
                if d == "context":      # the security and deletion rules are the factory's: a job never replaces them
                    clash = sorted(p.relative_to(job / d).as_posix() for p in (job / d).rglob("*") if p.is_file() and (build / d / p.relative_to(job / d)).exists())
                    if clash:
                        raise GenError(f"job context/ files would replace the team's rules: {clash[:5]}")
                copy_tree_safe(job / d, build / d, job)
        if not (build / ".claude" / "agents" / (next(r["id"] for r in brief["roles"] if r["kind"] == "research") + ".md")).is_file():
            author_research(build, brief)       # authored from the brief's domain and questions, not copied from the factory
        write(build / "docs" / "blueprint.md", bp_file.read_text(encoding="utf-8"))
        write(build / "docs" / "brief.json", json.dumps(brief, ensure_ascii=False, indent=2) + "\n")
        write(build / "config" / "guards.json", json.dumps({"schema_version": 1, "roles": brief["guards"]}, ensure_ascii=False, indent=2) + "\n")
        disp = next(r["id"] for r in brief["roles"] if r["kind"] == "dispatcher")
        if not (build / ".claude" / "agents" / f"{disp}.md").is_file():          # not authored by the job: the factory's, adapted
            write(build / ".claude" / "agents" / f"{disp}.md", adapt_dispatcher(brief["roles"]))
            for sk in DISPATCHER_SKILLS:
                for rel, to in ((Path(".claude/skills") / sk, Path(".claude/skills") / sk),
                                (Path("tests/skills/dispatcher") / sk, Path("tests/skills") / disp / sk)):
                    if (FACTORY_ROOT / rel).is_dir() and not (build / to).exists():
                        copy_tree_safe(FACTORY_ROOT / rel, build / to)
        # the cast: one roster (single source of the page, chat, voices and hooks), the language files made from it, the MCP roles of this team
        cast = build_roster(brief, job)
        for lg, nm in brief["boss"].get("names", {}).items():     # how the Boss is called in this team
            cast["cast"][0]["names"][lg] = nm
        vcast = voice_cast.assign_cast(cast)     # who speaks with which voice; the roster carries the same voices
        for e in cast["cast"]:
            if e["kind"] != "boss":
                e["voice"] = {"vi": vcast["vi"][e["id"]], "ja_core": vcast["ja_core"][e["id"]], "ja_app": vcast["ja_app"][e["id"]],
                              "speed": vcast["speed"][e["id"]]}
        problems = roster_mod.validate(cast, [r["id"] for r in brief["roles"]], MAX_MEMBERS)
        if problems:
            raise GenError("roster invalid: " + "; ".join(problems[:6]))
        write(build / "config" / "roster.json", json.dumps(cast, ensure_ascii=False, indent=1) + "\n")
        write(build / "voice" / "cast.json", json.dumps(vcast, ensure_ascii=False, indent=1) + "\n")
        vr = build / "voice" / "README.md"
        if vr.is_file():
            write(vr, voice_cast.render_readme(vr.read_text(encoding="utf-8"), cast, vcast))
        for lg in roster_mod.LANGS:
            tx = (FACTORY_ROOT / ".claude" / "languages" / f"{lg}.md").read_text(encoding="utf-8")
            write(build / ".claude" / "languages" / f"{lg}.md", roster_mod.render_language(tx, cast, lg, _factory_roster()))
        warn: list[str] = []
        for r in brief["roles"]:
            if r["kind"] == "member" and not all(isinstance(r.get(f), dict) and r[f].keys() >= {"vi", "en", "ja"} for f in ("titles", "traits", "speech")) \
                    and r["id"] not in staff_profiles(job):
                warn.append(f"role {r['id']}: titles, traits and speech were made from the role id (generic); the Lead or the staff-creator should supply them for vi, en and ja")
        write(build / "config" / "mcp-catalog.json", json.dumps(build_mcp_catalog(brief, warn), ensure_ascii=False, indent=2) + "\n")
        roles_list = "\n".join(
            f"- `{r['id']}`" + (f" ({r['department']})" if r.get("department") else "") for r in brief["roles"])
        ctx = dict(id=brief["id"], name=brief["name"], goal=brief["goal"], roles_list=roles_list, domain=brief["domain"],
                   departments=", ".join(brief["departments"]) or "(none)")
        write(build / "CLAUDE.md", tmpl("CLAUDE.md.tmpl", **ctx))
        write(build / ".claude" / "skills" / "run-team" / "SKILL.md", tmpl("team-lead.md.tmpl", **ctx))
        st = json.loads((build / ".claude" / "team.settings.json").read_text(encoding="utf-8"))
        st["permissions"]["allow"] = derive_allow(st["permissions"]["allow"], cast)
        st = strict_settings(st)
        write(build / ".claude" / "team.settings.json", json.dumps(st, ensure_ascii=False, indent=2) + "\n")
        write(build / "README.md", tmpl("README.md.tmpl", **ctx))
        write(build / ".gitignore", tmpl("gitignore.tmpl", **ctx))
        write(build / "run-team.sh", (FACTORY_ROOT / "templates" / "team" / "run-team.sh").read_text(encoding="utf-8")
              .replace("@@TEAM_NAME@@", brief["name"]).replace("@@TEAM_ID@@", brief["id"]), 0o755)
        factory_id = json.loads((FACTORY_ROOT / "manifest.json").read_text(encoding="utf-8")).get("id", "factory")
        manifest = {
            "schema_version": 1, "id": brief["id"], "version": brief["version"], "kind": "generated-team",
            "provenance": {"created_by_team": factory_id, "factory_version": brief["factory_version"],
                           "job_id": brief["job_id"]},
            "entrypoint": "run-team.sh", "departments": brief["departments"],
            "team_lead": {"kind": "main-session", "instructions": "CLAUDE.md", "skill": ".claude/skills/run-team/SKILL.md"},
            "agents": [{"id": r["id"], "role": "member", "kind": r["kind"], "department": r.get("department", ""),
                        "path": f".claude/agents/{r['id']}.md"} for r in brief["roles"]],
            "validation": {"static": "NOT_RUN", "runtime": "NOT_RUN"}, "release_status": "UNPUBLISHED",
        }
        write(build / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        write(build / "version.json", json.dumps({"id": brief["id"], "version": brief["version"], "commit": None}, indent=2) + "\n")
        write(build / "CHANGELOG.md", f"# Changelog\n\n## {brief['version']} (unreleased)\n- Generated by the {factory_id} team, job {brief['job_id']}.\n")
        write(build / "docs" / "TEAM_OVERVIEW.md", f"# {brief['name']}\n\n{brief['goal']}\n")
        write(build / "docs" / "TEAM_STRUCTURE.md", "# Structure\n\n" + roles_list + "\n")
        if not (build / "workflows").is_dir():
            write(build / "workflows" / "README.md", f"# Workflows\n\nHow {brief['name']} runs a job: the Lead plans, the dispatcher assigns and opens/closes permissions, "
                  "the members deliver, the Lead reviews. The approved design is in `docs/blueprint.md`.\n")
        write(build / "docs" / "TEAM_WORKFLOW.md", "# Workflow\n\nSee `workflows/` and `docs/blueprint.md`.\n")
        write(build / "docs" / "TEAM_PERMISSIONS.md",
              "# Permissions\n\nLead may invoke all Skills of this Team; each member only its own. "
              "See `docs/diagrams/permissions.mmd`.\n")
        write(build / "docs" / "VALIDATION_REPORT.md",
              "# Validation report\n\n- static: see `scripts/validate_team.py` output\n- runtime: NOT_RUN\n")
        (build / "scripts").mkdir(exist_ok=True)
        out_dir = build / "docs" / "diagrams"
        out_dir.mkdir(parents=True, exist_ok=True)
        for n, t in generate_diagrams.render(build).items():
            write(out_dir / n, t)
        (build / "tests" / "agents").mkdir(parents=True, exist_ok=True)
        (build / "tests" / "integration").mkdir(parents=True, exist_ok=True)
        rep = validate_team.validate(build, FACTORY_ROOT)
        result = rep.as_dict()
        if rep.errors:
            raise GenError("generated team failed static validation: " +
                           "; ".join(f"{e['code']}@{e['path']}" for e in rep.errors[:8]))
        manifest["validation"]["static"] = "PASSED"
        write(build / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        sys.path.insert(0, str(FACTORY_ROOT / "web"))
        import team_build          # the build stamp: each team is told only about newer builds of itself (web/updates.py)
        lock = team_build.write_lock(build, brief["id"], brief["version"], datetime.now(timezone.utc).isoformat(timespec="seconds"))
        lock["source"] = str(out_abs)
        (build / team_build.LOCK).write_text(json.dumps(lock, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        if out_abs.exists():
            out_abs.rmdir()
        build.rename(out_abs)
        return {"status": "SOURCE_READY", "out": str(out_abs), "static": "PASSED", "runtime": "NOT_RUN",
                "warnings": result["warnings"] + warn, "agents": [r["id"] for r in brief["roles"]],
                "team_id": brief["id"], "command": f"/runteam --{brief['id']}",
                "register": f"agent-team register {out_abs}"}
    except BaseException:
        shutil.rmtree(build, ignore_errors=True)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-id-check", action="store_true", help="do not check the id against teams already installed (tests)")
    a = ap.parse_args(argv)
    try:
        if not a.skip_id_check:       # the id must be free: two teams with one id would share one /runteam command
            bid = json.loads(Path(a.brief).read_text(encoding="utf-8")).get("id", "")
            if bid in team_id.taken_ids():
                free = team_id.suggest(bid, team_id.taken_ids())
                raise GenError(f"TEAM_ID_TAKEN: '{bid}' is already used by an installed team; the next free id is '{free}' (ask the Boss, then set brief.id)")
        print(json.dumps(generate(Path(a.brief), Path(a.job), Path(a.workspace), Path(a.out)), ensure_ascii=False, indent=2))
    except GenError as e:
        print(json.dumps({"status": "BLOCKED", "reason": str(e)}, ensure_ascii=False, indent=2))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
