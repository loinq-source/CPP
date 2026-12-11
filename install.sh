#!/usr/bin/env bash
# Bootstrap for the Agent Team Setup distribution. Verifies prerequisites, then opens the Setup menu.
# It does not install anything itself and never uses sudo.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

if [ ! -f "$ROOT/bundle.lock.json" ] || [ ! -f "$ROOT/bundles/dev-factory/manifest.json" ]; then
  echo "ERROR: bundles/dev-factory or bundle.lock.json is missing." >&2
  echo "This is not a complete Installer release. Download a verified Installer release;" >&2
  echo "a plain checkout of 'main' is for development only (run packaging/build_installer.py first)." >&2
  exit 20
fi

exec bash "$ROOT/setup.sh" --install "$@"
