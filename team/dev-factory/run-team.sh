#!/usr/bin/env bash
# ./run-team.sh [--vi|--en|--ja]   open the DEV Factory team (the lead stands by for your order)
# ./run-team.sh check              show what is still missing
# ./run-team.sh voice-vi           install the Vietnamese voices once (asks to confirm, then downloads ~1.2 GB)
# ./run-team.sh voice-ja           check your local VOICEVOX engine for the Japanese voices (downloads nothing)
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
    voice-vi) CMD="voice-vi" ;;
    voice-ja) CMD="voice-ja" ;;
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
  if command -v py >/dev/null 2>&1; then   # Windows launcher: resolve to the real interpreter path
    c="$(py -3 -c 'import sys; sys.exit(1) if sys.version_info < (3, 10) else print(sys.executable)' 2>/dev/null)" && [ -n "$c" ] && { echo "$c"; return 0; }
  fi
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
  [ "$n" = "9" ] && ok "9 teammates in .claude/agents" || no ".claude/agents has $n files (expected 9)"
  say "Isolation:" "Cách ly:" "隔離:"
  echo "  BLOCKED strict isolation is NOT verified (see docs/SECURITY.md); start needs the Manager or --accept-unverified-isolation"
  exit 0
fi

if [ "$CMD" = "voice-vi" ]; then
  # Vietnamese voices (VieNeu-TTS) run on this computer. Pinned versions; onnxruntime 1.23.2 because later
  # versions report their use to Microsoft. Installed in the Manager's models folder, removed on purge.
  VHOME="${AGENT_TEAM_VOICE_HOME:-$HOME/.claude/agent-team/teams/dev-factory/models/voice-vi}"
  VPY="$(pick_python)" || { echo "ERROR: Python >= 3.10 is required." >&2; exit 21; }
  echo "This will download and install, into $VHOME:"
  echo "  - Python packages vieneu==3.8.7 and onnxruntime==1.23.2 (and their dependencies) from PyPI"
  echo "  - the VieNeu-TTS model files (about 1.2 GB in total) from Hugging Face"
  echo "Nothing is sent out at runtime. Text-only mode keeps working without it."
  printf "Download and install now? [y/N] "
  read -r reply
  case "$reply" in y|Y|yes|YES) ;; *) echo "Cancelled. Nothing was downloaded."; exit 1 ;; esac
  mkdir -p "$VHOME"
  "$VPY" -m venv "$VHOME/venv"
  VENVPY="$VHOME/venv/bin/python"; [ -x "$VENVPY" ] || VENVPY="$VHOME/venv/Scripts/python.exe"
  "$VENVPY" -m pip install --quiet vieneu==3.8.7 onnxruntime==1.23.2
  AGENT_TEAM_VOICE_HOME="$VHOME" HF_HOME="$VHOME/models" HF_HUB_DISABLE_TELEMETRY=1 "$VENVPY" "$HERE/voice/voice_vi.py" download
  date -u +%FT%TZ > "$VHOME/installed.txt"
  say "Vietnamese voices are installed." "Đã có giọng tiếng Việt." "ベトナム語の音声を使えます。"
  exit 0
fi

