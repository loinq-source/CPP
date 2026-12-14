#!/usr/bin/env python3
"""Edit and add Skills from the team page. Stdlib only.

What can change: only `.claude/skills/<name>/SKILL.md` (edit or create) and, when a Skill is added for a teammate, the `skills:` line of
`.claude/agents/<agent>.md`. Nothing else in `.claude/` (hooks, settings, CLAUDE.md, run-team) is reachable from here.
What a Skill file may contain (checked on the server, whatever the page sends):
  - frontmatter with exactly `name` (= the folder name) and `description` (40..500 chars, one line). Other fields are refused: fields such as
    allowed-tools or hooks could give a Skill more rights than the team settings allow;
  - the seven standard sections of the team's Skills (same list as scripts/validate_team.py);
  - no inline shell injection (the !`...` form runs a command when the Skill loads), no secret-looking text, no TODO/FIXME leftovers, <= 32 KB.
Safety net: before a file is overwritten its old content is copied to <chat dir>/skill-backups/ (never deleted); every file written here is
recorded with its hash in <chat dir>/user-edits.json, so the Manager keeps these files when it refreshes a project copy from the release.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from pathlib import Path

import config

SECTIONS = ["Khi dùng", "Khi không dùng", "Đầu vào bắt buộc", "Các bước", "Đầu ra", "Xử lý lỗi", "Hỏi / xin phép"]
NAME_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
MAX_BYTES = 32 * 1024
ALLOWED_FIELDS = {"name", "description"}
SECRET_RE = re.compile(r"(AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|\bsk-[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{30,}|xox[abprs]-[A-Za-z0-9-]{10,})")
PLACEHOLDER_RE = re.compile(r"(\bTODO\b|\bFIXME\b|EXAMPLE-ONLY|lorem ipsum)", re.IGNORECASE)
LOCKED = config.LOCKED_SKILLS
KEEP_BACKUPS = 20


class SkillError(ValueError):
    pass


def _skill_path(root: Path, name: str) -> Path:
    return root / ".claude" / "skills" / name / "SKILL.md"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _no_links(root: Path, p: Path) -> None:
    """Refuse a path that goes through a link, or that leaves .claude/ (the check is on the path as it is, before any write)."""
    base = root / ".claude"
    q = p
    while q != root and q != q.parent:
        if q.is_symlink():
            raise SkillError("a link in the path; refusing")
        q = q.parent
    if not str(p.resolve()).startswith(str((base).resolve()) + os.sep):
        raise SkillError("outside .claude/")


def parse(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
    if not m:
        raise SkillError("the file must start with a frontmatter block (--- ... ---)")
    fm: dict = {}
    for line in m.group(1).split("\n"):
        if not line.strip():
            continue
        k, sep, v = line.partition(":")
        if not sep or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", k.strip()):
            raise SkillError(f"frontmatter line not understood: {line[:60]!r}")
        fm[k.strip()] = v.strip()
    return fm, text[m.end():]


def validate(name: str, text: str) -> None:
    if not isinstance(text, str) or "\x00" in text:
        raise SkillError("the text is not valid")
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise SkillError(f"too long (max {MAX_BYTES // 1024} KB)")
    fm, body = parse(text.replace("\r\n", "\n"))
    extra = sorted(set(fm) - ALLOWED_FIELDS)
    if extra:
        raise SkillError(f"frontmatter field(s) not allowed: {', '.join(extra)} (only name and description; the others could widen permissions)")
    if fm.get("name") != name:
        raise SkillError(f"frontmatter name must be exactly '{name}' (the folder name)")
    d = fm.get("description", "")
    if not 40 <= len(d) <= 500:
        raise SkillError(f"description must be 40 to 500 characters (now {len(d)})")
    heads = {m.group(1).strip() for m in re.finditer(r"^## (.+?)\s*$", body, re.M)}
    missing = [s for s in SECTIONS if s not in heads]
    if missing:
        raise SkillError("missing section(s): " + ", ".join("## " + s for s in missing))
    if re.search(r"!`", text):
        raise SkillError("the !`command` form is not allowed (it would run a command when the Skill loads)")
    if SECRET_RE.search(text):
        raise SkillError("the text looks like it contains a secret (key or token); remove it")
    if PLACEHOLDER_RE.search(body):
        raise SkillError("remove TODO / FIXME / placeholder leftovers")


def _edits_file(chat_dir: Path) -> Path:
    return chat_dir / "user-edits.json"


def _record(chat_dir: Path, rel: str, data: bytes) -> None:
    f = _edits_file(chat_dir)
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        files = d.get("files") if isinstance(d, dict) and isinstance(d.get("files"), dict) else {}
    except (OSError, ValueError):
        files = {}
    files[rel] = _sha(data)
    _atomic(f, json.dumps({"files": files}, indent=2, ensure_ascii=False).encode("utf-8"))


def _atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".edit-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        if path.exists():
            try:
                os.chmod(tmp, path.stat().st_mode & 0o777)
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _backup(chat_dir: Path, root: Path, path: Path) -> None:
    if not path.is_file():
        return
    rel = path.relative_to(root).as_posix().replace("/", "__")
    d = chat_dir / "skill-backups" / rel
    d.mkdir(parents=True, exist_ok=True)
    (d / (time.strftime("%Y%m%dT%H%M%S", time.gmtime()) + f"-{int(time.time() * 1000) % 1000:03d}.md")).write_bytes(path.read_bytes())
    for old in sorted(d.iterdir())[:-KEEP_BACKUPS]:
        old.unlink()


def owners(root: Path, name: str) -> list[str]:
    return [a for a in config.teammates(root) if name in config.skills_of_agent(root, a)]


def read(root: Path, name: str) -> dict:
    if not isinstance(name, str) or name not in config.all_skills(root):
        raise SkillError("unknown skill")
    p = _skill_path(root, name)
    _no_links(root, p)
    return {"name": name, "text": p.read_text(encoding="utf-8"), "locked": name in LOCKED, "owners": owners(root, name)}


def save(root: Path, chat_dir: Path, name: str, text: str) -> dict:
    if not isinstance(name, str) or name not in config.all_skills(root):
        raise SkillError("unknown skill")
    if name in LOCKED:
        raise SkillError("this Skill is required by the team and cannot be edited")
    text = text.replace("\r\n", "\n")
    validate(name, text)
    p = _skill_path(root, name)
    _no_links(root, p)
    _backup(chat_dir, root, p)
    data = text.encode("utf-8")
    _atomic(p, data)
    _record(chat_dir, p.relative_to(root).as_posix(), data)
    return read(root, name)


def _add_to_agent(root: Path, chat_dir: Path, agent: str, name: str) -> None:
    f = root / ".claude" / "agents" / f"{agent}.md"
    _no_links(root, f)
    t = f.read_text(encoding="utf-8")
    m = re.match(r"^(---\n)(.*?)(\n---)", t, re.S)
    if not m:
        raise SkillError("the agent file has no frontmatter")
    lines = m.group(2).split("\n")
    for i, line in enumerate(lines):
        if line.partition(":")[0].strip() == "skills":
            cur = [s.strip() for s in line.partition(":")[2].split(",") if s.strip()]
            lines[i] = "skills: " + ", ".join(cur + [name])
            break
    else:
        at = next((i + 1 for i, l in enumerate(lines) if l.partition(":")[0].strip() == "tools"), len(lines))
        lines.insert(at, f"skills: {name}")
    new = m.group(1) + "\n".join(lines) + m.group(3) + t[m.end():]
    _backup(chat_dir, root, f)
    data = new.encode("utf-8")
    _atomic(f, data)
    _record(chat_dir, f.relative_to(root).as_posix(), data)


def create(root: Path, chat_dir: Path, agent: str, name: str, text: str) -> dict:
    if agent != config.LEAD and agent not in config.teammates(root):
        raise SkillError("unknown member")
    if not isinstance(name, str) or not NAME_RE.match(name) or not 3 <= len(name) <= 48:
        raise SkillError("the name must be lowercase letters, digits and single hyphens (3 to 48 characters), e.g. weekly-report")
    if name in config.all_skills(root) or (root / ".claude" / "skills" / name).exists():
        raise SkillError("a Skill with this name already exists")
    if len(config.all_skills(root)) >= 200:
        raise SkillError("too many Skills")
    text = text.replace("\r\n", "\n")
    validate(name, text)
    p = _skill_path(root, name)
    _no_links(root, p)
    data = text.encode("utf-8")
    _atomic(p, data)
    _record(chat_dir, p.relative_to(root).as_posix(), data)
    if agent != config.LEAD:
        _add_to_agent(root, chat_dir, agent, name)
    return read(root, name)
