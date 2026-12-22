#!/usr/bin/env python3
"""Build and validate the Meta-Team `--agents` JSON from agents/*.md (stdlib only).

Usage:
  build_agents_json.py [--root DIR] [--out FILE] [--check]
  build_agents_json.py [--root DIR] --run AGENT --prompt-file F --out FILE
        [--add-dir D ...] [--timeout SEC] [--max-turns N] [--split-reports EVALUATION_ID]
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
has no write permission and returns both reports as text, each between the delimiter lines
`<<<FILE 01-evaluation-results.md>>>` ... `<<<END FILE>>>` and
`<<<FILE 02-improvement-analysis.md>>>` ... `<<<END FILE>>>`. The runner validates that both
blocks exist and are non-empty, refuses if workspace/reports/<ID>/ already holds any file
(never overwrites), writes both files atomically, re-reads them, and only then prints RUN_OK.
No usable two-file output: RUN_FAILED, exit 3, nothing written. (Reason: acceptEdits does not
cover sensitive paths inside the dot-claude folder, so a headless agent cannot write the
reports where the team is installed.) Confirm with --gate afterwards. --out keeps the raw
reply for audit.
--gate: step 9 completion gate. Exit 0 only if workspace/reports/<id>/ holds exactly
01-evaluation-results.md and 02-improvement-analysis.md, non-empty, all required headings,
no leftover template placeholder; otherwise lists exactly what is missing and exits 4.
"""
import json
import os
import re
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


REPORT_FILES = ["01-evaluation-results.md", "02-improvement-analysis.md"]
REPORT_HEADINGS = {  # line prefixes required in each report (from templates/*.md)
    "01-evaluation-results.md": ["## 0.", "## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.",
                                 "## 7.", "## 8.", "## 9.", "## 10.", "## 11."],
    "02-improvement-analysis.md": ["## A.", "## B.", "## C.", "## D.", "## E.", "## F.", "## G.", "## H."],
}
MIN_REPORT_BYTES = 800


def _atomic_write(path, data):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".part")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    os.replace(tmp, path)


def split_reports(text):
    """Split report-writer text into {name: content}. Returns (parts, problem or None)."""
    parts = {}
    for name in REPORT_FILES:
        m = re.search(r"^<<<FILE %s>>>[ \t]*\r?\n(.*?)\r?\n<<<END FILE>>>[ \t]*$" % re.escape(name),
                      text, re.S | re.M)
        if not m:
            return None, "missing or unclosed block for %s" % name
        body = m.group(1).strip()
        if re.search(r"^<<<(FILE|END FILE)", body, re.M):
            return None, "block for %s contains a stray delimiter (unclosed or nested block)" % name
        if len(body) < 200:
            return None, "block for %s is empty or too short (%d chars)" % (name, len(body))
        parts[name] = body
    return parts, None


def run_agent(root, agent, prompt_file, out, add_dirs, timeout, max_turns, split_id):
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
    if agent == "report-writer":
        if not split_id:
            return fail("report-writer-needs---split-reports-<id>")
        if not re.fullmatch(r"\d{8}-\d{4}-[a-z0-9][a-z0-9-]*", split_id):
            return fail("bad-evaluation-id")
        rdir = os.path.join(root, "workspace", "reports", split_id)
        if os.path.isdir(rdir) and any(not x.startswith(".") for x in os.listdir(rdir)):
            return fail("report-folder-not-empty", "%s already holds files; never overwritten, use a new id" % rdir)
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
            return fail("no-usable-two-file-output", why)
        written = []
        try:
            for name in REPORT_FILES:
                _atomic_write(os.path.join(rdir, name), parts[name] + "\n")
                os.chmod(os.path.join(rdir, name), 0o644)  # mkstemp makes 0600; reports are meant to be readable
            for name in REPORT_FILES:
                p = os.path.join(rdir, name)
                if not os.path.isfile(p) or os.path.getsize(p) == 0:
                    return fail("file-not-written", p)
                written.append("%s (%d bytes)" % (p, os.path.getsize(p)))
        except OSError as e:
            return fail("cannot-write-reports", "%s: %s" % (rdir, e))
        print("RUN_OK agent=%s turns=%s files=%s (confirm with --gate)" % (agent, data.get("num_turns"), "; ".join(written)))
    else:
        print("RUN_OK agent=%s bytes=%d turns=%s out=%s"
              % (agent, len(text.encode("utf-8")), data.get("num_turns"), out))
    return 0


def gate(root, eval_id):
    """Step 9 completion gate: both reports exist, non-empty, complete. Exit 0 or 4."""
    if not re.fullmatch(r"\d{8}-\d{4}-[a-z0-9][a-z0-9-]*", eval_id or ""):
        print("GATE_FAILED bad evaluation-id %r (format YYYYMMDD-HHMM-<name>)" % eval_id)
        return 4
    d = os.path.join(root, "workspace", "reports", eval_id)
    problems = []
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
            size = os.path.getsize(p)
            if size == 0:
                problems.append("file empty (0 bytes): %s" % f)
                continue
            with open(p, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if size < MIN_REPORT_BYTES:
                problems.append("file too short (%d bytes): %s" % (size, f))
            lines = text.splitlines()
            for h in REPORT_HEADINGS[f]:
                if not any(l.startswith(h) for l in lines):
                    problems.append("%s: missing section heading '%s'" % (f, h))
            left = sorted(t for t in placeholders if t in text)
            if left:
                problems.append("%s: unfilled template placeholder(s) still present: %s" % (f, ", ".join(left[:5])))
            if eval_id not in text:
                problems.append("%s: evaluation-id %s not stated in the file" % (f, eval_id))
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
    split_id, gate_id = None, None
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
        return run_agent(root, run, pfile, out, add_dirs, timeout, max_turns, split_id)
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
