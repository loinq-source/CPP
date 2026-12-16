#!/usr/bin/env python3
"""MCP broker: which MCP servers each teammate may use, decided by the teammate's ROLE.

The mcp-curator (a teammate) researches and proposes; the Lead approves; the user connects (the team never installs anything);
a hook (.claude/hooks/guard_mcp.py) blocks any MCP call that is not granted AND not allowed for the caller's role.

Role rule (config/mcp-catalog.json): a server fits a role only if EVERY domain of the server is in the role's `allow` list and NONE is in
its `deny` list; domains in `never` fit nobody. So the frontend never gets a database server and the backend never gets a design server.

Commands:
  roles                               each role with its allowed / denied domains
  catalog [--agent A]                 known servers (with the roles that fit each); --agent keeps only those that fit A
  recommend --agent A --need TEXT     servers that fit A and match the need, plus the ones left out and why
  candidate --id I --name N --domains d1,d2 --summary S --source URL (--command C | --url U) [--secrets K1,K2] [--license L] [--evidence PATH]
                                      add a researched server found outside the catalog (status candidate; never a secret VALUE)
  propose --agent A --server I --why W   curator asks for a grant; refused at once when the role does not fit
  approve --agent A --server I           Lead only: grants it (the role is checked again)
  reject  --agent A --server I --why W   Lead only
  revoke  --agent A --server I           Lead only
  connect --server I                     print the steps the USER runs to connect an approved server (nothing is executed here)
  connected --server I                   Lead only: the user confirmed it is connected
  merge-config FILE                      add the CONNECTED servers to the session's MCP config FILE (run-team.sh does it at start; never replaces `chat`)
  status | report                        grants and proposals
State: <chat dir>/mcp-grants.json (+ mcp-grants.log.jsonl); never mcp.json, which holds the session's own server config. Standard library only. Exit 0 ok, 1 refused, 2 bad usage."""
import argparse
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
import chat  # noqa: E402  (its file lock and chat directory)

ID_RE = re.compile(r"[a-z][a-z0-9-]{1,40}")
ENV_RE = re.compile(r"[A-Z][A-Z0-9_]{2,60}")
URL_RE = re.compile(r"https?://[^\s\"'<>]+")
SECRET_LIKE = re.compile(r"(?i)(-----BEGIN|\bsk-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{16,}|\bAKIA[0-9A-Z]{16}|"
                         r"\b(password|passwd|secret|token|api[_-]?key)\b\s*[:=]\s*\S{4,}|://[^/\s:@]+:[^/\s@]+@|\b[A-Fa-f0-9]{40,}\b)")
LIVE = ("approved", "connected")


def catalog(root: Path = ROOT) -> dict:
    d = json.loads((root / "config" / "mcp-catalog.json").read_text(encoding="utf-8"))
    return d


def norm_server(s: str) -> str:
    """Claude Code writes a server name into the tool name; compare names in one form."""
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def box(b: Path | None = None) -> Path:
    return b or chat.box()


def _load(b: Path) -> dict:
    try:
        d = json.loads((b / "mcp-grants.json").read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return {"candidates": d.get("candidates") or {}, "grants": d.get("grants") or []}
    except (OSError, ValueError):
        pass
    return {"candidates": {}, "grants": []}


def _save(b: Path, st: dict) -> None:
    b.mkdir(parents=True, exist_ok=True)
    tmp = b / "mcp-grants.json.tmp"
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(b / "mcp-grants.json")


def _log(b: Path, **ev) -> None:
    with (b / "mcp-grants.log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": int(time.time()), **ev}, ensure_ascii=False) + "\n")


def servers(b: Path | None = None, root: Path = ROOT) -> dict:
    """id -> entry: the catalog plus candidates researched during this run (the catalog wins on a clash)."""
    out = {s["id"]: s for s in catalog(root)["servers"]}
    for k, v in _load(box(b))["candidates"].items():
        out.setdefault(k, v)
    return out


