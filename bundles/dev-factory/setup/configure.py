#!/usr/bin/env python3
"""Check the Factory's static configuration is safe-by-default. Changes nothing."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check() -> dict:
    problems = []
    d = json.loads((ROOT / "config" / "defaults.json").read_text(encoding="utf-8"))
    if d.get("network_default") != "deny":
        problems.append("config/defaults.json: network_default must be 'deny'")
    if d.get("allow_push") is not False:
        problems.append("config/defaults.json: allow_push must be false")
    if not isinstance(d.get("max_concurrent_teammates"), int) or not 1 <= d["max_concurrent_teammates"] <= 7:
        problems.append("config/defaults.json: max_concurrent_teammates must be 1..7")
    if set(d.get("locales", [])) != {"vi", "en", "ja"}:
        problems.append("config/defaults.json: locales must be exactly vi, en, ja")
    p = json.loads((ROOT / "mcp" / "permissions.json").read_text(encoding="utf-8"))
    if p.get("default") != "deny" or p.get("network_egress") != "deny":
        problems.append("mcp/permissions.json: default and network_egress must be 'deny'")
    s = json.loads((ROOT / "mcp" / "servers.json").read_text(encoding="utf-8"))
    for sv in s.get("servers", []):
        blob = json.dumps(sv).lower()
        if any(k in blob for k in ("token", "secret", "password", "apikey", "api_key")):
            problems.append(f"mcp/servers.json: server {sv.get('name')} embeds a credential-like field")
    return {"status": "FAILED" if problems else "PASSED", "problems": problems}


if __name__ == "__main__":
    r = check()
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["status"] == "PASSED" else 1)
