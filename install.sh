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

# Python for the installer itself. A Python >= 3.10 already on this computer is always used as it is (nothing is installed). Only when there is
# none, the latest stable Python is fetched ONCE, into a user folder (no sudo, nothing system-wide), and found again on the next run.
PYBASE="${AGENT_TEAM_PYBASE:-${XDG_DATA_HOME:-$HOME/.local/share}/agent-team/python}"

managed_pythons() { ls -d "$PYBASE"/cpython-*/bin/python3 2>/dev/null | sort -V -r || true; }

pick_python() {
  local c
  for c in "${AGENT_TEAM_PYTHON:-}" python3 python $(managed_pythons); do
    [ -n "$c" ] || continue
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      echo "$c"; return 0
    fi
  done
  return 1
}

bootstrap_python() {
  local boot uv reply tmp
  echo "No Python >= 3.10 found on this computer. / Máy chưa có Python từ 3.10 trở lên." >&2
  if [ ! -t 0 ]; then
    echo "Install the latest Python (python.org) and re-run, or run this in a terminal to let the installer fetch it. / Hãy cài Python mới nhất (python.org) rồi chạy lại, hoặc chạy trong terminal để bộ cài tự tải." >&2
    return 1
  fi
  uv="$(command -v uv || true)"
  boot="$(command -v python3 || command -v python || true)"
  if [ -z "$uv" ] && [ -z "$boot" ]; then
    echo "Nothing to start from (no uv and no python3). Install the latest Python from python.org, then re-run. / Chưa có gì để bắt đầu: hãy cài Python mới nhất từ python.org rồi chạy lại." >&2
    return 1
  fi
  echo "The installer can fetch the latest stable Python for you:" >&2
  echo "  - the small tool uv (from PyPI)${uv:+ (already on this computer: not downloaded)} and the latest Python from the python-build-standalone project (GitHub)" >&2
  echo "  - kept only in $PYBASE (no sudo, nothing system-wide; delete that folder to remove it)" >&2
  echo "Bộ cài có thể tự tải Python ổn định mới nhất, chỉ đặt trong $PYBASE (không cần sudo, không sửa hệ thống)." >&2
  printf 'Download and install now? [y/N] / Tải và cài ngay? [y/N] ' >&2
  read -r reply || reply=""
  case "$reply" in y|Y|yes|YES|c|C|co|có) ;; *) echo "Cancelled. Nothing was downloaded. / Đã hủy, chưa tải gì." >&2; return 1 ;; esac
  mkdir -p "$PYBASE"
  if [ -z "$uv" ]; then
    tmp="$(mktemp -d "${TMPDIR:-/tmp}/agent-team-uv.XXXXXX")"
    "$boot" -m venv "$tmp/venv" && "$tmp/venv/bin/python" -m pip install --quiet --disable-pip-version-check uv >&2 || { rm -rf "$tmp"; echo "ERROR: could not get uv." >&2; return 1; }
    uv="$tmp/venv/bin/uv"
  fi
  UV_PYTHON_INSTALL_DIR="$PYBASE" "$uv" python install --no-bin >&2 || { echo "ERROR: could not download Python. / LỖI: không tải được Python." >&2; [ -z "${tmp:-}" ] || rm -rf "$tmp"; return 1; }
  [ -z "${tmp:-}" ] || rm -rf "$tmp"
  return 0
}

PY="$(pick_python)" || { bootstrap_python && PY="$(pick_python)"; } || { echo "ERROR: Python >= 3.10 is required (not found). Install it, then re-run." >&2; exit 21; }
exec "$PY" "$ROOT/setup/main.py" "$@"