if [ "$CMD" = "voice-ja" ]; then
  # Japanese voices come from VOICEVOX, a separate program you run yourself; we only talk to it on this computer (127.0.0.1).
  VHOME="${AGENT_TEAM_VOICE_HOME:-$HOME/.claude/agent-team/teams/dev-factory/models/voice-ja}"
  VPY="$(pick_python)" || { echo "ERROR: Python >= 3.10 is required." >&2; exit 21; }
  if "$VPY" "$HERE/voice/voice_ja.py" check; then
    mkdir -p "$VHOME"
    date -u +%FT%TZ > "$VHOME/installed.txt"
    say "Japanese voices are ready (VOICEVOX). Start VOICEVOX before the team speaks. Credit: VOICEVOX:<character name>." \
        "Đã có giọng tiếng Nhật (VOICEVOX). Hãy bật VOICEVOX trước khi team nói. Ghi credit: VOICEVOX:<tên nhân vật>." \
        "日本語の音声を使えます（VOICEVOX）。チームが話す前に VOICEVOX を起動してください。クレジット表記: VOICEVOX:<キャラクター名>"
    exit 0
  fi
  echo "VOICEVOX is not running on this computer. Start it first, then run this command again. Any one of:" >&2
  echo "  - the VOICEVOX app (https://voicevox.hiroshiba.jp/): open it, it serves 127.0.0.1:50021" >&2
  echo "  - Docker: docker run --rm -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest" >&2
  echo "  - the engine alone: https://github.com/VOICEVOX/voicevox_engine" >&2
  echo "Using the voices needs a credit (VOICEVOX:<character>) and each character has its own terms: https://voicevox.hiroshiba.jp/term/" >&2
  exit 1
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
  say "Do you confirm that this team may access the whole computer to do its work? [y/N]" \
      "Bạn có xác nhận cho team này truy cập toàn bộ máy tính để làm việc không? [y/N]" \
      "このチームが作業のためにコンピューター全体へアクセスすることを承認しますか？ [y/N]"
  read -r reply
  case "$reply" in y|Y|yes|YES|c|C|co|có) ;; *) echo "Cancelled."; exit 1 ;; esac
fi

mkdir -p .chat results results/memory/inbox
"$PY" scripts/team_memory.py index >/dev/null 2>&1 || true   # team memory: MEMORY.md must exist before the Lead starts
cp ".claude/languages/${LANG_CODE}.md" .chat/language.md
printf '%s' "$LANG_CODE" > .chat/lang.txt      # the web page can switch the language later (chat.py set_lang)
case "$LANG_CODE" in vi) SPEAK="Vietnamese" ;; ja) SPEAK="Japanese" ;; *) SPEAK="English" ;; esac

HERE_N="$HERE"
if command -v cygpath >/dev/null 2>&1; then HERE_N="$(cygpath -m "$HERE")"; fi   # Git Bash: give Python/Claude C:/... paths, not /c/... (which Python reads as C:\c\...)
export AGENT_TEAM_WORKSPACE="$HERE_N"
export AGENT_TEAM_PYTHON="$PY"
export AGENT_TEAM_LOG_DIR="$HERE_N/.chat/logs"
export AGENT_TEAM_CHAT_DIR="$HERE_N/.chat"
export AGENT_TEAM_LANG="$LANG_CODE"
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*"   # Git Bash on Windows would turn the "/run-team" prompt into "C:/Program Files/Git/run-team"
mkdir -p "$AGENT_TEAM_LOG_DIR"

# Team chat + live page on localhost (loopback only, per-run token). The lead waits for what you type there.
"$PY" web/chat.py reset
CHAT_PY="$PY" "$PY" -c 'import json, os; print(json.dumps({"mcpServers": {"chat": {"command": os.environ["CHAT_PY"], "args": ["web/chat.py", "mcp"]}}}))' > .chat/mcp.json
[ -f scripts/mcp_broker.py ] && "$PY" scripts/mcp_broker.py merge-config .chat/mcp.json > /dev/null 2>&1 || true   # MCP servers the Lead approved and the user connected (role-scoped by guard_mcp.py)
"$PY" web/server.py --open > .chat/web.log 2>&1 &
WEB_PID=$!
trap 'kill "$WEB_PID" 2>/dev/null || true' EXIT
for _ in 1 2 3 4 5 6 7 8 9 10; do grep -q '^Open:' .chat/web.log 2>/dev/null && break; sleep 0.3; done
echo "$(grep -m1 '^Open:' .chat/web.log || echo 'Web page did not start (see .chat/web.log); the terminal still works.')"

# Interactive Claude Code only (native agent teams do not work with -p / the SDK). No bypass flags, ever.
# The terminal opens Claude Code and it starts the lead by itself: the first prompt is the /run-team skill.
[ "${#args[@]}" -gt 0 ] || args=("/run-team")
claude --permission-mode default --settings .claude/team.settings.json \
  --strict-mcp-config --mcp-config .chat/mcp.json \
  --append-system-prompt "You are the lead of the DEV Factory team described in CLAUDE.md. Always speak ${SPEAK}; write files in English." \
  "${args[@]}"