def role_fit(role: str, entry: dict, root: Path = ROOT) -> tuple[bool, str]:
    """Pure rule: may a teammate with this role use this server? Returns (ok, reason)."""
    cat = catalog(root)
    pol = cat["roles"].get(role)
    if pol is None:
        return False, f"'{role}' is not a known role"
    doms = entry.get("domains") or []
    if not doms:
        return False, "the server declares no domain"
    unknown = [d for d in doms if d not in cat["domains"]]
    if unknown:
        return False, f"unknown domain {unknown[0]}"
    for d in doms:
        if d in cat["never"]:
            return False, f"domain '{d}' is never given to anyone"
        if d in pol["deny"]:
            return False, f"domain '{d}' belongs to another role, denied for {role}"
        if d not in pol["allow"]:
            return False, f"domain '{d}' is outside what {role} does"
    only = entry.get("only_roles")
    if only and role not in only:
        return False, f"the server is limited to {', '.join(only)}"
    return True, "fits the role"


def roles_that_fit(entry: dict, root: Path = ROOT) -> list[str]:
    return [r for r in catalog(root)["roles"] if role_fit(r, entry, root)[0]]


STOP = {"and", "the", "for", "with", "need", "needs", "use", "that", "this", "from", "into", "are", "can", "get", "has", "have", "its", "our",
        "your", "not", "but", "also", "check", "see", "look", "make", "all", "any", "one", "who", "what", "when", "how", "want", "like"}


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2 and w not in STOP}


def recommend(agent: str, need: str, b: Path | None = None, root: Path = ROOT) -> dict:
    want = _words(need)
    fits, left_out = [], []
    for sid, e in servers(b, root).items():
        ok, why = role_fit(agent, e, root)
        hay = _words(" ".join([e.get("name", ""), e.get("summary", ""), " ".join(e.get("tags", [])), " ".join(e.get("domains", []))]))
        score = len(want & hay)
        if not score:
            continue
        item = {"id": sid, "name": e.get("name"), "summary": e.get("summary"), "domains": e.get("domains"), "status": e.get("status", "candidate"), "score": score}
        (fits if ok else left_out).append(item if ok else {**item, "why_not": why})
    fits.sort(key=lambda x: -x["score"])
    return {"agent": agent, "need": need, "fits": fits, "left_out": left_out}


def add_candidate(entry: dict, b: Path | None = None, root: Path = ROOT) -> dict:
    b = box(b)
    cat = catalog(root)
    sid = str(entry.get("id", ""))
    if not ID_RE.fullmatch(sid):
        raise ValueError("id must be lowercase letters, digits and dashes (2-41 characters)")
    if sid in {s["id"] for s in cat["servers"]}:
        raise ValueError(f"'{sid}' is already in the catalog")
    doms = [d for d in entry.get("domains", []) if d]
    if not doms or any(d not in cat["domains"] for d in doms):
        raise ValueError("domains must be a non-empty subset of: " + ", ".join(cat["domains"]))
    if any(d in cat["never"] for d in doms):
        raise ValueError("a server in a never-domain cannot be a candidate: " + ", ".join(d for d in doms if d in cat["never"]))
    src = str(entry.get("source", ""))
    if not URL_RE.fullmatch(src) or not src.startswith("https://"):
        raise ValueError("source must be the https URL of the official project or docs")
    cmd, url = str(entry.get("command") or ""), str(entry.get("url") or "")
    if bool(cmd) == bool(url):
        raise ValueError("give exactly one of --command (stdio) or --url (http)")
    if url and not URL_RE.fullmatch(url):
        raise ValueError("url must be http(s)")
    secrets = [s for s in entry.get("secrets", []) if s]
    if any(not ENV_RE.fullmatch(s) for s in secrets):
        raise ValueError("secrets lists NAMES of environment variables (like GITHUB_TOKEN), never values")
    blob = json.dumps({k: v for k, v in entry.items() if k != "secrets"}, ensure_ascii=False)
    if SECRET_LIKE.search(blob):
        raise ValueError("the entry looks like it contains a secret value; never write values")
    ev = str(entry.get("evidence") or "")
    if ev and (".." in ev.replace("\\", "/").split("/") or not ev.replace("\\", "/").startswith("results/")):
        raise ValueError("evidence must be a file under results/")
    rec = {"id": sid, "name": str(entry.get("name") or sid)[:80], "summary": str(entry.get("summary") or "")[:300],
           "tags": [t for t in entry.get("tags", []) if t][:12], "domains": doms,
           "transport": "stdio" if cmd else "http", "secrets": secrets, "source": src,
           "license": str(entry.get("license") or "unknown")[:40], "evidence": ev, "status": "candidate"}
    rec["command" if cmd else "url"] = cmd or url
    from_chat = _load(b)
    from_chat["candidates"][sid] = rec
    _save(b, from_chat)
    _log(b, ev="candidate", server=sid, domains=doms)
    return rec


