#!/usr/bin/env python3
"""Assemble bundles/dev-factory from the canonical Factory source and pin it in bundle.lock.json.

The bundle is GENERATED output: never edit it by hand; rebuild from source instead.
Signing is a separate controlled step (sign_release.py); this script never touches keys.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from CPP.manager.security import is_secret_name  # noqa: E402
from CPP.manager.utils import UnsafeTree, digest_of, tree_manifest  # noqa: E402

EXCLUDE_DIRS = {".git", "__pycache__", "node_modules", ".venv", ".pytest_cache", "reports", ".chat"}   # .chat = runtime state of a running team, never part of a bundle
EXCLUDE_FILES = {".DS_Store"}


def build(source: Path, out: Path, lock: Path, commit: str | None, branch: str = "team/dev-factory",
          signature_status: str = "unsigned") -> dict:
    source = source.resolve()
    if not (source / "manifest.json").is_file():
        raise SystemExit(f"not a team source (manifest.json missing): {source}")
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    tmp = out.with_name(out.name + ".building")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    try:
        for dirpath, dirnames, filenames in __import__("os").walk(source, followlinks=False):
            dp = Path(dirpath)
            dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS)
            for d in dirnames:
                if (dp / d).is_symlink():
                    raise SystemExit(f"symlink in source: {(dp / d).relative_to(source)}")
            for f in sorted(filenames):
                p = dp / f
                rel = p.relative_to(source)
                if f in EXCLUDE_FILES:
                    continue
                if p.is_symlink():
                    raise SystemExit(f"symlink in source: {rel}")
                if is_secret_name(f):
                    raise SystemExit(f"secret-like file in source: {rel}")
                dst = tmp / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dst); shutil.copymode(p, dst)      # keep the executable bit of run-team.sh and the scripts
        vj = tmp / "version.json"
        v = json.loads(vj.read_text(encoding="utf-8")) if vj.exists() else {}
        v.update({"id": manifest["id"], "version": manifest["version"], "commit": commit})
        vj.write_text(json.dumps(v, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        try:
            files = tree_manifest(tmp)
        except UnsafeTree as e:
            raise SystemExit(str(e))
        digest = digest_of(files)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    if out.exists():
        shutil.rmtree(out)
    tmp.rename(out)
    entry = {"id": manifest["id"], "version": manifest["version"], "branch": branch, "commit": commit,
             "digest": digest, "signature": {"status": signature_status},
             "compatibility": {"platforms": ["darwin"], "min_python": "3.10", "claude_code": "NEED_CONFIRM"}}
    lock_data = {"schema_version": 1, "bundles": [entry]}
    lock.write_text(json.dumps(lock_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return entry


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(ROOT / "team" / "dev-factory"))
    ap.add_argument("--out", default=str(ROOT / "bundles" / "dev-factory"))
    ap.add_argument("--lock", default=str(ROOT / "bundle.lock.json"))
    ap.add_argument("--commit", default=None, help="verified commit sha of the source (null = unreleased dev build)")
    a = ap.parse_args(argv)
    e = build(Path(a.source), Path(a.out), Path(a.lock), a.commit)
    print(json.dumps({k: e[k] for k in ("id", "version", "digest", "commit")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
