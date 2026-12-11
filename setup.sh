#!/usr/bin/env bash
# Opens the Agent Team Setup MENU (not RunTeam). Bundle verification happens inside Setup/Manager.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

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