def _find(st: dict, agent: str, server: str) -> dict | None:
    return next((g for g in st["grants"] if g["agent"] == agent and g["server"] == server), None)


def propose(agent: str, server: str, why: str, b: Path | None = None, root: Path = ROOT) -> dict:
    b = box(b)
    e = servers(b, root).get(server)
    if not e:
        raise ValueError(f"unknown server '{server}': add it with `candidate` first")
    ok, reason = role_fit(agent, e, root)
    if not ok:
        raise PermissionError(f"refused: {server} does not fit {agent} ({reason})")
    if not why.strip():
        raise ValueError("say why the teammate needs it")
    with chat.locked(b):
        st = _load(b)
        g = _find(st, agent, server)
        if g and g["status"] in LIVE + ("pending",):
            return g
        g = {"agent": agent, "server": server, "status": "pending", "why": why.strip()[:300], "t": int(time.time())}
        st["grants"] = [x for x in st["grants"] if not (x["agent"] == agent and x["server"] == server)] + [g]
        _save(b, st)
        _log(b, ev="propose", agent=agent, server=server)
    return g


def _set(agent: str, server: str, status: str, note: str, b: Path, root: Path, need=("pending", "approved", "connected", "rejected")) -> dict:
    with chat.locked(b):
        st = _load(b)
        g = _find(st, agent, server)
        if not g or g["status"] not in need:
            raise LookupError(f"no {'/'.join(need)} request for {agent} / {server}")
        if status == "approved":
            e = servers(b, root).get(server)
            ok, reason = role_fit(agent, e or {}, root)
            if not ok:
                raise PermissionError(f"refused: {server} does not fit {agent} ({reason})")
        g.update(status=status, note=note[:200], t=int(time.time()))
        _save(b, st)
        _log(b, ev=status, agent=agent, server=server)
    return g


def approve(agent, server, b=None, root=ROOT):
    return _set(agent, server, "approved", "approved by the Lead", box(b), root, need=("pending",))


def reject(agent, server, why, b=None, root=ROOT):
    return _set(agent, server, "rejected", why or "rejected by the Lead", box(b), root, need=("pending",))


def revoke(agent, server, b=None, root=ROOT):
    return _set(agent, server, "revoked", "revoked by the Lead", box(b), root, need=("approved", "connected"))


def mark_connected(server: str, b: Path | None = None) -> list[str]:
    b = box(b)
    done = []
    with chat.locked(b):
        st = _load(b)
        for g in st["grants"]:
            if g["server"] == server and g["status"] == "approved":
                g["status"] = "connected"
                done.append(g["agent"])
        if done:
            _save(b, st)
            _log(b, ev="connected", server=server, agents=done)
    return done


def is_granted(agent: str, server: str, b: Path | None = None, root: Path = ROOT) -> tuple[bool, str]:
    """The check the hook runs on every MCP call of a teammate: granted by the Lead AND the role still fits."""
    b = box(b)
    want = norm_server(server)
    for sid, e in servers(b, root).items():
        if norm_server(sid) == want:
            ok, why = role_fit(agent, e, root)
            if not ok:
                return False, f"the '{sid}' MCP does not belong to the role {agent} ({why})"
            g = next((x for x in _load(b)["grants"] if x["agent"] == agent and norm_server(x["server"]) == want and x["status"] in LIVE), None)
            return (True, "granted") if g else (False, f"the Lead has not approved '{sid}' for {agent}")
    return False, f"'{server}' is not a known MCP server (ask the mcp-curator to research it)"


def connect_steps(server: str, b: Path | None = None, root: Path = ROOT) -> list[str]:
    e = servers(b, root).get(server)
    if not e:
        raise ValueError(f"unknown server '{server}'")
    steps = [f"Server: {e['name']} ({e['id']}), source {e['source']}, status {e.get('status', 'candidate')}",
             "Check the source above yourself and pin a version before you connect (the team does not install anything)."]
    for k in e.get("secrets", []):
        steps.append(f"Create the credential yourself with the fewest rights and set the environment variable {k} on your computer. Never paste its value into the chat.")
    if e.get("command"):
        steps.append(f"claude mcp add {e['id']} -- {e['command']}")
    else:
        steps.append(f"claude mcp add --transport http {e['id']} {e['url']}")
    steps.append("Tell the Lead it is connected; the Lead then runs `connected`. Only the teammates granted this server can use it.")
    return steps


