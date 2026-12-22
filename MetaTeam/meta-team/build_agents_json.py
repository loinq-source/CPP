#!/usr/bin/env python3
"""Build and validate the Meta-Team `--agents` JSON from agents/*.md (stdlib only).

Usage:
  build_agents_json.py [--root DIR] [--out FILE] [--check]

Prints a JSON object {name: {description, prompt, tools, model}} to stdout (or --out,
written atomically). With --check it only validates and prints OK. Exit 0 = valid,
1 = validation failed (errors on stderr), 2 = usage/IO error. Never writes into the
evaluated object; only reads the team folder.
"""
import json
import os
import re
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


def main(argv):
    root = os.path.dirname(os.path.abspath(__file__))
    out, check = None, False
    it = iter(argv)
    for a in it:
        if a == "--root":
            root = os.path.abspath(next(it, ""))
        elif a == "--out":
            out = next(it, None)
        elif a == "--check":
            check = True
        else:
            print(__doc__, file=sys.stderr); return 2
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
