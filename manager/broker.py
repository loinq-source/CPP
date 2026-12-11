"""Delete broker (R06 §16.2): classify P0/P1/P2, approve through trusted channels, re-verify, quarantine, audit.

SECURITY MODEL / LIMITS
- This module is the TRUSTED side. It must run outside the Agents' sandbox with its state_dir
  (provenance, audit, quarantine, tokens) NOT writable by Agents. The broker refuses a state_dir
  inside the workspace. It cannot stop an Agent from calling rm directly; that needs the OS sandbox
  (P0 PoC) - hooks only add a second layer.
- Nothing is ever hard-deleted here: "delete" = move into the job quarantine (restorable).
- P0 file contents are never read (names/metadata only).
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import subprocess
import time
from pathlib import Path

from .security import is_secret_name, validate_workspace
from .utils import ManagerError, atomic_write_json, new_txid, now_iso, read_json, sha256_file

P0, P1, P2 = "P0", "P1", "P2"
_RANK = {P2: 0, P1: 1, P0: 2}
SENSITIVE_PARTS = {".ssh", ".aws", ".kube", ".gnupg", ".config", "keychains"}
MAX_FILES = 200
MAX_BYTES = 100 * 1024 * 1024
TTL_SECONDS = 600
GLOB_CHARS = set("*?[]{}")


class BrokerError(ManagerError):
    pass


def _real(p) -> Path:
    return Path(os.path.realpath(p))


def default_git_state(path: Path, ws: Path) -> str | None:
    """'tracked' | 'modified' | 'untracked' | 'no-git' | None (unknown => fail closed)."""
    try:
        top = subprocess.run(["git", "-C", str(ws), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=20)
        if top.returncode != 0:
            return "no-git"
        rel = os.path.relpath(path, ws)
        tr = subprocess.run(["git", "-C", str(ws), "ls-files", "--error-unmatch", "--", rel],
                            capture_output=True, text=True, timeout=20)
        if tr.returncode == 0:
            st = subprocess.run(["git", "-C", str(ws), "status", "--porcelain", "--", rel],
                                capture_output=True, text=True, timeout=20)
            return "modified" if st.stdout.strip() else "tracked"
        return "untracked"
    except (OSError, subprocess.SubprocessError):
        return None


class Broker:
    def __init__(self, workspace, home, state_dir, *, git_state=None, clock=time.time):
        self.home = Path(home)
        self.ws = validate_workspace(workspace, home)
        self.state = Path(state_dir)
        self.state.mkdir(parents=True, exist_ok=True)
        if self.ws in _real(self.state).parents or _real(self.state) == self.ws:
            raise BrokerError("STATE_IN_WORKSPACE", "broker state must be outside the agent-writable workspace")
        self.audit_file = self.state / "audit.jsonl"
        self.prov_file = self.state / "provenance.json"
        self.quarantine = self.state / "quarantine"
        self._git = git_state or (lambda p: default_git_state(p, self.ws))
        self.clock = clock
        # Capability tokens: delivered ONLY to the trusted approval channels, never to Agents.
        self.user_token = secrets.token_hex(16)
        self.lead_token = secrets.token_hex(16)
        self._reqs: dict[str, dict] = {}

    # ---------------------------------------------------------------- provenance (trusted writer)
    def record_provenance(self, path, regenerable: bool = True, job_id: str = "job") -> None:
        p = _real(path)
        if self.ws not in p.parents or not p.is_file():
            raise BrokerError("PROVENANCE_BAD", "only existing files inside the workspace can be recorded")
        prov = read_json(self.prov_file, {})
        prov[p.relative_to(self.ws).as_posix()] = {"sha256": sha256_file(p), "regenerable": regenerable,
                                                   "job_id": job_id, "recorded_at": now_iso()}
        atomic_write_json(self.prov_file, prov)

    # ---------------------------------------------------------------- classification
    def _classify_file(self, p: Path, prov: dict) -> tuple[str, str]:
        name = p.name
        if is_secret_name(name):
            return P0, "secret-like file"
        if any(part in SENSITIVE_PARTS for part in p.parts):
            return P0, "credential directory"
        if p.is_symlink():
            tgt = _real(p)
            if tgt != self.ws and self.ws not in tgt.parents:
                return P0, "symlink escapes workspace"
            return P1, "symlink (ambiguous)"
        rel = p.relative_to(self.ws).as_posix()
        entry = prov.get(rel)
        if not entry or not entry.get("regenerable"):
            return P1, "no provenance as regenerable temp artifact"
        if sha256_file(p) != entry["sha256"]:
            return P1, "modified after generation"
        st = self._git(p)
        if st not in ("untracked", "no-git"):
            return P1, f"git state: {st or 'unknown'}"
        return P2, "verified regenerable temp artifact"

    def _scan(self, target: Path, prov: dict) -> list[dict]:
        items = []

        def add(p: Path, level, reason):
            try:
                s = os.lstat(p)
                ino, dev, size = s.st_ino, s.st_dev, s.st_size
            except OSError:
                ino = dev = size = None
            sha = None
            if level != P0 and p.is_file() and not p.is_symlink():
                sha = sha256_file(p)
            items.append({"rel": p.relative_to(self.ws).as_posix(), "level": level, "reason": reason,
                          "ino": ino, "dev": dev, "size": size or 0, "sha": sha,
                          "git": self._git(p) if level != P0 and p.is_file() else None})

        if target.is_symlink() or target.is_file():
            add(target, *self._classify_file(target, prov))
            return items
        add(target, P2, "directory container (children decide the effective level)")
        count = 0
        for dp, dns, fns in os.walk(target, followlinks=False):
            dpp = Path(dp)
            for d in list(dns):
                if (dpp / d).is_symlink():
                    add(dpp / d, *self._classify_file(dpp / d, prov))
                    dns.remove(d)
                elif d in SENSITIVE_PARTS:
                    add(dpp / d, P0, "credential directory")
            for f in fns:
                count += 1
                if count > MAX_FILES:
                    return items
                add(dpp / f, *self._classify_file(dpp / f, prov))
        return items

    # ---------------------------------------------------------------- request / approve / execute
    def request(self, requester: str, paths: list, reason: str = "") -> dict:
        op = new_txid()
        prov = read_json(self.prov_file, {})
        all_items, tops = [], []
        for raw in paths:
            s = str(raw)
            if any(c in s for c in GLOB_CHARS):
                return self._reject(op, requester, "REFUSED_GLOB", "wildcards/globs are not accepted; list exact paths")
            p = Path(s)
            p = p if p.is_absolute() else self.ws / p
            lp = Path(os.path.abspath(p))  # not resolved yet: keep symlink identity
            rp = _real(lp.parent) / lp.name
            if rp != self.ws and self.ws not in rp.parents:
                self._audit({"op": op, "requester": requester, "result": "BLOCKED_P0",
                             "paths": ["<outside-workspace>"], "reason": "outside workspace"})
                return {"op_id": op, "status": "BLOCKED_P0", "effective_level": P0,
                        "items": [{"rel": "<outside-workspace>", "level": P0, "reason": "outside workspace"}]}
            if not (rp.exists() or rp.is_symlink()):
                return self._reject(op, requester, "NOT_FOUND", "path does not exist")
            tops.append(rp)
            all_items += self._scan(rp, prov)
        files = sum(1 for i in all_items if i["sha"] is not None or i["level"] == P0)
        total = sum(i["size"] for i in all_items)
        if len(all_items) > MAX_FILES or total > MAX_BYTES:
            return self._reject(op, requester, "REFUSED_LIMIT", f"batch too large (max {MAX_FILES} items / {MAX_BYTES} bytes)")
        eff = max((i["level"] for i in all_items), key=lambda l: _RANK[l])
        shown = [{"rel": ("<secret>" if i["level"] == P0 and is_secret_name(Path(i["rel"]).name) else i["rel"]),
                  "level": i["level"], "reason": i["reason"]} for i in all_items]
        digest = hashlib.sha256(json.dumps(
            [(i["rel"], i["level"], i["ino"], i["dev"], i["sha"], i["git"]) for i in all_items]).encode()).hexdigest()
        rec = {"op_id": op, "requester": requester, "reason": reason, "tops": [str(t) for t in tops],
               "items": all_items, "effective_level": eff, "digest": digest, "created": self.clock(),
               "expires": self.clock() + TTL_SECONDS, "approver": None, "executed": False}
        self._reqs[op] = rec
        status = "BLOCKED_P0" if eff == P0 else "PENDING"
        self._audit({"op": op, "requester": requester, "level": eff, "result": status,
                     "paths": [i["rel"] for i in shown], "reason": reason})
        return {"op_id": op, "status": status, "effective_level": eff, "items": shown,
                "preview": {"items": len(all_items), "bytes": total, "restore": "job quarantine", "digest": digest},
                "expires_at": rec["expires"]}

    def approve(self, op_id: str, actor: str, token: str) -> dict:
        rec = self._reqs.get(op_id)
        if not rec:
            raise BrokerError("UNKNOWN_OP", "unknown operation")
        if self.clock() > rec["expires"]:
            raise BrokerError("EXPIRED", "request expired")
        if rec["effective_level"] == P0:
            self._audit({"op": op_id, "result": "APPROVAL_DENIED", "reason": "P0 is never approvable", "actor": actor})
            raise BrokerError("P0_DENIED", "P0 cannot be approved by anyone in an Agent session")
        want = {"USER": self.user_token, "MAIN_SESSION": self.lead_token}.get(actor)
        if want is None or not secrets.compare_digest(str(token), want):
            self._audit({"op": op_id, "result": "APPROVAL_DENIED", "reason": "bad actor/token", "actor": str(actor)[:20]})
            raise BrokerError("BAD_APPROVAL", "approval rejected: invalid actor or token")
        if rec["effective_level"] == P1 and actor != "USER":
            self._audit({"op": op_id, "result": "APPROVAL_DENIED", "reason": "P1 needs USER", "actor": actor})
            raise BrokerError("P1_NEEDS_USER", "important files can only be approved by the user")
        rec["approver"] = actor
        rec["approved_digest"] = rec["digest"]
        self._audit({"op": op_id, "result": "APPROVED", "approver": actor, "level": rec["effective_level"]})
        return {"op_id": op_id, "status": "APPROVED", "approver": actor}

    def execute(self, op_id: str) -> dict:
        rec = self._reqs.get(op_id)
        if not rec or not rec.get("approver") or rec["executed"]:
            raise BrokerError("NOT_APPROVED", "operation is not approved (or already executed)")
        if self.clock() > rec["expires"]:
            raise BrokerError("EXPIRED", "approval expired")
        prov = read_json(self.prov_file, {})
        fresh = []
        for t in rec["tops"]:
            tp = Path(t)
            if not (tp.exists() or tp.is_symlink()):
                return self._cancel(rec, "target disappeared")
            fresh += self._scan(tp, prov)
        digest = hashlib.sha256(json.dumps(
            [(i["rel"], i["level"], i["ino"], i["dev"], i["sha"], i["git"]) for i in fresh]).encode()).hexdigest()
        if digest != rec["approved_digest"]:
            return self._cancel(rec, "content, identity, symlink or git state changed after approval")
        moved, qroot = [], self.quarantine / op_id
        try:
            for t in rec["tops"]:
                tp = Path(t)
                dst = qroot / tp.relative_to(self.ws)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(tp), str(dst))
                moved.append({"from": str(tp), "to": str(dst)})
        except OSError as e:
            atomic_write_json(qroot / "restore.json", {"moved": moved})
            self._audit({"op": op_id, "result": "PARTIAL", "moved": [m["from"] for m in moved], "error": type(e).__name__})
            return {"op_id": op_id, "status": "PARTIAL", "moved": [Path(m["from"]).relative_to(self.ws).as_posix() for m in moved]}
        atomic_write_json(qroot / "restore.json", {"moved": moved})
        rec["executed"] = True
        self._audit({"op": op_id, "requester": rec["requester"], "approver": rec["approver"],
                     "level": rec["effective_level"], "result": "QUARANTINED", "restore_ref": f"quarantine/{op_id}",
                     "paths": [Path(m["from"]).relative_to(self.ws).as_posix() for m in moved]})
        return {"op_id": op_id, "status": "QUARANTINED", "restore_ref": f"quarantine/{op_id}"}

    def restore(self, op_id: str) -> dict:
        rf = self.quarantine / op_id / "restore.json"
        data = read_json(rf)
        if not data:
            raise BrokerError("NO_RESTORE", "no restore record")
        restored, conflicts = [], []
        for m in data["moved"]:
            src, dst = Path(m["to"]), Path(m["from"])
            if not (src.exists() or src.is_symlink()):
                continue
            if dst.exists() or dst.is_symlink():
                conflicts.append(dst.relative_to(self.ws).as_posix())
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            restored.append(dst.relative_to(self.ws).as_posix())
        self._audit({"op": op_id, "result": "RESTORED" if not conflicts else "RESTORE_CONFLICT",
                     "paths": restored, "conflicts": conflicts})
        return {"restored": restored, "conflicts": conflicts}

    # ---------------------------------------------------------------- internals
    def _cancel(self, rec, why):
        self._audit({"op": rec["op_id"], "result": "CANCELLED", "reason": why})
        return {"op_id": rec["op_id"], "status": "CANCELLED", "reason": why}

    def _reject(self, op, requester, status, why):
        self._audit({"op": op, "requester": requester, "result": status, "reason": why})
        return {"op_id": op, "status": status, "reason": why}

    def _audit(self, entry: dict) -> None:
        entry = {"at": now_iso(), **entry}
        self.audit_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.audit_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def audit_entries(self) -> list[dict]:
        if not self.audit_file.exists():
            return []
        return [json.loads(l) for l in self.audit_file.read_text(encoding="utf-8").splitlines() if l.strip()]