def session_servers(b: Path | None = None, root: Path = ROOT) -> dict:
    """name -> MCP config of every server the Lead approved and the user connected. Credentials appear only as ${NAME} references."""
    b = box(b)
    live = {g["server"] for g in _load(b)["grants"] if g["status"] == "connected"}
    out = {}
    for sid, e in servers(b, root).items():
        if sid not in live or not any(role_fit(g["agent"], e, root)[0] for g in _load(b)["grants"] if g["server"] == sid and g["status"] == "connected"):
            continue
        if e.get("command"):
            parts = shlex.split(e["command"])
            cfg = {"command": parts[0], "args": parts[1:]}
            env = {k: str(v) for k, v in (e.get("env") or {}).items() if isinstance(k, str) and isinstance(v, (str, int))}   # fixed switches from the catalog (never secrets)
            env.update({k: "${" + k + "}" for k in e.get("secrets", [])})
            if env:
                cfg["env"] = env
        else:
            cfg = {"type": "http", "url": e["url"]}
            if e.get("secrets"):
                cfg["headers"] = {"Authorization": "Bearer ${" + e["secrets"][0] + "}"}
        out[sid] = cfg
    return out


def merge_config(path: Path, b: Path | None = None, root: Path = ROOT) -> list[str]:
    """Add the connected servers to the session config file; the team's own `chat` server and any other entry already there are kept."""
    cur = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    cur.setdefault("mcpServers", {})
    added = [k for k in session_servers(b, root) if k not in cur["mcpServers"]]
    for k, v in session_servers(b, root).items():
        cur["mcpServers"].setdefault(k, v)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(cur, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return added


def ui_state(b: Path | None = None, started: set | None = None, off: list | None = None, root: Path = ROOT) -> list[dict]:
    """What the web page shows: every server that fits at least one role, connected or not. `started` = servers the running session
    loaded at its start; `off` = servers the user switched off (config.json mcp_off)."""
    b = box(b)
    grants = _load(b)["grants"]
    out = []
    for sid, e in servers(b, root).items():
        fit = roles_that_fit(e, root)
        if not fit:
            continue
        conn = any(g["server"] == sid and g["status"] == "connected" for g in grants)
        out.append({"id": sid, "name": e.get("name", sid), "summary": e.get("summary", ""), "domains": e.get("domains", []), "roles": fit,
                    "transport": e.get("transport", "stdio"), "secrets": e.get("secrets", []), "source": e.get("source", ""),
                    "status": "connected" if conn else "available", "enabled": sid not in (off or []),
                    "loaded": sid in (started or ()), "vetted": e.get("status") == "vetted", "verify": e.get("verify", [])})
    return out


def ui_connect(server: str, b: Path | None = None, root: Path = ROOT) -> list[str]:
    """The user pressed Connect on the page: grant the server to every role it fits (and only those) and add it to the session's MCP config
    (the running Claude Code session loads it at its next start). The user's click is the approval; credentials are never asked here."""
    b = box(b)
    e = servers(b, root).get(server)
    if not e:
        raise ValueError(f"unknown server '{server}'")
    fit = roles_that_fit(e, root)
    if not fit:
        raise PermissionError(f"refused: {server} fits no role")
    with chat.locked(b):
        st = _load(b)
        st["grants"] = [g for g in st["grants"] if g["server"] != server] + [
            {"agent": r, "server": server, "status": "connected", "why": "connected by the user on the page", "by": "user", "t": int(time.time())} for r in fit]
        _save(b, st)
        _log(b, ev="ui-connect", server=server, agents=fit)
    cfg = b / "mcp.json"
    if cfg.is_file():
        merge_config(cfg, b, root)
    return fit


def ui_disconnect(server: str, b: Path | None = None) -> int:
    """The user pressed Disconnect: every grant of the server is revoked (calls are blocked at once) and it leaves the session's MCP config
    (the running session drops it at its next start). The team's own `chat` server is never touched."""
    b = box(b)
    if norm_server(server) == "chat":
        raise PermissionError("the team's own server cannot be disconnected")
    n = 0
    with chat.locked(b):
        st = _load(b)
        for g in st["grants"]:
            if g["server"] == server and g["status"] in LIVE + ("pending",):
                g["status"], g["note"], g["t"] = "revoked", "disconnected by the user on the page", int(time.time())
                n += 1
        _save(b, st)
        _log(b, ev="ui-disconnect", server=server, revoked=n)
    cfg = b / "mcp.json"
    if cfg.is_file():
        d = json.loads(cfg.read_text(encoding="utf-8"))
        if server in (d.get("mcpServers") or {}) and norm_server(server) != "chat":
            del d["mcpServers"][server]
            tmp = cfg.with_name("mcp.json.tmp")
            tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            tmp.replace(cfg)
    return n


def status(b: Path | None = None) -> dict:
    st = _load(box(b))
    return {"grants": st["grants"], "candidates": sorted(st["candidates"])}


def report(b: Path | None = None) -> str:
    st = _load(box(b))
    lines = ["| teammate | MCP server | status | why |", "|---|---|---|---|"]
    lines += [f"| {g['agent']} | {g['server']} | {g['status']} | {g.get('why', '')} |" for g in st["grants"]] or ["| - | - | - | - |"]
    return "\n".join(lines)


def _split(v: str | None) -> list[str]:
    return [x.strip() for x in (v or "").split(",") if x.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="MCP broker (see the module docstring)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("roles")
    sub.add_parser("status")
    sub.add_parser("report")
    c = sub.add_parser("catalog")
    c.add_argument("--agent")
    r = sub.add_parser("recommend")
    r.add_argument("--agent", required=True)
    r.add_argument("--need", required=True)
    n = sub.add_parser("candidate")
    for k in ("id", "name", "summary", "source"):
        n.add_argument(f"--{k}", required=True)
    n.add_argument("--domains", required=True)
    n.add_argument("--command")
    n.add_argument("--url")
    n.add_argument("--secrets")
    n.add_argument("--license")
    n.add_argument("--evidence")
    n.add_argument("--tags")
    for name in ("propose", "approve", "reject", "revoke"):
        p = sub.add_parser(name)
        p.add_argument("--agent", required=True)
        p.add_argument("--server", required=True)
        if name in ("propose", "reject"):
            p.add_argument("--why", required=name == "propose", default="")
    for name in ("connect", "connected"):
        sub.add_parser(name).add_argument("--server", required=True)
    sub.add_parser("merge-config").add_argument("file")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "roles":
            cat = catalog()
            out = {r: {"allow": p["allow"], "deny": p["deny"]} for r, p in cat["roles"].items()}
        elif a.cmd == "catalog":
            out = []
            for sid, e in servers().items():
                if a.agent and not role_fit(a.agent, e)[0]:
                    continue
                out.append({"id": sid, "name": e.get("name"), "domains": e.get("domains"), "fits_roles": roles_that_fit(e), "status": e.get("status", "candidate")})
        elif a.cmd == "recommend":
            out = recommend(a.agent, a.need)
        elif a.cmd == "candidate":
            out = add_candidate({"id": a.id, "name": a.name, "summary": a.summary, "source": a.source, "domains": _split(a.domains),
                                 "command": a.command, "url": a.url, "secrets": _split(a.secrets), "license": a.license,
                                 "evidence": a.evidence, "tags": _split(a.tags)})
        elif a.cmd == "propose":
            out = propose(a.agent, a.server, a.why)
        elif a.cmd == "approve":
            out = approve(a.agent, a.server)
        elif a.cmd == "reject":
            out = reject(a.agent, a.server, a.why)
        elif a.cmd == "revoke":
            out = revoke(a.agent, a.server)
        elif a.cmd == "connect":
            print("\n".join(connect_steps(a.server)))
            return 0
        elif a.cmd == "merge-config":
            out = {"added": merge_config(Path(a.file))}
        elif a.cmd == "connected":
            out = {"connected_for": mark_connected(a.server)}
        elif a.cmd == "report":
            print(report())
            return 0
        else:
            out = status()
    except (ValueError, PermissionError, LookupError) as e:
        print(json.dumps({"refused": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
