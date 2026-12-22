#!/usr/bin/env python3
"""Build and validate the Meta-Team `--agents` JSON from agents/*.md (stdlib only).

Usage:
  build_agents_json.py [--root DIR] [--out FILE] [--check]
  build_agents_json.py [--root DIR] --run AGENT --prompt-file F --out FILE
        [--add-dir D ...] [--timeout SEC] [--max-turns N] [--split-reports EVALUATION_ID] [--split-drafts]
  build_agents_json.py [--root DIR] --gate EVALUATION_ID

Prints a JSON object {name: {description, prompt, tools, model}} to stdout (or --out,
written atomically). With --check it only validates and prints OK. Exit 0 = valid,
1 = validation failed (errors on stderr), 2 = usage/IO error. Never writes into the
evaluated object; only reads the team folder.

--run: runs ONE agent headless (`claude -p --output-format json`), reads the prompt from
a file (sent via stdin), and REFUSES to save an empty or failed answer: it checks the exit
code, stderr, the JSON `is_error`/`subtype` (e.g. error_max_turns can return an empty
result) and that the text is not empty. On success the text is written atomically to --out
and `RUN_OK agent=.. bytes=..` is printed; otherwise `RUN_FAILED agent=.. reason=..`, exit 3,
--out is left untouched and the diagnosis goes to <out dir>/err-<agent>.txt.
--split-reports ID (REQUIRED for report-writer, refused for any other agent): report-writer
has no write permission and returns three texts, each between delimiter lines:
`<<<FILE evaluation_results>>>`, `<<<FILE improvement_analysis>>>` and `<<<FILE summary.md>>>`,
each closed by `<<<END FILE>>>`. The runner validates that all three blocks exist and are
non-empty, refuses if workspace/reports/<ID>/ already holds any file (never overwrites), builds
report.json itself (evaluation_id, target, both parts in full as markdown plus split by "## "
heading; the agent never writes JSON), stages report.json and summary.md and moves the folder in
place in one step, re-reads them, and only then prints RUN_OK.
No usable three-block output: RUN_FAILED, exit 3, nothing written. (Reason: acceptEdits does not
cover sensitive paths inside the dot-claude folder, so a headless agent cannot write the
reports where the team is installed.) Confirm with --gate afterwards. --out keeps the raw
reply for audit.
--split-drafts (REQUIRED for specialist-builder, refused for any other agent): same reason, the
agent returns its drafts as text and Write is disallowed for the run. Each file is one block
`<<<FILE <name>/AGENT.md>>>` ... `<<<END FILE>>>` (also scoring-criteria.md, references.md), for
one or several specialists; a lone `<<<NO DRAFTS>>>` line means nothing is missing. Everything is
validated before anything is written: name a-z 0-9 -, only those three names, all three present and
non-empty, AGENT.md frontmatter name equal to <name>, no existing specialists/proposed/<name> or
approved/<name>, no symlinked proposed/. Any problem: RUN_FAILED, exit 3, no draft written. Each
specialist folder is written whole (staged, then renamed). Nothing is registered or approved:
the Leader runs specialist_ctl.py register and approve. --out keeps the raw reply.
--gate: step 9 completion gate. Exit 0 only if workspace/reports/<id>/ holds exactly
report.json and summary.md, non-empty, all required headings (inside the JSON content too),
no leftover template placeholder, the id stated, and the total score in summary.md equal to the
one in the evaluation results; otherwise lists exactly what is missing and exits 4.
Step 8 is enforced by --gate and by --split-reports: workspace/working/04-review.md names the id
in its first heading and has a table with a mark column (Mức/Mark); every row not SUPPORTED is
closed in 04-review-r1.md or -r2.md (same heading rule, columns row id, mark, open / closed,
reason). A row still open after two rounds is allowed only with its reason there and a line
'OPEN #<row>: <reason>' in both report parts.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

EXPECTED = [
    "data-analyst", "specialist-builder", "agent-evaluator", "team-evaluator",
    "configuration-evaluator", "optimization-planner", "evidence-reviewer", "report-writer",
]
# SPEC 13 / TEAM.md: only these agents may hold Write, and only inside these folders.
WRITE_SCOPE = {
    "specialist-builder": ["specialists/proposed/"],
    "report-writer": ["workspace/reports/", "workspace/working/"],
}
ALLOWED_TOOLS = {"Read", "Grep", "Glob", "Write", "WebSearch", "WebFetch"}
ALLOWED_MODELS = {"haiku", "sonnet"}  # TEAM.md: no opus
REQUIRED = ["name", "description", "tools", "model"]


def parse_agent(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)\Z", text, re.S)
    if not m:
        raise ValueError("no frontmatter")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "#")):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2).strip()


def skills_in(body):
    """Skill names from the 'Use the skill(s) ...' sentence (backticked, no dot = not a file)."""
    names = []
    for line in body.splitlines():
        if re.search(r"\bUse the skills?\b", line):
            for n in re.findall(r"`([a-z0-9-]+)`", line):
                if n not in names:
                    names.append(n)
    return names


def build(root):
    errors, agents = [], {}
    adir = os.path.join(root, "agents")
    sdir = os.path.join(root, "skills")
    if not os.path.isdir(adir):
        return None, ["missing folder: %s" % adir]
    files = sorted(f for f in os.listdir(adir) if f.endswith(".md"))
    found = [f[:-3] for f in files]
    for n in EXPECTED:
        if n not in found:
            errors.append("missing agent file: agents/%s.md" % n)
    for n in found:
        if n not in EXPECTED:
            errors.append("unexpected agent file: agents/%s.md (exactly 8 agents)" % n)
    for f in files:
        name = f[:-3]
        if name not in EXPECTED:
            continue
        try:
            meta, body = parse_agent(os.path.join(adir, f))
        except (OSError, ValueError) as e:
            errors.append("%s: %s" % (f, e))
            continue
        bad = False
        for k in REQUIRED:
            if not meta.get(k):
                errors.append("%s: missing frontmatter field '%s'" % (f, k)); bad = True
        if not body:
            errors.append("%s: empty prompt body" % f); bad = True
        if bad:
            continue
        if meta["name"] != name:
            errors.append("%s: frontmatter name '%s' != file name" % (f, meta["name"]))
        if meta["model"] not in ALLOWED_MODELS:
            errors.append("%s: model '%s' not in %s" % (f, meta["model"], sorted(ALLOWED_MODELS)))
        tools = [t.strip() for t in meta["tools"].split(",") if t.strip()]
        for t in tools:
            if t not in ALLOWED_TOOLS:
                errors.append("%s: tool '%s' not allowed (least privilege)" % (f, t))
        if "Write" in tools:
            scope = WRITE_SCOPE.get(name)
            if scope is None:
                errors.append("%s: Write is not allowed for this agent (SPEC 13, read-only)" % f)
            else:
                for s in scope:
                    if s not in body:
                        errors.append("%s: has Write but body does not declare scope '%s'" % (f, s))
                # a widened scope: Write ONLY sentence must not name any folder outside scope
                m = re.search(r"Write ONLY under (.*?)(?:\.(?:\s|$)|\n)", body)
                if not m:
                    errors.append("%s: has Write but no 'Write ONLY under ...' rule" % f)
                else:
                    named = re.findall(r"[\w./<>-]+/", m.group(1))
                    for p in named:
                        if p not in scope:
                            errors.append("%s: write scope widened with '%s' (allowed %s)" % (f, p, scope))
        elif name in WRITE_SCOPE:
            errors.append("%s: expected Write tool for this role" % f)
        refs = []
        for sk in skills_in(body):
            p = os.path.join(sdir, sk, "SKILL.md")
            if not os.path.isfile(p):
                errors.append("%s: referenced skill '%s' not found (%s)" % (f, sk, p))
            else:
                refs.append(p)
        prompt = "Team root (resolve relative paths against it): %s\n\n%s" % (root, body)
        rules = os.path.join(sdir, "meta-team-rules", "SKILL.md")
        if os.path.isfile(rules) and rules not in refs:
            refs.insert(0, rules)
        if refs:
            prompt += "\n\n## Skill files (read them first with Read)\n" + "\n".join("- " + p for p in refs)
        agents[name] = {"description": meta["description"], "prompt": prompt,
                        "tools": tools, "model": meta["model"]}
    return agents, errors


REPORT_FILES = ["report.json", "summary.md"]  # what an evaluation leaves on disk
# blocks the report-writer returns; the first two go into report.json under the same key
REPORT_BLOCKS = ["evaluation_results", "improvement_analysis", "summary.md"]
REPORT_HEADINGS = {  # line prefixes required in each part (from templates/*.md)
    "evaluation_results": ["## 0.", "## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.",
                           "## 7.", "## 8.", "## 9.", "## 10.", "## 11."],
    "improvement_analysis": ["## A.", "## B.", "## C.", "## D.", "## E.", "## F.", "## G.", "## H."],
    "summary.md": ["## Đối tượng đã đánh giá", "## Tổng điểm", "## Cần cải thiện"],
}
MIN_REPORT_BYTES = 800  # each part inside report.json
MIN_SUMMARY_BYTES = 200
NO_SCORE = "chưa đánh giá được"
PROVISIONAL = "tạm tính"


def _atomic_write(path, data):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".part")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    os.replace(tmp, path)


def split_reports(text):
    """Split report-writer text into {block: content}. Returns (parts, problem or None)."""
    parts, spans = {}, []
    for name in REPORT_BLOCKS:
        found = list(re.finditer(r"^<<<FILE %s>>>[ \t]*\r?\n(.*?)\r?\n<<<END FILE>>>[ \t]*$" % re.escape(name),
                                 text, re.S | re.M))
        if not found:
            return None, "missing or unclosed block for %s" % name
        if len(found) > 1:
            return None, "duplicate block for %s" % name
        spans.append(found[0].span())
        body = found[0].group(1).strip()
        if re.search(r"^<<<(FILE|END FILE)", body, re.M):
            return None, "block for %s contains a stray delimiter (unclosed or nested block)" % name
        if len(body) < 200:
            return None, "block for %s is empty or too short (%d chars)" % (name, len(body))
        parts[name] = body
    # anything between or after the blocks would be dropped silently (e.g. a quoted END line cuts a block short)
    spans.sort()
    for (_, end), start in zip(spans, [s for s, _ in spans[1:]] + [len(text)]):
        if text[end:start].strip():
            return None, "text outside the blocks would be lost (after a block, or a quoted delimiter line)"
    return parts, None


def split_sections(markdown):
    """[{heading, content}] split on '## ' lines outside code fences; heading '' is the preamble."""
    sections, heading, body, fence = [], "", [], False
    for line in markdown.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith("## "):
            sections.append((heading, body))
            heading, body = line[3:].strip(), []
        else:
            body.append(line)
    sections.append((heading, body))
    out = [{"heading": h, "content": "\n".join(b).strip()} for h, b in sections]
    return [s for s in out if s["heading"] or s["content"]]


def report_target(evaluation):
    """The evaluated object, from the '- Đối tượng:' line of section 0 ('' if absent)."""
    m = re.search(r"^- Đối tượng:[ \t]*(.+)$", evaluation, re.M)
    return m.group(1).strip().strip("`").strip() if m else ""


def build_report_json(eval_id, parts):
    data = {"evaluation_id": eval_id, "target": report_target(parts["evaluation_results"])}
    for key in REPORT_BLOCKS[:2]:
        data[key] = {"markdown": parts[key], "sections": split_sections(parts[key])}
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def write_reports(rdir, eval_id, parts):
    """Stage both files beside rdir, then rename the folder into place. Returns problem or None."""
    base = os.path.dirname(rdir)
    tmp = None
    try:
        if os.path.islink(rdir):
            return "symlinked report folder, refusing to write: %s" % rdir
        os.makedirs(base, exist_ok=True)
        tmp = tempfile.mkdtemp(dir=base, prefix=".tmp-")
        content = {"report.json": build_report_json(eval_id, parts), "summary.md": parts["summary.md"] + "\n"}
        for name in REPORT_FILES:
            p = os.path.join(tmp, name)
            _atomic_write(p, content[name])
            os.chmod(p, 0o644)  # mkstemp makes 0600; reports are meant to be readable
        os.chmod(tmp, 0o755)
        os.rename(tmp, rdir)  # fails if rdir holds anything: never overwrites
    except (OSError, UnicodeError) as e:
        return "%s: %s" % (rdir, e)
    finally:
        if tmp and os.path.isdir(tmp):  # only this run's own unrenamed staging folder
            shutil.rmtree(tmp, ignore_errors=True)
    return None


DRAFT_FILES = ("AGENT.md", "scoring-criteria.md", "references.md")  # = specialist_ctl.FILES
DRAFT_NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")  # = specialist_ctl.NAME_RE
NO_DRAFTS = "<<<NO DRAFTS>>>"


def split_drafts(text):
    """Parse specialist-builder text into {name: {file: content}}. Returns (drafts, problem or None).

    Strict: every line starting with '<<<' must be a well-formed delimiter in the right place."""
    drafts, key, body, none_marker = {}, None, [], False
    for line in text.split("\n"):
        line = line.rstrip("\r")
        mark = line.rstrip()
        if not mark.startswith("<<<"):
            if key:
                body.append(line)
            continue
        if key:
            if mark != "<<<END FILE>>>":
                return None, "unclosed or nested block for %s/%s" % key
            content = "\n".join(body).strip()
            if not content:
                return None, "empty block for %s/%s" % key
            drafts[key[0]][key[1]] = content + "\n"
            key = None
            continue
        if mark == NO_DRAFTS:
            none_marker = True
            continue
        m = re.fullmatch(r"<<<FILE (.+)>>>", mark)
        if not m:
            return None, "unexpected delimiter line %r" % mark[:80]
        name, _, fname = m.group(1).partition("/")
        if not DRAFT_NAME_RE.fullmatch(name):
            return None, "invalid specialist name in %r" % mark[:80]
        if fname not in DRAFT_FILES:
            return None, "file not allowed in %r (only %s)" % (mark[:80], ", ".join(DRAFT_FILES))
        if fname in drafts.setdefault(name, {}):
            return None, "duplicate block for %s/%s" % (name, fname)
        key, body = (name, fname), []
    if key:
        return None, "unclosed block for %s/%s" % key
    if none_marker and drafts:
        return None, "%s together with draft blocks" % NO_DRAFTS
    if not drafts and not none_marker:
        return None, "no draft block and no %s line" % NO_DRAFTS
    for name, files in drafts.items():
        missing = [f for f in DRAFT_FILES if f not in files]
        if missing:
            return None, "%s: missing %s" % (name, ", ".join(missing))
        fm = re.match(r"---\n(.*?)\n---(\n|\Z)", files["AGENT.md"], re.S)
        if not fm or not re.search(r"^name:[ \t]*%s[ \t]*$" % re.escape(name), fm.group(1), re.M):
            return None, "%s: AGENT.md frontmatter must contain 'name: %s'" % (name, name)
    return drafts, None


def load_specialist_ctl():
    """specialists/specialist_ctl.py next to this file (single source of the catalog rules)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "specialists", "specialist_ctl.py")
    spec = importlib.util.spec_from_file_location("specialist_ctl", path)
    module = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    return module


