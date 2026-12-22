#!/usr/bin/env python3
"""specialist_ctl.py - minimal stdlib helper for Meta-Team specialists (SPEC 4, 4.3).

Addition beyond the SPEC 12 tree. No network, no third-party packages, never deletes.

Layout under --root (default: the folder of this script):
  catalog.json                       list, scope (agent|team), expertise, status, version
  approved/<name>/                   Leader-approved specialist (AGENT.md, scoring-criteria.md, references.md)
  proposed/<name>/                   pending proposal (+ proposal.json written by this tool)
  versions/<name>/vN/                saved copy of every approved version
  versions/<name>/history.jsonl      audit log (proposal, sources, reason, checks, approver)
  versions/<name>/{proposals,rejected}/<id>/   closed proposals (moved, never deleted)
  evaluations/<eval-id>/<name>/      criteria snapshot locked for one evaluation run

Rules (SPEC 4.3): a specialist may only PROPOSE; Specialist Builder checks; the Leader
approves (--as leader); versions are kept and restorable; a locked evaluation never
changes; a proposal that widens tools/permissions/MCP is refused without --leader-widen.
Note: "--as leader" is a role gate for the workflow, not authentication.
"""
import argparse, hashlib, json, os, re, shutil, sys, tempfile
from datetime import datetime, timezone

FILES = ("AGENT.md", "scoring-criteria.md", "references.md")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SCOPES = ("agent", "team")  # what the specialist helps to score
BASELINE = {"read", "grep", "glob"}  # read-only default for a new specialist
EXIT = {"ok": 0, "error": 1, "missing": 3, "deprecated": 4, "widening": 5, "check_failed": 6, "broken": 7}


