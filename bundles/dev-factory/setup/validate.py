#!/usr/bin/env python3
"""Factory self-check used by the Manager after install and by `repair`: static only, executes nothing from the tree."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_diagrams  # noqa: E402
import validate_team  # noqa: E402


def run() -> dict:
    rep = validate_team.validate(ROOT).as_dict()
    stale = [n for n, t in generate_diagrams.render(ROOT).items()
             if not (ROOT / "docs" / "diagrams" / n).is_file()
             or (ROOT / "docs" / "diagrams" / n).read_bytes() != t.encode("utf-8")]
    hooks = ROOT / "hooks" / "team"
    missing_hooks = [s for s in ("guard_paths.py", "guard_bash.py", "audit_log.py", "_common.py", "hooks.template.json")
                     if not (hooks / s).is_file()]
    ok = rep["static"] == "PASSED" and not stale and not missing_hooks
    st = "PASSED" if ok else "FAILED"
    return {"status": st, "static": st, "runtime": "NOT_RUN", "validate_team": rep["static"],
            "errors": rep["errors"], "stale_diagrams": stale, "missing_hooks": missing_hooks}


if __name__ == "__main__":
    r = run()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0 if r["static"] == "PASSED" else 1)