MARKS = ("SUPPORTED", "WEAK", "UNSUPPORTED", "CONTRADICTED")
MAX_ROUNDS = 2  # docs/WORKFLOW.md, rework loop


def review_rows(path, eval_id):
    """Rows {id: {header: cell}} of every table with a mark column; None if the file is absent
    or its first heading does not name this evaluation-id."""
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    title = next((l for l in lines if l.startswith("#")), "")
    if not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(eval_id), title):
        return None
    rows, header = [], None
    for line in lines:
        line = line.strip()
        if not line.startswith("|"):
            header = None
            continue
        cells = [c.strip(" *`") for c in re.split(r"(?<!\\)\|", line.strip("|"))]
        if header is None:
            header = [c.lower() for c in cells]
        elif not all(set(c) <= set("-: ") for c in cells):
            row = dict(zip(header, cells))
            mark = next((row[k] for k in ("mức", "mark") if k in row), None)
            if mark is not None:
                state = next((v for k, v in row.items() if "open" in k or k in ("trạng thái", "state")), "")
                reason = next((row[k] for k in ("lý do", "reason") if k in row), "")
                rows.append((cells[0].lstrip("#"), (mark.split() or [""])[0].strip(" *`.,").upper(),
                             state.lower(), reason))
    return rows


def review_status(root, eval_id):
    """Step 8 check. Returns (open row ids that the report must state, problems)."""
    work = os.path.join(root, "workspace", "working")
    path = os.path.join(work, "04-review.md")
    base = review_rows(path, eval_id)
    if base is None:
        return [], ["evidence review missing: %s must exist and name %s in its first heading" % (path, eval_id)]
    if not base:
        return [], ["04-review.md holds no table row with a mark column (Mức)"]
    problems, items = [], {}
    for rid, mark, _, _ in base:
        if rid in items:
            problems.append("04-review.md: row #%s listed twice" % rid)
        if mark not in MARKS:
            problems.append("04-review.md: row #%s has no valid mark (%s)" % (rid, "/".join(MARKS)))
        items[rid] = {"closed": mark == "SUPPORTED", "rounds": 0, "reason": ""}
    for n in range(1, MAX_ROUNDS + 1):
        for rid, mark, state, reason in review_rows(os.path.join(work, "04-review-r%d.md" % n), eval_id) or []:
            if mark not in MARKS or state not in ("open", "closed"):
                problems.append("04-review-r%d.md: row #%s needs a valid mark and 'open' or 'closed'" % (n, rid))
                continue
            item = items.setdefault(rid, {"closed": False, "rounds": 0, "reason": ""})
            item.update(closed=state == "closed", rounds=item["rounds"] + 1, reason=reason)
    open_ids = []
    for rid, item in items.items():
        if item["closed"]:
            continue
        if item["rounds"] < MAX_ROUNDS:
            problems.append("review row #%s not closed after %d of %d rework rounds (04-review-r<n>.md)"
                            % (rid, item["rounds"], MAX_ROUNDS))
        elif item["reason"] in ("", "-"):
            problems.append("review row #%s stays open without the reviewer's reason (column Lý do)" % rid)
        else:
            open_ids.append(rid)
    return open_ids, problems


