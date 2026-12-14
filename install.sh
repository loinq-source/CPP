#!/usr/bin/env bash
# Agent Team installer. Opens the menu: install, update, repair, open or remove the DEV Team and this installer.
# It installs nothing before an explicit confirmation and never uses sudo.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

if [ ! -f "$ROOT/bundle.lock.json" ] || [ ! -f "$ROOT/bundles/dev-factory/manifest.json" ]; then
  echo "ERROR: bundles/dev-factory or bundle.lock.json is missing." >&2
  echo "This is not a complete Installer release. Download a verified Installer release;" >&2
  echo "a plain checkout of 'main' is for development only (run packaging/build_installer.py first)." >&2
  exit 20
fi

pick_python() {
  local c
  for c in "${AGENT_TEAM_PYTHON:-}" python3 python; do
    [ -n "$c" ] || continue
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      echo "$c"; return 0
    fi
  done
  return 1
}

PY="$(pick_python)" || { echo "ERROR: Python >= 3.10 is required (not found). Install it, then re-run." >&2; exit 21; }
exec "$PY" "$ROOT/setup/main.py" "$@"
