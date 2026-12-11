#!/usr/bin/env bash
# ./run-team.sh [--vi|--en|--ja]   open the DEV Factory team (the lead stands by for your order)
# ./run-team.sh check              show what is still missing
#
# This folder IS the project: run it from here. It never installs anything and never uses sudo.
# Strict isolation (OS sandbox for the lead and every teammate) is NOT verified yet. The team therefore starts only
# when the Agent Team Manager launched it (it exports AGENT_TEAM_MANAGER_TOKEN after its own checks) or when you
# explicitly accept the risk with --accept-unverified-isolation and type the confirmation.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$HERE"

LANG_CODE="vi"
ACCEPT=0
CMD="start"
args=()
for a in "$@"; do
  case "$a" in
    --vi|--en|--ja) LANG_CODE="${a#--}" ;;
    --accept-unverified-isolation) ACCEPT=1 ;;
    check) CMD="check" ;;
    *) args+=("$a") ;;
  esac
done

say() { case "$LANG_CODE" in vi) printf '%s\n' "$2" ;; ja) printf '%s\n' "$3" ;; *) printf '%s\n' "$1" ;; esac; }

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

if [ "$CMD" = "check" ]; then
  ok() { printf '  OK      %s\n' "$1"; }
  no() { printf '  MISSING %s\n' "$1"; }
  say "Software:" "Phần mềm:" "ソフトウェア:"
  command -v claude >/dev/null 2>&1 && ok "claude" || no "claude (Claude Code CLI)"
  pick_python >/dev/null && ok "python >= 3.10" || no "python >= 3.10"
  command -v git >/dev/null 2>&1 && ok "git" || no "git"
  if command -v claude >/dev/null 2>&1; then
    claude auth status 2>/dev/null | grep -q '"loggedIn": true' && ok "claude login" || no "claude login (run: claude auth login)"
  fi
  say "Team files:" "File của đội:" "チームのファイル:"
  for f in CLAUDE.md .claude/team.settings.json .claude/skills/run-team/SKILL.md manifest.json; do
    [ -f "$f" ] && ok "$f" || no "$f"
  done
  n=$(ls .claude/agents/*.md 2>/dev/null | wc -l | tr -d ' ')
  [ "$n" = "7" ] && ok "7 teammates in .claude/agents" || no ".claude/agents has $n files (expected 7)"
  say "Isolation:" "Cách ly:" "隔離:"
  echo "  BLOCKED strict isolation is NOT verified (see docs/SECURITY.md); start needs the Manager or --accept-unverified-isolation"
  exit 0
fi

# ---- start ----------------------------------------------------------------------------------------------------
PY="$(pick_python)" || { echo "ERROR: Python >= 3.10 is required." >&2; exit 21; }
command -v claude >/dev/null 2>&1 || { echo "ERROR: Claude Code CLI ('claude') not found." >&2; exit 22; }

WS_IN="$HERE"
if command -v cygpath >/dev/null 2>&1; then WS_IN="$(cygpath -u "$HERE")"; fi   # Git Bash on Windows
case "$WS_IN" in
  "$HOME"|"$HOME/"|"/"|"/Users"|"$HOME/.claude"|"$HOME/.claude/"*)
    echo "Folder not allowed as workspace: $WS_IN" >&2; exit 66 ;;
  "$HOME"/*) ;;
  *) echo "This folder must be inside your home directory: $WS_IN" >&2; exit 66 ;;
esac

if [ -z "${AGENT_TEAM_MANAGER_TOKEN:-}" ]; then
  if [ "$ACCEPT" != "1" ]; then
    echo "Refusing to start: strict isolation is not verified and the Manager did not launch this team." >&2
    echo "Run it through the Manager (agent-team start dev-factory), or accept the risk explicitly:" >&2
    echo "  ./run-team.sh --accept-unverified-isolation" >&2
    exit 64
  fi
  echo "WARNING: starting WITHOUT verified isolation. Protection is only the permission prompts, the deny rules"
  echo "and the hooks in .claude/ (a second layer, not a sandbox). Do not use this folder for secrets."
  printf "Type 'I ACCEPT' to continue: "
  read -r reply
  [ "$reply" = "I ACCEPT" ] || { echo "Cancelled."; exit 1; }
fi

mkdir -p .chat results
cp ".claude/languages/${LANG_CODE}.md" .chat/language.md
case "$LANG_CODE" in vi) SPEAK="Vietnamese" ;; ja) SPEAK="Japanese" ;; *) SPEAK="English" ;; esac

export AGENT_TEAM_WORKSPACE="$HERE"
export AGENT_TEAM_PYTHON="$PY"
export AGENT_TEAM_LOG_DIR="$HERE/.chat/logs"
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1

# Interactive Claude Code only (native agent teams do not work with -p / the SDK). No bypass flags, ever.
exec claude --permission-mode default --settings .claude/team.settings.json \
  --append-system-prompt "You are the lead of the DEV Factory team described in CLAUDE.md. Always speak ${SPEAK}; write files in English." \
  "${args[@]:-/run-team}"