def unstated_open(parts, open_ids):
    """Open items must appear as a line 'OPEN #<row>: ...' in both report parts."""
    out = []
    for key in ("evaluation_results", "improvement_analysis"):
        for rid in open_ids:
            if key in parts and not re.search(r"(?m)^[\s>*-]*OPEN #%s:\**\s*\S" % re.escape(rid), parts[key]):
                out.append("%s: open review item not stated, add a line 'OPEN #%s: <reason>'" % (key, rid))
    return out


def write_drafts(root, drafts):
    """Write validated drafts into specialists/proposed/<name>/. Returns (written dirs, problem)."""
    base = os.path.join(os.path.realpath(root), "specialists")
    proposed = os.path.join(base, "proposed")
    if os.path.realpath(proposed) != proposed:  # specialists/ or proposed/ is a symlink
        return [], "symlinked path, refusing to write: %s" % proposed
    try:  # check every name before the first write, with the same rule as `propose`
        ctl = load_specialist_ctl()
        st = ctl.Store(base)
        cat = st.load()
        for name in drafts:
            p = os.path.join(proposed, name)
            if os.path.lexists(p):
                return [], "already exists, never overwritten: %s" % p
            why = ctl.propose_block(st, cat, name)
            if why:
                return [], "draft %s could not be registered: %s" % (name, why)
    except Exception as e:  # unreadable catalog or tool: write nothing
        return [], "cannot check the specialist catalog: %s" % e
    staged, written = [], []
    try:
        os.makedirs(proposed, exist_ok=True)
        for name, files in drafts.items():
            tmp = tempfile.mkdtemp(dir=proposed, prefix=".tmp-")
            staged.append((name, tmp))
            os.chmod(tmp, 0o755)  # mkdtemp/mkstemp are owner-only; drafts are meant to be readable
            for fname, content in files.items():
                _atomic_write(os.path.join(tmp, fname), content)
                os.chmod(os.path.join(tmp, fname), 0o644)
        for name, tmp in staged:
            dest = os.path.join(proposed, name)
            os.rename(tmp, dest)
            written.append(dest)
    except (OSError, UnicodeError) as e:
        return written, "%s (complete folders already written: %s)" % (e, ", ".join(written) or "none")
    finally:
        for _, tmp in staged:  # only this run's own unrenamed staging folders
            if os.path.isdir(tmp):
                shutil.rmtree(tmp, ignore_errors=True)
    return written, None


