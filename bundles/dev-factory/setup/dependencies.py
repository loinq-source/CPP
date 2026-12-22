#!/usr/bin/env python3
"""Inspect (never install) the locked dependencies. Installation is done only by the Manager, in the instance venv."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIN = re.compile(r"^[A-Za-z0-9_.\-\[\]]+==[A-Za-z0-9_.!+\-]+(\s*;.*)?(\s+--hash=sha256:[0-9a-f]{64})*\s*$")


def inspect() -> dict:
    out = {"python": {"count": 0, "unpinned": [], "unhashed": []}, "node": {"present": False}}
    lock = ROOT / "runtime" / "requirements.lock"
    if lock.is_file():
        for ln in lock.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            out["python"]["count"] += 1
            if not PIN.match(s):
                out["python"]["unpinned"].append(s.split()[0])
            elif "--hash=sha256:" not in s:
                out["python"]["unhashed"].append(s.split("==")[0])
    out["node"]["present"] = (ROOT / "runtime" / "package-lock.json").is_file()
    out["status"] = "FAILED" if out["python"]["unpinned"] else "PASSED"
    return out


if __name__ == "__main__":
    r = inspect()
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["status"] == "PASSED" else 1)
