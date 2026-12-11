#!/usr/bin/env bash
# Removes ONLY the Setup bundle directory (never the Manager, Factory or ~/.claude).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
case "$ROOT" in
  "$HOME"/.claude|"$HOME"/.claude/*|"$HOME"|/|"/Users") echo "Refusing to remove $ROOT" >&2; exit 30 ;;
esac
[ -f "$ROOT/setup.sh" ] && [ -f "$ROOT/install.sh" ] && [ -d "$ROOT/setup" ] || { echo "Not a Setup bundle: $ROOT" >&2; exit 31; }
echo "This will delete the Setup bundle directory:"
echo "  $ROOT"
echo "The Manager and the installed DEV Factory are NOT touched."
printf "Type 'remove-setup' to confirm: "
read -r ans
[ "$ans" = "remove-setup" ] || { echo "Cancelled."; exit 1; }
cd /
rm -rf -- "$ROOT"
echo "Setup bundle removed."