def run_agent(root, agent, prompt_file, out, add_dirs, timeout, max_turns, split_id, drafts_mode=False):
    """Run one agent headless; never save an empty or failed answer. Returns exit code."""
    outdir = os.path.dirname(os.path.abspath(out))
    err_path = os.path.join(outdir, "err-%s.txt" % agent)

    def fail(reason, detail=""):
        try:
            _atomic_write(err_path, "agent=%s\nreason=%s\n%s\n" % (agent, reason, detail))
        except OSError:
            pass
        print("RUN_FAILED agent=%s reason=%s (details: %s)" % (agent, reason, err_path))
        return 3

    agents, errors = build(root)
    if errors:
        return fail("agents-invalid", "; ".join(errors))
    if agent not in agents:
        return fail("unknown-agent")
    if split_id and agent != "report-writer":
        return fail("split-reports-only-for-report-writer")
    if drafts_mode and agent != "specialist-builder":
        return fail("split-drafts-only-for-specialist-builder")
    if agent == "specialist-builder" and not drafts_mode:
        return fail("specialist-builder-needs---split-drafts")
    if agent == "report-writer":
        if not split_id:
            return fail("report-writer-needs---split-reports-<id>")
        if not re.fullmatch(r"\d{8}-\d{4}-[a-z0-9][a-z0-9-]*", split_id):
            return fail("bad-evaluation-id")
        rdir = os.path.join(root, "workspace", "reports", split_id)
        if os.path.isdir(rdir) and any(not x.startswith(".") for x in os.listdir(rdir)):
            return fail("report-folder-not-empty", "%s already holds files; never overwritten, use a new id" % rdir)
        open_ids, problems = review_status(root, split_id)
        if problems:
            return fail("evidence-review-not-finished", "; ".join(problems))
    try:
        with open(prompt_file, encoding="utf-8") as fh:
            prompt = fh.read()
    except OSError as e:
        return fail("prompt-unreadable", str(e))
    if not prompt.strip():
        return fail("prompt-empty")
    ajson = os.path.join(outdir, "agents.json")
    try:
        _atomic_write(ajson, json.dumps(agents, ensure_ascii=False))
        os.chmod(ajson, 0o600)
    except OSError as e:
        return fail("cannot-write-agents-json", str(e))
    cmd = ["claude", "-p", "--agents", ajson, "--agent", agent, "--output-format", "json"]
    if drafts_mode:
        cmd += ["--disallowedTools", "Write"]  # the runner is the only writer of drafts
    if max_turns:
        cmd += ["--max-turns", str(max_turns)]
    for d in add_dirs:
        cmd += ["--add-dir", d]
    try:
        # prompt goes through stdin: a leading "/" is never read as a slash command
        cp = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                            timeout=timeout, cwd=root)
    except subprocess.TimeoutExpired:
        return fail("timeout", "no answer within %s s" % timeout)
    except OSError as e:
        return fail("cannot-start-claude", str(e))
    if cp.returncode != 0:
        return fail("exit-code-%d" % cp.returncode, (cp.stderr or "")[-2000:] + (cp.stdout or "")[-1000:])
    try:
        data = json.loads(cp.stdout)
    except ValueError:
        return fail("output-not-json", (cp.stdout or "")[:500] + (cp.stderr or "")[-500:])
    if data.get("is_error") or str(data.get("subtype", "success")) != "success":
        return fail("agent-error-%s" % data.get("subtype", "unknown"),
                    "%s\nnum_turns=%s" % (str(data.get("result", ""))[:1000], data.get("num_turns")))
    text = str(data.get("result") or "").strip()
    if len(text) < 20:
        return fail("empty-answer", "result=%r num_turns=%s stderr=%s" % (
            text[:100], data.get("num_turns"), (cp.stderr or "")[-500:]))
    _atomic_write(out, text + "\n")
    if split_id:
        parts, why = split_reports(text)
        if why:
            return fail("no-usable-report-output", why)
        missing = unstated_open(parts, open_ids)
        if missing:  # checked before writing: a written folder is never overwritten
            return fail("open-review-items-not-stated", "; ".join(missing))
        why = write_reports(rdir, split_id, parts)
        if why:
            return fail("cannot-write-reports", why)
        written = []
        for name in REPORT_FILES:
            p = os.path.join(rdir, name)
            if not os.path.isfile(p) or os.path.getsize(p) == 0:
                return fail("file-not-written", p)
            written.append("%s (%d bytes)" % (p, os.path.getsize(p)))
        print("RUN_OK agent=%s turns=%s files=%s (confirm with --gate)" % (agent, data.get("num_turns"), "; ".join(written)))
    elif drafts_mode:
        drafts, why = split_drafts(text)
        if why:
            return fail("no-usable-draft-output", why)
        written, why = write_drafts(root, drafts)
        if why:
            return fail("cannot-write-drafts", why)
        print("RUN_OK agent=%s turns=%s drafts=%d dirs=%s out=%s (not registered: Leader runs register, then approve)"
              % (agent, data.get("num_turns"), len(written), "; ".join(written) or "none", out))
    else:
        print("RUN_OK agent=%s bytes=%d turns=%s out=%s"
              % (agent, len(text.encode("utf-8")), data.get("num_turns"), out))
    return 0


