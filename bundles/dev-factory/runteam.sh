#!/usr/bin/env bash
# Entrypoint of the DEV Factory package (NOT the installer).
# It does not install anything. It must be started through the persistent Manager,
# which resolves the active release, checks state and sets the approved workspace.
set -euo pipefail

if [ -z "${AGENT_TEAM_MANAGER_TOKEN:-}" ] || [ -z "${AGENT_TEAM_WORKSPACE:-}" ]; then
  echo "runteam.sh must be launched by the Agent Team Manager (agent-team start dev-factory)." >&2
  echo "Missing manager context or approved workspace. Refusing to start." >&2
  exit 64
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
WS_IN="$AGENT_TEAM_WORKSPACE"
# Git Bash on Windows: accept a Windows path (C:\Users\me\proj) from the Manager.
if command -v cygpath >/dev/null 2>&1; then WS_IN="$(cygpath -u "$AGENT_TEAM_WORKSPACE")"; fi
WORKSPACE="$(cd "$WS_IN" 2>/dev/null && pwd -P)" || { echo "Workspace not found." >&2; exit 65; }

case "$WORKSPACE" in
  "$HOME"|"$HOME/"|"/"|"/Users"|"$HOME/.claude"|"$HOME/.claude/"*)
    echo "Workspace not allowed: $WORKSPACE" >&2; exit 66 ;;
  "$HOME"/*) ;;
  *) echo "Workspace must be inside \$HOME: $WORKSPACE" >&2; exit 66 ;;
esac

# Interactive Claude Code only (native agent teams do not work with -p/SDK).
# The Manager passes any sandbox/profile flags it has verified; we never add bypass flags.
cd "$WORKSPACE"
ARGS=(--append-system-prompt "$(cat "$HERE/config/team-lead.md")")
# Profile settings (hooks etc.) are compiled by the Manager; applied only when it provides a verified file.
if [ -n "${AGENT_TEAM_SETTINGS:-}" ] && [ -f "$AGENT_TEAM_SETTINGS" ]; then ARGS+=(--settings "$AGENT_TEAM_SETTINGS"); fi
exec claude "${ARGS[@]}" "$@"
