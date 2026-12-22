#!/usr/bin/env python3
"""CLI wrapper around manager.bundle.verify_bundle (the same code Setup/Manager use)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from CPP.manager.bundle import BundleError, verify_bundle  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default=str(ROOT / "bundles" / "dev-factory"))
    ap.add_argument("--lock", default=str(ROOT / "bundle.lock.json"))
    ap.add_argument("--allow-unsigned", action="store_true")
    a = ap.parse_args(argv)
    try:
        info = verify_bundle(a.bundle, a.lock, allow_unsigned=a.allow_unsigned)
    except BundleError as e:
        print(json.dumps({"verified": False, "code": e.code, "message": e.message}, indent=2))
        return 1
    print(json.dumps({"verified": True, "id": info["id"], "version": info["version"], "digest": info["digest"],
                      "signature": info["signature"], "files": len(info["files"])}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