def _numbers_and_total_lines(evaluation, kind):
    """(set of numeric totals, total lines) for 'Tổng điểm <kind>:' lines of the evaluation."""
    numbers, lines = set(), []
    for line in evaluation.splitlines():
        m = re.search(r"Tổng điểm %s\s*:(.*)$" % kind, line.replace("*", "").replace("`", ""))
        if m:
            lines.append(m.group(1))
            n = re.match(r"\s*(\d+(?:[.,]\d+)?)", m.group(1))
            if n:
                numbers.add(float(n.group(1).replace(",", ".")))
    return numbers, lines


def weights_approved(root):
    try:
        with open(os.path.join(root, "config", "scoring-config.json"), encoding="utf-8") as fh:
            status = str(json.load(fh).get("status", "")).upper()
    except (OSError, ValueError, AttributeError):
        return False
    return "APPROVED" in status and "NEED" not in status and "NOT_APPROVED" not in status


def check_summary(root, summary, evaluation):
    """Problems of summary.md against the evaluation results (score never invented or dropped)."""
    problems = []
    sections = {s["heading"]: s["content"] for s in split_sections(summary)}

    def section(prefix):
        return next((c for h, c in sections.items() if ("## " + h).startswith(prefix)), "")

    for prefix in REPORT_HEADINGS["summary.md"]:
        if sum(("## " + s["heading"]).startswith(prefix) for s in split_sections(summary)) > 1:
            problems.append("summary.md: heading '%s' appears more than once" % prefix)
    plain = summary.replace("*", "").replace("`", "")
    if len(re.findall(r"Tổng điểm(?:\s+(?:Agent|Team))?\s*(?:\([^)\n]*\))?\s*:", plain, re.I)) > 1:
        problems.append("summary.md: 'Tổng điểm:' may appear only once in the whole summary")

    if not section("## Đối tượng đã đánh giá"):
        problems.append("summary.md: section 'Đối tượng đã đánh giá' is empty")
    if not re.search(r"^\s*1[.)]\s+\S", section("## Cần cải thiện"), re.M):
        problems.append("summary.md: 'Cần cải thiện' has no prioritised list (1., 2., ...)")
    score = section("## Tổng điểm").replace("*", "").replace("`", "")
    lines = re.findall(r"^-\s*Tổng điểm:[ \t]*(.+)$", score, re.M)
    if len(lines) != 1:
        return problems + ["summary.md: section 'Tổng điểm' needs exactly one line '- Tổng điểm: ...'"]
    kinds = re.findall(r"^\|\s*Loại\s*\|\s*(Agent|Team)\b", evaluation.replace("*", "").replace("`", ""), re.M)
    if len(set(kinds)) != 1 or re.search(r"^\|\s*Loại\s*\|\s*Agent\s*/", evaluation, re.M):
        return problems + ["evaluation_results: section 1 row '| Loại | Agent |' or '| Loại | Team |' missing"]
    numbers, totals = _numbers_and_total_lines(evaluation, kinds[0])
    value = lines[0].strip()
    # the whole value must match: a second number or remark on the line is refused
    n = re.fullmatch(r"(\d+(?:[.,]\d+)?)(?:\s*/\s*100)?(?:\s*\(%s\))?\.?" % PROVISIONAL, value)
    if n:
        if len(numbers) != 1 or float(n.group(1).replace(",", ".")) not in numbers:
            problems.append("summary.md: total score %s does not equal 'Tổng điểm %s' of the evaluation results (%s)"
                            % (n.group(1), kinds[0], sorted(numbers) or "none"))
        provisional = not weights_approved(root) or any(PROVISIONAL in t for t in totals)
        if provisional and PROVISIONAL not in value:
            problems.append("summary.md: total score must carry the label '%s'" % PROVISIONAL)
    elif value.rstrip(".") == NO_SCORE:
        if numbers:
            problems.append("summary.md: says '%s' but the evaluation results give %s" % (NO_SCORE, sorted(numbers)))
        # accept only on positive proof: the standard line says "không ghi" and no other form gives a number
        ev = evaluation.replace("*", "").replace("`", "")
        if not re.search(r"^-\s*Tổng điểm %s\s*:\s*không ghi\b" % kinds[0], ev, re.M) \
                or re.search(r"Tổng điểm %s\s*(?:\([^)\n]*\))?\s*[:|=]\s*\d" % kinds[0], ev):
            problems.append("summary.md: '%s' needs the line '- Tổng điểm %s: không ghi' in the evaluation results "
                            "and no other total for it" % (NO_SCORE, kinds[0]))
        if not re.search(r"^-\s*Lý do:[ \t]*\S", score, re.M):
            problems.append("summary.md: '%s' needs a line '- Lý do: ...'" % NO_SCORE)
    else:
        problems.append("summary.md: '- Tổng điểm:' must be only a number (optional '/100', '(%s)') or '%s'"
                        % (PROVISIONAL, NO_SCORE))
    return problems


