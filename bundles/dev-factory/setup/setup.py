#!/usr/bin/env python3
"""Aggregate readiness report for this package (validate + dependencies + configure). It installs nothing:
installation, venv creation and profile compilation belong to the Manager."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import configure  # noqa: E402
import dependencies  # noqa: E402
import validate  # noqa: E402


def main() -> int:
    parts = {"validate": validate.run(), "dependencies": dependencies.inspect(), "configure": configure.check()}
    ok = all(p["status"] == "PASSED" for p in parts.values())
    print(json.dumps({"static": "PASSED" if ok else "FAILED", "runtime": "NOT_RUN", **parts}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