class Fail(Exception):
    def __init__(self, msg, code=1):
        super().__init__(msg)
        self.code = code


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def atomic_write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    with os.fdopen(fd, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    os.replace(tmp, path)


def write_json(path, obj):
    atomic_write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def check_name(name):
    if not NAME_RE.match(name or ""):
        raise Fail("invalid specialist name (use a-z 0-9 -): %r" % name)


def safe_src(d):
    """Return {filename: bytes} from a draft dir; refuse symlinks / missing files."""
    out = {}
    for f in FILES:
        p = os.path.join(d, f)
        if os.path.islink(p) or not os.path.isfile(p):
            raise Fail("draft file missing or symlink: %s" % p)
        out[f] = open(p, "rb").read()
    return out


def parse_front(text):
    """Minimal frontmatter parse -> dict of lowercase keys."""
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    d = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                d[k.strip().lower()] = v.strip()
    return d


def capability_set(agent_md_bytes):
    """Tokens of tools + mcp + permissions declared in AGENT.md frontmatter."""
    fm = parse_front(agent_md_bytes.decode("utf-8", "replace"))
    toks = set()
    for key in ("tools", "mcp", "permissions"):
        for t in re.split(r"[,\s]+", fm.get(key, "")):
            t = t.strip().lower()
            if t and t not in ("none", "-"):
                toks.add(("%s:%s" % (key, t)) if key != "tools" else t)
    return toks


def baseline_caps():
    return set(BASELINE) | {"permissions:read-only"}


class Store:
    def __init__(self, root):
        self.root = os.path.realpath(root)
        self.cat_path = os.path.join(self.root, "catalog.json")

    def p(self, *a):
        path = os.path.realpath(os.path.join(self.root, *a))
        if path != self.root and not path.startswith(self.root + os.sep):
            raise Fail("path escapes root: %s" % path)
        return path

    def load(self):
        if not os.path.exists(self.cat_path):
            return {"schema": "meta-team.specialists.catalog/1", "specialists": []}
        return json.load(open(self.cat_path, encoding="utf-8"))

    def save(self, cat):
        write_json(self.cat_path, cat)

    def entry(self, cat, name):
        for e in cat["specialists"]:
            if e["name"] == name:
                return e
        return None

    def log(self, name, **rec):
        rec["time"] = now()
        path = self.p("versions", name, "history.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def copy_files(self, src_files, dest_dir):
        for f, data in src_files.items():
            atomic_write(os.path.join(dest_dir, f), data)

    def read_dir(self, d):
        return {f: open(os.path.join(d, f), "rb").read() for f in FILES}

    def save_version(self, name, n):
        dest = self.p("versions", name, "v%d" % n)
        src = self.p("approved", name)
        files = self.read_dir(src)
        for f, data in files.items():  # idempotent only if identical; a partial save is completed
            old = os.path.join(dest, f)
            if os.path.isfile(old) and sha(old) != hashlib.sha256(data).hexdigest():
                raise Fail("version v%d already saved with different content" % n)
        self.copy_files(files, dest)
        return dest

    def missing(self, name):
        """Files of approved/<name> that are absent (or not regular files)."""
        out = []
        for f in FILES:
            p = os.path.join(self.root, "approved", name, f)
            if os.path.islink(p) or not os.path.isfile(p):
                out.append(f)
        return out

    def broken(self, e):
        """Catalog says approved/deprecated but the folder does not hold the files."""
        return self.missing(e["name"]) if e["status"] in ("approved", "deprecated") else []

    def saved_versions(self, name):
        """Version numbers in versions/<name>/ that hold all files."""
        d = os.path.join(self.root, "versions", name)
        if not os.path.isdir(d):
            return []
        return sorted(int(x[1:]) for x in os.listdir(d) if re.fullmatch(r"v\d+", x)
                      and all(os.path.isfile(os.path.join(d, x, f)) for f in FILES))

    def next_version(self, name, e):
        d = os.path.join(self.root, "versions", name)
        used = [int(x[1:]) for x in os.listdir(d) if re.fullmatch(r"v\d+", x)] if os.path.isdir(d) else []
        return max([e["version"] if e else 0] + used) + 1

    def preserve_current(self, name, e):
        """Keep whatever is in approved/<name> before it is overwritten."""
        src = self.p("approved", name)
        have = {f: open(os.path.join(src, f), "rb").read() for f in FILES
                if os.path.isfile(os.path.join(src, f))}
        if not have:
            return
        if e and e["version"] >= 1:
            vdir = self.p("versions", name, "v%d" % e["version"])
            same = [os.path.isfile(os.path.join(vdir, f)) and sha(os.path.join(vdir, f))
                    == hashlib.sha256(data).hexdigest() for f, data in have.items()]
            if all(same):
                return
            if not os.path.exists(vdir) and len(have) == len(FILES):
                self.copy_files(have, vdir)
                return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        self.copy_files(have, self.p("versions", name, "salvaged", stamp))

    def close_proposal(self, name, bucket, pid):
        src = self.p("proposed", name)
        dest = self.p("versions", name, bucket, pid)
        n = 2
        while os.path.exists(dest):  # two proposals in the same second
            dest = self.p("versions", name, bucket, "%s-%d" % (pid, n))
            n += 1
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        os.rename(src, dest)  # move, never delete
        return dest


def require_leader(args):
    if getattr(args, "as_role", None) != "leader":
        raise Fail("only the Leader may do this (use --as leader --by <name>)")
    if not args.by:
        raise Fail("--by <approver name> required")


def builder_check(new_files, base_caps, leader_widen, sources, scope):
    """Specialist Builder checks: files, sources, scope, tool widening, criteria diff."""
    checks = {}
    checks["files_present"] = all(new_files.get(f) for f in FILES)
    checks["sources_listed"] = bool(sources)
    new_caps = capability_set(new_files["AGENT.md"])
    widened = sorted(new_caps - base_caps)
    checks["widened_capabilities"] = widened
    checks["widening_flagged_by_leader"] = bool(leader_widen)
    checks["no_unapproved_widening"] = (not widened) or bool(leader_widen)
    fm = parse_front(new_files["AGENT.md"].decode("utf-8", "replace"))
    checks["frontmatter_name_ok"] = bool(fm.get("name"))
    # AGENT.md may omit scope (older drafts); if it states one it must agree with the catalog
    checks["frontmatter_scope_ok"] = fm.get("scope", scope) == scope
    checks["passed"] = all([checks["files_present"], checks["sources_listed"], checks["frontmatter_scope_ok"],
                            checks["no_unapproved_widening"], checks["frontmatter_name_ok"]])
    return checks


# ---------------- commands ----------------

def cmd_search(st, a):
    q = [t for t in re.split(r"[\s,]+", a.query.lower()) if t]
    hits = []
    for e in st.load()["specialists"]:
        if e["status"] != "approved" and not a.all:
            continue
        hay = " ".join([e["name"]] + e.get("expertise", [])).lower()
        if any(t in hay for t in q):
            lost = st.broken(e)
            hits.append(dict(e, files_missing=lost) if lost else e)
    print(json.dumps(hits, indent=2, ensure_ascii=False))
    if not hits:
        return EXIT["missing"]
    bad = [e["name"] for e in hits if "files_missing" in e]
    if bad:
        print("BROKEN: files missing in approved/ for: %s" % ", ".join(bad), file=sys.stderr)
        return EXIT["broken"]
    return 0


def recovery_hint(st, name):
    saved = st.saved_versions(name)
    if saved:
        return "restore %s --version %d --as leader --by <name>" % (name, saved[-1])
    return "no saved version is left; propose %s again (Leader approves)" % name


def require_files(st, e):
    lost = st.broken(e)
    if lost:
        raise Fail("BROKEN: %s is %s in catalog.json but files are missing in approved/%s: %s. Action: %s"
                   % (e["name"], e["status"], e["name"], ", ".join(lost), recovery_hint(st, e["name"])),
                   EXIT["broken"])


def pending(st, name):
    return os.path.isfile(st.p("proposed", name, "proposal.json"))


def propose_block(st, cat, name):
    """Why a new proposal for this name is refused, or None. The draft writer of
    build_agents_json.py uses the same rule, so it never writes a draft that cannot be registered."""
    if pending(st, name):
        return "a proposal for %s is already pending" % name
    e = st.entry(cat, name)
    if not e or e["status"] in ("rejected", "proposed", "deprecated"):
        return None
    if not st.broken(e):
        return "specialist %s already exists; use update-proposal for approved ones" % name
    if st.saved_versions(name):
        return "specialist %s has missing files; recover it with: %s" % (name, recovery_hint(st, name))
    return None


def phrase(text):
    """Comparable form of a domain phrase: case-insensitive, hyphen and space equivalent."""
    return " ".join(text.lower().replace("-", " ").split())


def cmd_check_fit(st, a):
    q = phrase(a.expertise)
    cat = st.load()
    # whole-phrase equality within one scope; an entry without scope never matches
    match = [e for e in cat["specialists"]
             if e.get("scope") == a.scope
             and q in [phrase(t) for t in [e["name"]] + e.get("expertise", [])]]
    for e in match:
        if e["status"] == "approved" and not st.broken(e):
            print("EXISTS: %s v%s (%s)" % (e["name"], e["version"], e["status"]))
            return 0
    pend = [e for e in match if e["status"] == "proposed" or pending(st, e["name"])]
    if pend:
        print("PENDING: %s awaiting Leader approval" % pend[0]["name"])
        return EXIT["missing"]
    for e in match:
        if st.broken(e):
            print("BROKEN: %s v%s is %s in catalog.json but files are missing: %s"
                  % (e["name"], e["version"], e["status"], ", ".join(st.broken(e))))
            print("action: %s" % recovery_hint(st, e["name"]))
            return EXIT["broken"]
    for e in match:
        if e["status"] == "deprecated":
            print("DEPRECATED: %s v%s (deprecated)" % (e["name"], e["version"]))
            print("reason: %s" % e.get("deprecated_reason", ""))
            print("action: ask Specialist Builder for a new proposal (same name is allowed)")
            return EXIT["deprecated"]
    print("MISSING: no %s specialist for %r; Specialist Builder should research and propose"
          % (a.scope, a.expertise))
    return EXIT["missing"]


def _new_entry(name, scope, expertise, caps):
    return {"name": name, "scope": scope, "expertise": expertise, "status": "proposed", "version": 0,
            "capabilities": sorted(caps), "agent": "independent",
            "created": now(), "updated": now()}


def cmd_propose(st, a, adopt=False):
    check_name(a.name)
    cat = st.load()
    why = propose_block(st, cat, a.name)
    if why:
        raise Fail(why)
    if os.path.isdir(st.p("proposed", a.name)) and not adopt:
        raise Fail("a draft folder proposed/%s already exists; register it, or the Leader rejects it" % a.name)
    old = st.entry(cat, a.name)
    replace = bool(old) and old["status"] in ("approved", "deprecated")  # entry stays until approval
    if replace and old.get("scope") in SCOPES and old["scope"] != a.scope:
        raise Fail("specialist %s has scope %s; the new proposal must keep it" % (a.name, old["scope"]))
    files = safe_src(a.from_dir)
    sources = [s for s in (a.sources or "").split(";") if s.strip()]
    chk = builder_check(files, baseline_caps(), a.leader_widen, sources, a.scope)
    if not chk["no_unapproved_widening"]:
        st.log(a.name, event="proposal_refused", reason="widening", widened=chk["widened_capabilities"])
        raise Fail("REFUSED: proposal widens tools/permissions beyond read-only baseline: %s "
                   "(needs Leader flag --leader-widen)" % chk["widened_capabilities"], EXIT["widening"])
    d = st.p("proposed", a.name)
    st.copy_files(files, d)
    prop = {"kind": "new", "id": "new-" + now().replace(":", ""), "name": a.name, "scope": a.scope,
            "base_version": 0,
            "sources": sources, "reason": a.reason or "new specialist", "proposed_by": a.by or "specialist-builder",
            "created": now(), "builder_check": chk, "status": "proposed"}
    # one --expertise value is one domain phrase (commas are part of it); repeat the flag for more
    exp = [x.strip() for x in (a.expertise or []) if x.strip()]
    if replace:
        prop.update(kind="replace", base_version=old["version"], prior_status=old["status"], expertise=exp)
    write_json(os.path.join(d, "proposal.json"), prop)
    if not replace:
        if old:  # previously rejected or never completed: reopen
            cat["specialists"].remove(old)
        cat["specialists"].append(_new_entry(a.name, a.scope, exp, capability_set(files["AGENT.md"])))
        st.save(cat)
    st.log(a.name, event="proposed", kind=prop["kind"], scope=a.scope, sources=sources, reason=prop["reason"],
           builder_check=chk)
    print("PROPOSED %s (builder_check passed=%s) -> awaiting Leader approval" % (a.name, chk["passed"]))
    return 0


def cmd_register(st, a):
    """Adopt a draft the Specialist Builder wrote straight into proposed/<name>/ (no proposal.json yet)."""
    check_name(a.name)
    d = st.p("proposed", a.name)
    if not os.path.isdir(d):
        raise Fail("no draft folder proposed/%s to register" % a.name, EXIT["missing"])
    if os.path.exists(os.path.join(d, "proposal.json")):
        raise Fail("a proposal for %s is already pending/registered" % a.name)
    a.from_dir = d
    return cmd_propose(st, a, adopt=True)


def cmd_update_proposal(st, a):
    check_name(a.name)
    cat = st.load()
    e = st.entry(cat, a.name)
    if e and e["status"] == "deprecated":
        raise Fail("%s is deprecated; use propose (new proposal, same name) or restore" % a.name, EXIT["deprecated"])
    if not e or e["status"] != "approved":
        raise Fail("no approved specialist %s to update" % a.name, EXIT["missing"])
    require_files(st, e)
    if os.path.isdir(st.p("proposed", a.name)):
        raise Fail("a proposal for %s is already pending" % a.name)
    files = safe_src(a.from_dir)
    sources = [s for s in (a.sources or "").split(";") if s.strip()]
    base_caps = capability_set(open(st.p("approved", a.name, "AGENT.md"), "rb").read())
    if e.get("scope") not in SCOPES:
        raise Fail("specialist %s has no scope in catalog.json; set it to agent or team first" % a.name)
    chk = builder_check(files, base_caps, a.leader_widen, sources, e["scope"])
    old_crit = sha(st.p("approved", a.name, "scoring-criteria.md"))
    chk["criteria_changed"] = hashlib.sha256(files["scoring-criteria.md"]).hexdigest() != old_crit
    if not chk["no_unapproved_widening"]:
        st.log(a.name, event="update_refused", reason="widening", widened=chk["widened_capabilities"],
               by=a.by or "specialist")
        raise Fail("REFUSED: update widens tools/permissions/MCP: %s (needs Leader flag --leader-widen); "
                   "approved version v%s unchanged" % (chk["widened_capabilities"], e["version"]), EXIT["widening"])
    d = st.p("proposed", a.name)
    st.copy_files(files, d)
    prop = {"kind": "update", "id": "upd-v%d-%s" % (e["version"], now().replace(":", "")), "name": a.name,
            "base_version": e["version"], "sources": sources, "reason": a.reason or "",
            "proposed_by": a.by or "specialist (self)", "created": now(), "builder_check": chk,
            "status": "proposed"}
    write_json(os.path.join(d, "proposal.json"), prop)
    st.log(a.name, event="proposed", kind="update", base_version=e["version"], sources=sources,
           reason=prop["reason"], builder_check=chk, by=prop["proposed_by"])
    print("UPDATE PROPOSED for %s (base v%s, check passed=%s, criteria_changed=%s); approved version untouched"
          % (a.name, e["version"], chk["passed"], chk["criteria_changed"]))
    return 0


def _load_prop(st, name):
    pp = st.p("proposed", name, "proposal.json")
    if not os.path.isfile(pp):
        raise Fail("no pending proposal for %s" % name, EXIT["missing"])
    return json.load(open(pp, encoding="utf-8")), pp


def cmd_approve(st, a):
    require_leader(a)
    check_name(a.name)
    prop, _ = _load_prop(st, a.name)
    chk = prop["builder_check"]
    if a.leader_widen is False and not chk["no_unapproved_widening"]:
        raise Fail("widening not allowed", EXIT["widening"])
    if not chk["passed"]:
        raise Fail("Builder check did not pass; cannot approve: %s" % json.dumps(chk), EXIT["check_failed"])
    unverified = [s for s in prop.get("sources", []) if "NEED_CONFIRM" in s.upper()]
    if unverified and not getattr(a, "allow_unverified", False):
        raise Fail("sources tagged NEED_CONFIRM (not verified): %s; verify them or pass --allow-unverified"
                   % "; ".join(unverified), EXIT["check_failed"])
    if unverified:
        print("WARNING: approving with unverified sources (--allow-unverified): %s" % "; ".join(unverified),
              file=sys.stderr)
    cat = st.load()
    e = st.entry(cat, a.name)
    files = st.read_dir(st.p("proposed", a.name))
    if prop["kind"] == "update":
        if not e or e["status"] != "approved" or e["version"] != prop["base_version"]:
            raise Fail("base version changed; re-propose against current approved")
        require_files(st, e)
        st.save_version(a.name, e["version"])  # keep old version
        newv = e["version"] + 1
    else:
        if prop["kind"] == "replace":
            stale = (not e or e["version"] != prop["base_version"] or e["status"] != prop["prior_status"]
                     or (prop["prior_status"] == "approved" and not st.broken(e)))
            if stale:
                raise Fail("specialist changed since this proposal; reject it and propose again")
            e["scope"] = prop["scope"]
            e["expertise"] = prop["expertise"] or e.get("expertise", [])
            e.pop("deprecated_reason", None)
        st.preserve_current(a.name, e)
        newv = st.next_version(a.name, e)
    st.copy_files(files, st.p("approved", a.name))
    e["status"], e["version"], e["updated"] = "approved", newv, now()
    e["approved_by"] = a.by
    e["capabilities"] = sorted(capability_set(files["AGENT.md"]))
    st.save(cat)
    st.save_version(a.name, newv)
    prop.update(status="approved", approved_by=a.by, approved_at=now(), result_version=newv)
    write_json(st.p("proposed", a.name, "proposal.json"), prop)
    st.close_proposal(a.name, "proposals", prop["id"])
    st.log(a.name, event="approved", kind=prop["kind"], approver=a.by, new_version=newv,
           sources=prop["sources"], reason=prop["reason"], builder_check=chk,
           allow_unverified=bool(unverified))
    print("APPROVED %s -> v%d by %s" % (a.name, newv, a.by))
    return 0


def cmd_reject(st, a):
    require_leader(a)
    check_name(a.name)
    if os.path.isdir(st.p("proposed", a.name)) and not pending(st, a.name):  # draft never registered
        dest = st.close_proposal(a.name, "rejected",
                                 "orphan-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
        st.log(a.name, event="rejected", kind="orphan-draft", approver=a.by, reason=a.reason or "")
        print("REJECTED unregistered draft %s (moved to %s); catalog unchanged" % (a.name, dest))
        return 0
    prop, pp = _load_prop(st, a.name)
    prop.update(status="rejected", rejected_by=a.by, rejected_at=now(), reject_reason=a.reason or "")
    write_json(pp, prop)
    cat = st.load()
    e = st.entry(cat, a.name)
    if prop["kind"] == "new":
        e["status"] = "rejected"
        e["updated"] = now()
        st.save(cat)
    # update rejected: approved version stays untouched
    st.close_proposal(a.name, "rejected", prop["id"])
    st.log(a.name, event="rejected", kind=prop["kind"], approver=a.by, reason=a.reason or "")
    keep = "" if prop["kind"] == "new" else " (%s v%s unchanged)" % (e["status"], e["version"])
    print("REJECTED %s%s" % (a.name, keep))
    return 0


def cmd_deprecate(st, a):
    require_leader(a)
    cat = st.load()
    e = st.entry(cat, a.name)
    if not e or e["status"] != "approved":
        raise Fail("no approved specialist %s" % a.name, EXIT["missing"])
    e["status"], e["deprecated_reason"], e["updated"] = "deprecated", a.reason or "", now()
    st.save(cat)
    st.log(a.name, event="deprecated", approver=a.by, reason=a.reason or "")
    print("DEPRECATED %s: %s" % (a.name, a.reason))
    return 0


def cmd_version_save(st, a):
    e = st.entry(st.load(), a.name)
    if not e or e["version"] < 1:
        raise Fail("no approved specialist %s" % a.name, EXIT["missing"])
    require_files(st, e)
    print("SAVED %s" % st.save_version(a.name, e["version"]))
    return 0


def cmd_restore(st, a):
    require_leader(a)
    cat = st.load()
    e = st.entry(cat, a.name)
    if not e or e["version"] < 1:
        raise Fail("no specialist %s" % a.name, EXIT["missing"])
    src = st.p("versions", a.name, "v%d" % a.version)
    if a.version not in st.saved_versions(a.name):
        raise Fail("version v%d not found (or incomplete) for %s" % (a.version, a.name), EXIT["missing"])
    st.preserve_current(a.name, e)  # current kept, also when partly lost or edited
    newv = st.next_version(a.name, e)
    st.copy_files(st.read_dir(src), st.p("approved", a.name))
    e["status"], e["version"], e["updated"] = "approved", newv, now()
    e["restored_from"] = a.version
    e["capabilities"] = sorted(capability_set(open(os.path.join(src, "AGENT.md"), "rb").read()))
    e.pop("deprecated_reason", None)
    st.save(cat)
    st.save_version(a.name, newv)
    st.log(a.name, event="restored", from_version=a.version, new_version=newv, approver=a.by)
    print("RESTORED %s content of v%d as v%d" % (a.name, a.version, newv))
    return 0


def cmd_lock(st, a):
    check_name(a.name)
    e = st.entry(st.load(), a.name)
    if not e or e["status"] != "approved":
        raise Fail("no approved specialist %s" % a.name, EXIT["missing"])
    if e.get("scope") != a.target:
        raise Fail("scope mismatch: %s has scope %s, cannot be locked for a %s evaluation"
                   % (a.name, e.get("scope") or "(none)", a.target))
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", a.eval_id):
        raise Fail("invalid eval id")
    require_files(st, e)
    d = st.p("evaluations", a.eval_id, a.name)
    if os.path.isdir(d):
        raise Fail("evaluation %s already locked for %s" % (a.eval_id, a.name))
    src = st.p("approved", a.name, "scoring-criteria.md")
    atomic_write(os.path.join(d, "scoring-criteria.md"), open(src, "rb").read())
    write_json(os.path.join(d, "lock.json"), {"eval_id": a.eval_id, "name": a.name, "scope": e["scope"],
                                               "version": e["version"], "sha256": sha(src), "locked_at": now()})
    print("LOCKED criteria of %s v%s (scope %s) for evaluation %s" % (a.name, e["version"], e["scope"], a.eval_id))
    return 0


def cmd_get_criteria(st, a):
    d = st.p("evaluations", a.eval_id, a.name)
    if not os.path.isdir(d):
        raise Fail("no lock for %s/%s" % (a.eval_id, a.name), EXIT["missing"])
    lock = json.load(open(os.path.join(d, "lock.json")))
    sys.stderr.write("criteria version v%s sha256 %s (locked)\n" % (lock["version"], lock["sha256"][:12]))
    sys.stdout.write(open(os.path.join(d, "scoring-criteria.md"), encoding="utf-8").read())
    return 0


def cmd_status(st, a):
    cat = st.load()
    rows = [e for e in cat["specialists"] if not a.name or e["name"] == a.name]
    if a.name and not rows:
        raise Fail("unknown specialist %s" % a.name, EXIT["missing"])
    bad = False
    for e in rows:
        pend = os.path.isdir(st.p("proposed", e["name"]))
        lost = st.broken(e)
        bad = bad or bool(lost)
        print("%s scope=%s status=%s version=%s pending_proposal=%s expertise=%s%s" %
              (e["name"], e.get("scope", "(none)"), e["status"], e["version"], pend,
               " | ".join(e.get("expertise", [])),
               " BROKEN files_missing=%s" % ",".join(lost) if lost else ""))
    if not rows:
        print("(no specialists)")
    return EXIT["broken"] if bad else 0


def build_parser():
    ap = argparse.ArgumentParser(prog="specialist_ctl.py", description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)))
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *flags):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        for f in flags:
            f(p)
        return p

    pos = lambda n: (lambda p: p.add_argument(n))
    opt = lambda *n, **k: (lambda p: p.add_argument(*n, **k))
    leader = [opt("--as", dest="as_role"), opt("--by")]
    draft = [opt("--from-dir", required=True), opt("--sources", help="';'-separated URL+date list"),
             opt("--reason"), opt("--by"), opt("--leader-widen", action="store_true")]
    add("search", cmd_search, pos("query"), opt("--all", action="store_true"))
    scope = opt("--scope", required=True, choices=SCOPES)
    add("check-fit", cmd_check_fit, pos("expertise"), scope)
    domain = opt("--expertise", action="append", help="one domain phrase; repeat the flag for more")
    add("propose", cmd_propose, pos("name"), scope, domain, *draft)
    add("register", cmd_register, pos("name"), scope, domain,
        opt("--sources", help="';'-separated URL+date list"), opt("--reason"), opt("--by"),
        opt("--leader-widen", action="store_true"))
    add("update-proposal", cmd_update_proposal, pos("name"), *draft)
    add("approve", cmd_approve, pos("name"), *leader, opt("--leader-widen", action="store_true", default=None),
        opt("--allow-unverified", action="store_true"))
    add("reject", cmd_reject, pos("name"), *leader, opt("--reason"))
    add("deprecate", cmd_deprecate, pos("name"), *leader, opt("--reason"))
    add("version-save", cmd_version_save, pos("name"))
    add("restore", cmd_restore, pos("name"), opt("--version", type=int, required=True), *leader)
    add("lock-criteria", cmd_lock, pos("eval_id"), pos("name"), opt("--target", required=True, choices=SCOPES))
    add("get-criteria", cmd_get_criteria, pos("eval_id"), pos("name"))
    add("status", cmd_status, opt("name", nargs="?"))
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        return a.fn(Store(a.root), a)
    except Fail as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return e.code
    except (OSError, ValueError, KeyError) as e:
        print("ERROR: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return EXIT["error"]


if __name__ == "__main__":
    sys.exit(main())