def check_report_json(text, eval_id):
    """Returns ({part: markdown}, problems)."""
    try:
        data = json.loads(text)
    except ValueError as e:
        return {}, ["report.json: not valid JSON (%s)" % e]
    if not isinstance(data, dict):
        return {}, ["report.json: top level must be an object"]
    parts, problems = {}, []
    if data.get("evaluation_id") != eval_id:
        problems.append("report.json: evaluation_id is not %s" % eval_id)
    if not (isinstance(data.get("target"), str) and data["target"].strip()):
        problems.append("report.json: target is empty (no '- Đối tượng:' line in the evaluation results)")
    for key in REPORT_BLOCKS[:2]:
        part = data.get(key)
        md = part.get("markdown") if isinstance(part, dict) else None
        if not isinstance(md, str) or not md.strip():
            problems.append("report.json: %s.markdown missing or empty" % key)
            continue
        parts[key] = md
        if part.get("sections") != split_sections(md):
            problems.append("report.json: %s.sections do not match its markdown" % key)
    return parts, problems


def gate(root, eval_id):
    """Step 9 completion gate: report.json and summary.md exist and are complete. Exit 0 or 4."""
    if not re.fullmatch(r"\d{8}-\d{4}-[a-z0-9][a-z0-9-]*", eval_id or ""):
        print("GATE_FAILED bad evaluation-id %r (format YYYYMMDD-HHMM-<name>)" % eval_id)
        return 4
    d = os.path.join(root, "workspace", "reports", eval_id)
    problems, parts = [], {}
    placeholders = set()  # exact `<...>` placeholders copied from templates/*.md
    tdir = os.path.join(root, "templates")
    if os.path.isdir(tdir):
        for tf in os.listdir(tdir):
            if tf.endswith(".md"):
                with open(os.path.join(tdir, tf), encoding="utf-8") as fh:
                    placeholders.update(re.findall(r"`<[^`>\n]+>`", fh.read()))
    placeholders -= {"`<evaluation-id>`", "`<...>`"}  # legit in prose; id is checked separately
    if not os.path.isdir(d):
        problems.append("folder missing: %s" % d)
    else:
        for f in sorted(x for x in os.listdir(d) if not x.startswith(".")):
            if f not in REPORT_FILES:
                problems.append("unexpected extra file: %s (exactly two files)" % f)
        for f in REPORT_FILES:
            p = os.path.join(d, f)
            if not os.path.isfile(p):
                problems.append("file missing: %s" % f)
                continue
            if os.path.getsize(p) == 0:
                problems.append("file empty (0 bytes): %s" % f)
                continue
            with open(p, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if f == "report.json":
                found, bad = check_report_json(text, eval_id)
                parts.update(found)
                problems.extend(bad)
            else:
                parts[f] = text
        for key, text in parts.items():
            size = len(text.encode("utf-8"))
            if size < (MIN_SUMMARY_BYTES if key == "summary.md" else MIN_REPORT_BYTES):
                problems.append("%s: too short (%d bytes)" % (key, size))
            lines = text.splitlines()
            for h in REPORT_HEADINGS[key]:
                if not any(l.startswith(h) for l in lines):
                    problems.append("%s: missing section heading '%s'" % (key, h))
            left = sorted(t for t in placeholders if t in text)
            if left:
                problems.append("%s: unfilled template placeholder(s) still present: %s" % (key, ", ".join(left[:5])))
            if eval_id not in text:
                problems.append("%s: evaluation-id %s not stated" % (key, eval_id))
        if "summary.md" in parts and "evaluation_results" in parts:
            problems.extend(check_summary(root, parts["summary.md"], parts["evaluation_results"]))
    open_ids, review_problems = review_status(root, eval_id)
    problems.extend(review_problems)
    problems.extend(unstated_open(parts, open_ids))
    if problems:
        print("GATE_FAILED %s" % eval_id)
        for p in problems:
            print(" - " + p)
        print("Do NOT announce the evaluation as done. Tell the user exactly the items above.")
        return 4
    print("GATE_PASSED %s\n %s\n %s" % (eval_id, os.path.join(d, REPORT_FILES[0]), os.path.join(d, REPORT_FILES[1])))
    return 0


def main(argv):
    root = os.path.dirname(os.path.abspath(__file__))
    out, check = None, False
    run, pfile, add_dirs, timeout, max_turns = None, None, [], 900, 40
    split_id, gate_id, drafts_mode = None, None, False
    it = iter(argv)
    for a in it:
        if a == "--root":
            root = os.path.abspath(next(it, ""))
        elif a == "--run":
            run = next(it, None)
        elif a == "--prompt-file":
            pfile = next(it, None)
        elif a == "--add-dir":
            add_dirs.append(os.path.abspath(next(it, "")))
        elif a == "--timeout":
            timeout = int(next(it, "900"))
        elif a == "--max-turns":
            max_turns = int(next(it, "40"))
        elif a == "--split-reports":
            split_id = next(it, None)
        elif a == "--split-drafts":
            drafts_mode = True
        elif a == "--gate":
            gate_id = next(it, None)
        elif a == "--out":
            out = next(it, None)
        elif a == "--check":
            check = True
        else:
            print(__doc__, file=sys.stderr); return 2
    if gate_id is not None:
        return gate(root, gate_id)
    if run:
        if not (pfile and out):
            print(__doc__, file=sys.stderr)
            return 2
        return run_agent(root, run, pfile, out, add_dirs, timeout, max_turns, split_id, drafts_mode)
    agents, errors = build(root)
    if errors:
        for e in errors:
            print("ERROR: " + e, file=sys.stderr)
        return 1
    if check:
        print("OK: %d agents valid" % len(agents)); return 0
    data = json.dumps(agents, ensure_ascii=False, indent=2)
    if out:
        try:
            d = os.path.dirname(os.path.abspath(out))
            fd, tmp = tempfile.mkstemp(dir=d, prefix=".agents-", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(data + "\n")
            os.replace(tmp, out)
        except OSError as e:
            print("ERROR: cannot write %s: %s" % (out, e), file=sys.stderr); return 2
        print(out)
    else:
        print(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
