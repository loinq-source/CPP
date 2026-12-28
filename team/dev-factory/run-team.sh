#!/usr/bin/env bash
# ./run-team.sh [--vi|--en|--ja]   open the DEV Factory team (the lead stands by for your order)
# ./run-team.sh --resume <session id>   open the page and continue an earlier Lead session (also: --continue); the chat and the unfinished tasks are kept
# ./run-team.sh check              show what is still missing
# ./run-team.sh voice-vi           install the Vietnamese voices once (asks to confirm, then downloads ~1.2 GB)
# ./run-team.sh voice-ja           check your local VOICEVOX engine for the Japanese voices (downloads nothing)
#
# This folder IS the project: run it from here. It never installs anything and never uses sudo.
# Strict isolation (OS sandbox for the lead and every teammate) is NOT verified yet, so the team asks ONE question before it
# starts: "may this team access the whole computer to do its work?" (Enter = yes). When the Agent Team Manager launched the team it
# has already asked that question (AGENT_TEAM_CONSENTED=1) and it is not asked again. There is no other question.
# Language: --vi / --en / --ja; otherwise a one-line choice is shown (Enter = the remembered language).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$HERE"

LANG_CODE="vi"
LANG_SET=0
ACCEPT=0
CMD="start"
RESUME=0
args=()
for a in "$@"; do
  case "$a" in
    --vi|--en|--ja) LANG_CODE="${a#--}"; LANG_SET=1 ;;
    --accept-unverified-isolation) ACCEPT=1 ;;
    --resume|-r|--continue|-c|--from-pr) RESUME=1; args+=("$a") ;;      # continue an earlier session: the page opens as usual and nothing of the chat is cleared
    check) CMD="check" ;;
    voice-vi) CMD="voice-vi" ;;
    voice-ja) CMD="voice-ja" ;;
    *) args+=("$a") ;;
  esac
done

VAPP=0
if [ "$CMD" = "voice-ja" ] && [ "${args[0]:-}" = "app" ]; then VAPP=1; fi   # voice-ja app: use the VOICEVOX app you run yourself

say() { case "$LANG_CODE" in vi) printf '%s\n' "$2" ;; ja) printf '%s\n' "$3" ;; *) printf '%s\n' "$1" ;; esac; }
sayq() { case "$LANG_CODE" in vi) printf '%s' "$2" ;; ja) printf '%s' "$3" ;; *) printf '%s' "$1" ;; esac; }   # a question: no newline
err() { say "$@" >&2; }

# Voice models are shared by every team on this computer (downloaded once): ~/.claude/agent-team/models/<name>.
# A pack an older install already put under teams/<id>/models/<name> is reused instead of downloading again.
voice_home() {
  local shared="$HOME/.claude/agent-team/models/$1" old
  if [ ! -e "$shared" ]; then
    for old in "$HOME"/.claude/agent-team/teams/*/models/"$1"; do
      if [ -d "$old" ]; then printf '%s' "$old"; return; fi
    done
  fi
  printf '%s' "$shared"
}

# Language: the flag wins. Otherwise the language remembered in .chat/lang.txt (the web page can switch it) is the default, and when this is a
# terminal for a normal start one short question lets you pick (Enter keeps the default, so nobody is stuck in a language they cannot read).
if [ "$LANG_SET" != "1" ]; then
  if [ -f .chat/lang.txt ]; then
    remembered="$(tr -d '[:space:]' < .chat/lang.txt 2>/dev/null || true)"
    case "$remembered" in vi|en|ja) LANG_CODE="$remembered" ;; esac
  fi
  if [ "$CMD" = "start" ] && [ -t 0 ] && [ -z "${AGENT_TEAM_CONSENTED:-}" ]; then
    case "$LANG_CODE" in en) dflt=2 ;; ja) dflt=3 ;; *) dflt=1 ;; esac
    printf 'Ngôn ngữ / Language / 言語\n  [1] Tiếng Việt\n  [2] English\n  [3] 日本語\n> (Enter = %s) ' "$dflt"
    read -r pick || pick=""
    case "$pick" in 1|vi|VI) LANG_CODE=vi ;; 2|en|EN) LANG_CODE=en ;; 3|ja|JA) LANG_CODE=ja ;; esac
  fi
fi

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

# The Vietnamese voice needs onnxruntime, which has wheels only for Python 3.10 to 3.13 (not 3.14+).
pick_voice_python() {
  local c
  for c in "${AGENT_TEAM_PYTHON:-}" python3.12 python3.11 python3.13 python3.10 python3 python; do
    [ -n "$c" ] || continue
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 13) else 1)' >/dev/null 2>&1; then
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
  want=$(grep -c '"path": ".claude/agents/' manifest.json 2>/dev/null || true)
  [ -n "$want" ] && [ "$n" = "$want" ] && ok "$n teammates in .claude/agents" || no ".claude/agents has $n files (manifest.json lists ${want:-?})"
  say "Isolation:" "Cách ly:" "隔離:"
  say "  BLOCKED strict isolation is NOT verified (see docs/SECURITY.md); the team asks you one question before it starts" \
      "  BLOCKED chưa kiểm chứng được cách ly nghiêm ngặt (xem docs/SECURITY.md); team sẽ hỏi bạn một câu trước khi chạy" \
      "  BLOCKED 厳密な隔離は未検証です（docs/SECURITY.md 参照）。開始前に一つだけ質問します"
  exit 0
fi

if [ "$CMD" = "voice-vi" ]; then
  # Vietnamese voices (VieNeu-TTS) run on this computer. Pinned versions; onnxruntime 1.23.2 because later
  # versions report their use to Microsoft. Installed in the Manager's models folder, removed on purge.
  VHOME="${AGENT_TEAM_VOICE_HOME:-$(voice_home voice-vi)}"
  if [ -f "$VHOME/installed.txt" ] && { [ -x "$VHOME/venv/bin/python" ] || [ -f "$VHOME/venv/Scripts/python.exe" ]; }; then
    say "The Vietnamese voices are already installed on this computer; nothing to download." "Giọng tiếng Việt đã được cài sẵn trên máy này; không cần tải lại." "ベトナム語の音声はすでにインストール済みです。ダウンロードは不要です。"
    exit 0
  fi
  VPY="$(pick_voice_python)" || VPY=""
  if [ -z "$VPY" ]; then
    # No suitable Python (3.10-3.13): get Python 3.12 with uv, kept inside $VHOME (no sudo, no Homebrew, works on Intel Macs).
    BOOT="$(command -v python3 || command -v python || true)"
    [ -n "$BOOT" ] || { err "ERROR: no Python found to start from. Install Python 3.12 from python.org, or set AGENT_TEAM_PYTHON. Nothing was downloaded." "LỖI: máy chưa có Python nào để bắt đầu. Cài Python 3.12 từ python.org hoặc đặt AGENT_TEAM_PYTHON. Chưa tải gì cả." "エラー: 起点となる Python がありません。python.org から Python 3.12 を入れるか AGENT_TEAM_PYTHON を設定してください。何もダウンロードしていません。"; exit 21; }
  fi
  say "This will download and install, into $VHOME:" "Sẽ tải và cài vào $VHOME:" "次をダウンロードして $VHOME にインストールします:"
  [ -z "$VPY" ] && say "  - Python 3.12 (this computer's Python is too new for the voice engine): the small tool uv (PyPI), then Python 3.12 from the python-build-standalone project on GitHub, kept in $VHOME" \
      "  - Python 3.12 (Python hiện có của máy quá mới so với giọng nói): công cụ nhỏ uv (từ PyPI), rồi Python 3.12 của dự án python-build-standalone trên GitHub, đặt trong $VHOME" \
      "  - Python 3.12（この PC の Python は音声エンジンには新しすぎます）: 小さなツール uv（PyPI）と GitHub の python-build-standalone の Python 3.12 を $VHOME に置きます"
  say "  - Python packages vieneu==3.8.7 and onnxruntime==1.23.2 (and their dependencies) from PyPI" \
      "  - các gói Python vieneu==3.8.7 và onnxruntime==1.23.2 (cùng phụ thuộc) từ PyPI" \
      "  - Python パッケージ vieneu==3.8.7 と onnxruntime==1.23.2（依存を含む）を PyPI から"
  say "  - the VieNeu-TTS model files (about 1.2 GB in total) from Hugging Face" \
      "  - các file model VieNeu-TTS (tổng khoảng 1,2 GB) từ Hugging Face" \
      "  - VieNeu-TTS のモデルファイル（合計約 1.2 GB）を Hugging Face から"
  say "Nothing is sent out at runtime. Text-only mode keeps working without it." \
      "Khi chạy không gửi gì ra ngoài. Không cài thì team vẫn dùng chữ bình thường." \
      "実行時に外部へ送信しません。インストールしなくてもテキストだけで使えます。"
  sayq "Download and install now? [y/N] " "Tải và cài ngay bây giờ? [y/N] " "今ダウンロードしてインストールしますか？ [y/N] "
  read -r reply || reply=""
  case "$reply" in y|Y|yes|YES|c|C|co|có) ;; *) say "Cancelled. Nothing was downloaded." "Đã hủy. Chưa tải gì cả." "キャンセルしました。何もダウンロードしていません。"; exit 1 ;; esac
  if [ -z "$VPY" ]; then
    mkdir -p "$VHOME/pybase"
    UVENV="$VHOME/pybase/uvenv"
    "$BOOT" -m venv "$UVENV" && "$UVENV/bin/python" -m pip install --quiet uv 2>/dev/null || "$UVENV/Scripts/python.exe" -m pip install --quiet uv
    UVBIN="$UVENV/bin/uv"; [ -x "$UVBIN" ] || UVBIN="$UVENV/Scripts/uv.exe"
    export UV_PYTHON_INSTALL_DIR="$VHOME/pybase/python"
    "$UVBIN" python install --no-bin 3.12 && VPY="$("$UVBIN" python find --managed-python 3.12)" && [ -n "$VPY" ] || { err "ERROR: could not get Python 3.12. Install it yourself (python.org) or set AGENT_TEAM_PYTHON, then run voice-vi again." "LỖI: không lấy được Python 3.12. Hãy tự cài (python.org) hoặc đặt AGENT_TEAM_PYTHON rồi chạy lại voice-vi." "エラー: Python 3.12 を取得できませんでした。自分でインストールするか AGENT_TEAM_PYTHON を設定して再実行してください。"; exit 22; }
  fi
  mkdir -p "$VHOME"
  "$VPY" -m venv "$VHOME/venv"
  VENVPY="$VHOME/venv/bin/python"; [ -x "$VENVPY" ] || VENVPY="$VHOME/venv/Scripts/python.exe"
  "$VENVPY" -m pip install --quiet --only-binary :all: vieneu==3.8.7 onnxruntime==1.23.2 "tokenizers<1.0"
  AGENT_TEAM_VOICE_HOME="$VHOME" HF_HOME="$VHOME/models" HF_HUB_DISABLE_TELEMETRY=1 "$VENVPY" "$HERE/voice/voice_vi.py" download
  date -u +%FT%TZ > "$VHOME/installed.txt"
  say "Vietnamese voices are installed." "Đã có giọng tiếng Việt." "ベトナム語の音声を使えます。"
  exit 0
fi

if [ "$CMD" = "voice-ja" ] && [ "$VAPP" != "1" ]; then
  # Japanese voice pack: VOICEVOX Core (pinned, SHA-256 checked) + 11 voices, installed into the voice folder after ONE question.
  VHOME="${AGENT_TEAM_VOICE_HOME:-$(voice_home voice-ja)}"
  export AGENT_TEAM_VOICE_HOME="$VHOME"
  VPY="$(pick_python)" || { err "ERROR: Python >= 3.10 is required." "LỖI: cần Python từ 3.10 trở lên." "エラー: Python 3.10 以上が必要です。"; exit 21; }
  if [ -f "$VHOME/core/installed.json" ] && [ -f "$VHOME/installed.txt" ]; then
    say "The Japanese voice pack is already installed." "Gói giọng tiếng Nhật đã được cài sẵn." "日本語の音声パックはインストール済みです。"
    exit 0
  fi
  plan="$("$VPY" voice/voice_ja.py plan 2>&1)" || { err "No voice pack build for this computer ($plan). You can use the VOICEVOX app instead: ./run-team.sh voice-ja app" \
      "Gói giọng chưa có bản cho máy này ($plan). Bạn có thể dùng ứng dụng VOICEVOX: ./run-team.sh voice-ja app" \
      "このコンピューター向けの音声パックがありません（$plan）。VOICEVOX アプリを使えます: ./run-team.sh voice-ja app"; exit 21; }
  say "This will download and install, into $VHOME:" "Sẽ tải và cài vào $VHOME:" "次をダウンロードして $VHOME にインストールします:"
  printf '%s\n' "$plan" | while IFS="$(printf '\t')" read -r label size _url; do printf '  - %s (%s MB)\n' "$label" "$(( (size + 1048575) / 1048576 ))"; done
  say "  - 11 voices: Nemo (6 female + 3 male) and the characters 玄野武宏 and 剣崎雌雄" \
      "  - 11 giọng: Nemo (6 nữ + 3 nam) và hai nhân vật 玄野武宏, 剣崎雌雄" \
      "  - 11 の声: Nemo（女声6・男声3）とキャラクター 玄野武宏・剣崎雌雄"
  say "VOICEVOX terms: free for commercial and non-commercial use with a credit (\"VOICEVOX Nemo\" or \"VOICEVOX:<character>\"); no reverse engineering; anyone you give the audio to must keep these terms. https://github.com/VOICEVOX/voicevox_vvm" \
      "Điều khoản VOICEVOX: dùng miễn phí cho cả thương mại lẫn phi thương mại nếu ghi credit (\"VOICEVOX Nemo\" hoặc \"VOICEVOX:<tên nhân vật>\"); không dịch ngược; ai nhận âm thanh từ bạn cũng phải giữ các điều khoản này. https://github.com/VOICEVOX/voicevox_vvm" \
      "VOICEVOX の規約: 商用・非商用ともに無料。クレジット表記（「VOICEVOX Nemo」または「VOICEVOX:<キャラクター名>」）が必要。リバースエンジニアリング禁止。音声を渡す相手にも同じ規約を守らせてください。 https://github.com/VOICEVOX/voicevox_vvm"
  say "Files come from GitHub and SourceForge; each is checked against a pinned SHA-256 before use. Nothing is sent out at runtime. Text-only mode keeps working without it." \
      "Các file tải từ GitHub và SourceForge; mỗi file được đối chiếu SHA-256 đã ghim trước khi dùng. Khi chạy không gửi gì ra ngoài. Không cài thì team vẫn dùng chữ bình thường." \
      "ファイルは GitHub と SourceForge から取得し、固定した SHA-256 で検証してから使います。実行時に外部へ送信しません。インストールしなくてもテキストだけで使えます。"
  sayq "Download and install now? [y/N] " "Tải và cài ngay bây giờ? [y/N] " "今ダウンロードしてインストールしますか？ [y/N] "
  read -r reply || reply=""
  case "$reply" in y|Y|yes|YES|c|C|co|có) ;; *) say "Cancelled. Nothing was downloaded." "Đã hủy. Chưa tải gì cả." "キャンセルしました。何もダウンロードしていません。"; exit 1 ;; esac
  mkdir -p "$VHOME"
  "$VPY" voice/voice_ja.py install || { err "The Japanese voice pack could not be installed (see above). Text-only mode still works." \
      "Chưa cài được gói giọng tiếng Nhật (xem thông báo ở trên). Team vẫn dùng chữ bình thường." \
      "日本語の音声パックをインストールできませんでした（上を参照）。テキストだけでは使えます。"; exit 1; }
  say "Japanese voices are installed." "Đã có giọng tiếng Nhật." "日本語の音声を使えます。"
  exit 0
fi

if [ "$CMD" = "voice-ja" ]; then
  # Japanese voices from the VOICEVOX app you run yourself; we only talk to it on this computer (127.0.0.1).
  VHOME="${AGENT_TEAM_VOICE_HOME:-$(voice_home voice-ja)}"
  VPY="$(pick_python)" || { err "ERROR: Python >= 3.10 is required." "LỖI: cần Python từ 3.10 trở lên." "エラー: Python 3.10 以上が必要です。"; exit 21; }
  if AGENT_TEAM_VOICE_HOME="$VHOME/_app" "$VPY" "$HERE/voice/voice_ja.py" check; then
    mkdir -p "$VHOME"
    date -u +%FT%TZ > "$VHOME/installed.txt"
    say "Japanese voices are ready (VOICEVOX). Start VOICEVOX before the team speaks. Credit: VOICEVOX:<character name>." \
        "Đã có giọng tiếng Nhật (VOICEVOX). Hãy bật VOICEVOX trước khi team nói. Ghi credit: VOICEVOX:<tên nhân vật>." \
        "日本語の音声を使えます（VOICEVOX）。チームが話す前に VOICEVOX を起動してください。クレジット表記: VOICEVOX:<キャラクター名>"
    exit 0
  fi
  err "VOICEVOX is not running on this computer. Start it first, then run this command again. Any one of:" \
      "VOICEVOX chưa chạy trên máy này. Hãy bật nó trước rồi chạy lại lệnh này. Chọn một trong các cách:" \
      "このコンピューターで VOICEVOX が起動していません。先に起動してから、このコマンドをもう一度実行してください。次のいずれか:"
  err "  - the VOICEVOX app (https://voicevox.hiroshiba.jp/): open it, it serves 127.0.0.1:50021" \
      "  - ứng dụng VOICEVOX (https://voicevox.hiroshiba.jp/): mở lên là nó phục vụ ở 127.0.0.1:50021" \
      "  - VOICEVOX アプリ（https://voicevox.hiroshiba.jp/）: 開くと 127.0.0.1:50021 で待ち受けます"
  err "  - Docker: docker run --rm -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest" "  - Docker: docker run --rm -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest" "  - Docker: docker run --rm -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest"
  err "  - the engine alone: https://github.com/VOICEVOX/voicevox_engine" "  - chỉ engine: https://github.com/VOICEVOX/voicevox_engine" "  - エンジンのみ: https://github.com/VOICEVOX/voicevox_engine"
  err "Using the voices needs a credit (VOICEVOX:<character>) and each character has its own terms: https://voicevox.hiroshiba.jp/term/" \
      "Dùng giọng phải ghi credit (VOICEVOX:<tên nhân vật>) và mỗi nhân vật có điều khoản riêng: https://voicevox.hiroshiba.jp/term/" \
      "音声の利用にはクレジット表記（VOICEVOX:<キャラクター名>）が必要で、キャラクターごとに規約があります: https://voicevox.hiroshiba.jp/term/"
  exit 1
fi

# ---- start ----------------------------------------------------------------------------------------------------
PY="$(pick_python)" || { err "ERROR: Python >= 3.10 is required." "LỖI: cần Python từ 3.10 trở lên." "エラー: Python 3.10 以上が必要です。"; exit 21; }
command -v claude >/dev/null 2>&1 || { err "ERROR: Claude Code CLI ('claude') not found." "LỖI: không tìm thấy Claude Code (lệnh 'claude'). Hãy cài Claude Code rồi chạy lại." "エラー: Claude Code（'claude' コマンド）が見つかりません。"; exit 22; }

WS_IN="$HERE"
if command -v cygpath >/dev/null 2>&1; then WS_IN="$(cygpath -u "$HERE")"; fi   # Git Bash on Windows
case "$WS_IN" in
  "$HOME"|"$HOME/"|"/"|"/Users"|"$HOME/.claude"|"$HOME/.claude/"*)
    err "Folder not allowed as workspace: $WS_IN" "Không được dùng thư mục này làm nơi làm việc: $WS_IN" "このフォルダーは作業場所に使えません: $WS_IN"; exit 66 ;;
  "$HOME"/*) ;;
  *) err "This folder must be inside your home directory: $WS_IN" "Thư mục này phải nằm trong thư mục home của bạn: $WS_IN" "このフォルダーはホームディレクトリ内にある必要があります: $WS_IN"; exit 66 ;;
esac

# THE one question. It is asked here only when nobody asked it before: the Manager asks it itself and then sets AGENT_TEAM_CONSENTED=1.
# Enter means yes. Without a terminal there is nobody to ask, so the team does not start (unless --accept-unverified-isolation lets a script
# answer on stdin).
if [ -z "${AGENT_TEAM_MANAGER_TOKEN:-}" ] && [ "${AGENT_TEAM_CONSENTED:-}" != "1" ]; then
  if [ "$ACCEPT" != "1" ] && [ ! -t 0 ]; then
    err "Not started: there is no terminal to ask you the one question (may this team access the whole computer?). Run it in a terminal." \
        "Chưa chạy: không có cửa sổ terminal để hỏi bạn câu duy nhất (cho phép team truy cập toàn bộ máy tính?). Hãy chạy trong terminal." \
        "開始しませんでした: 質問（このチームにコンピューター全体へのアクセスを許可しますか？）を表示するターミナルがありません。ターミナルで実行してください。"
    exit 64
  fi
  say "The DEV Factory team runs Claude Code with your account's rights, in this folder. There is no sandbox yet, so the team can reach everything your account can reach (hooks and rules are only a second layer). Do not use a folder with secrets." \
      "Team DEV Factory chạy Claude Code bằng quyền tài khoản của bạn, trong thư mục này. Chưa có sandbox nên team có thể truy cập mọi thứ mà tài khoản của bạn truy cập được (hook và luật chỉ là lớp bảo vệ thứ hai). Đừng dùng thư mục chứa bí mật." \
      "DEV Factory チームはあなたのアカウント権限でこのフォルダー内で Claude Code を実行します。サンドボックスはまだ無いため、アカウントがアクセスできるものすべてに届き得ます（フック等は第二の防御層にすぎません）。機密のあるフォルダーは使わないでください。"
  sayq "Do you allow Claude to access the whole computer so the team can work? [Y/n] " \
       "Bạn có cho phép Claude truy cập đầy đủ máy tính để team làm việc không? [Y/n] " \
       "チームが作業できるよう、Claude にコンピューター全体へのアクセスを許可しますか？ [Y/n] "
  read -r reply || reply="n"
  case "$reply" in ""|y|Y|yes|YES|c|C|co|có|はい) ;; *) say "Cancelled." "Đã hủy." "キャンセルしました。"; exit 1 ;; esac
fi

mkdir -p .chat results results/memory/inbox
printf 'update\n' > .chat/caps      # what this run-team.sh can do for the page (the page offers "Update now" only when it says update)
# After "Update now" the team is opened again with the session that was working: carry on with it (nothing was given on the command line).
if [ "${#args[@]}" -eq 0 ] && [ -s .chat/resume.next ]; then args=(--resume "$(cat .chat/resume.next)"); RESUME=1; fi
rm -f .chat/resume.next .chat/update.request
"$PY" scripts/team_memory.py index >/dev/null 2>&1 || true   # team memory: MEMORY.md must exist before the Lead starts
cp ".claude/languages/${LANG_CODE}.md" .chat/language.md
printf '%s' "$LANG_CODE" > .chat/lang.txt      # the web page can switch the language later (chat.py set_lang)
"$PY" web/chat.py cast >/dev/null 2>&1 || true      # the Boss's changes to the cast (Agent dialog) stay after a restart
case "$LANG_CODE" in vi) SPEAK="Vietnamese" ;; ja) SPEAK="Japanese" ;; *) SPEAK="English" ;; esac

HERE_N="$HERE"
if command -v cygpath >/dev/null 2>&1; then HERE_N="$(cygpath -m "$HERE")"; fi   # Git Bash: give Python/Claude C:/... paths, not /c/... (which Python reads as C:\c\...)
export AGENT_TEAM_WORKSPACE="$HERE_N"
export AGENT_TEAM_PYTHON="$PY"
export AGENT_TEAM_LOG_DIR="$HERE_N/.chat/logs"
export AGENT_TEAM_CHAT_DIR="$HERE_N/.chat"
export AGENT_TEAM_LANG="$LANG_CODE"
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
# Tokens: every turn re-reads the whole conversation, so a long session gets dearer and dearer. Claude Code compacts it automatically; ask it to do so earlier than its default.
export CLAUDE_AUTOCOMPACT_PCT_OVERRIDE="${CLAUDE_AUTOCOMPACT_PCT_OVERRIDE:-50}"
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*"   # Git Bash on Windows would turn the "/run-team" prompt into "C:/Program Files/Git/run-team"
mkdir -p "$AGENT_TEAM_LOG_DIR"

# Team chat + live page on localhost (loopback only, per-run token). The lead waits for what you type there.
if [ "$RESUME" = "1" ]; then :; else "$PY" web/chat.py reset; rm -f .chat/lead-session.txt; fi      # a fresh start empties the chat; a resumed one keeps it (and the list of unfinished tasks)
printf '%s' "$$" > .chat/shell.pid      # the page's restart button finds the Claude session through this shell
rm -f .chat/restart
# The MCP config of the Lead's session: the chat server plus every MCP server the Lead approved and the user connected (role-scoped by guard_mcp.py).
# It is written again before EVERY start of Claude Code, so a server connected on the page is there after the page's "Restart team" (not only after a new ./run-team.sh).
write_mcp_config() {
  CHAT_PY="$PY" "$PY" -c 'import json, os; print(json.dumps({"mcpServers": {"chat": {"command": os.environ["CHAT_PY"], "args": ["web/chat.py", "mcp"]}}}))' > .chat/mcp.json
  [ -f scripts/mcp_broker.py ] && "$PY" scripts/mcp_broker.py merge-config .chat/mcp.json > /dev/null 2>&1 || true
}
write_mcp_config
"$PY" web/server.py --open > .chat/web.log 2>&1 &
WEB_PID=$!
trap 'kill "$WEB_PID" 2>/dev/null || true' EXIT
for _ in 1 2 3 4 5 6 7 8 9 10; do grep -q '^Open:' .chat/web.log 2>/dev/null && break; sleep 0.3; done
page="$(sed -n 's/^Open: \([^ ]*\).*/\1/p' .chat/web.log 2>/dev/null | head -n 1)"
if [ -n "$page" ]; then
  say "Team page (it opens in your browser; type your orders there): $page" \
      "Trang web của team (tự mở trong trình duyệt; gõ yêu cầu ở đó): $page" \
      "チームのページ（ブラウザーで自動的に開きます。依頼はそこに入力）: $page"
else
  say "The web page did not start (see .chat/web.log); the terminal still works." \
      "Trang web chưa chạy được (xem .chat/web.log); terminal vẫn dùng được." \
      "ページを起動できませんでした（.chat/web.log を参照）。ターミナルは使えます。"
fi

# Interactive Claude Code only (native agent teams do not work with -p / the SDK). No bypass flags, ever.
# Permission mode of the Lead's session: auto (Claude Code decides the routine questions itself; the deny rules, the guard hooks and the questions it still asks stay in force).
# AGENT_TEAM_PERMISSION_MODE=default asks about everything in the terminal and on the page. Only these modes are accepted; a bypass mode never is.
case "${AGENT_TEAM_PERMISSION_MODE:-auto}" in
  auto|default|acceptEdits|plan) PERM_MODE="${AGENT_TEAM_PERMISSION_MODE:-auto}" ;;
  *) PERM_MODE=auto ;;
esac
# The terminal opens Claude Code and it starts the lead by itself: the first prompt is the /run-team skill.
[ "${#args[@]}" -gt 0 ] || args=("/run-team")
RESUME_PROMPT="The team page was opened again and this session was resumed. Do not start over. In one line tell the Boss in the chat that you are back, call the inflight tool (action=list) and carry on with every unfinished task from its next step, then stand by for the Boss with wait_for_message. Read any message the Boss wrote while you were away."
# A resumed Lead sits idle at the terminal prompt: it takes the page's messages only when it does something (a tool call or the end of a turn), so a message typed on the page
# would wait for ever. Give it a first prompt that makes it report, resume the unfinished tasks and stand by on the page (mcp__chat__wait_for_message).
if [ "$RESUME" = "1" ]; then
  say "Resuming a session: it starts with everything said so far, so every message costs more tokens. For a long session, type /compact first, or start a fresh one (./run-team.sh) and let the Lead read results/." \
      "Đang nối lại phiên cũ: phiên mang theo toàn bộ nội dung đã nói nên mỗi tin nhắn tốn nhiều token hơn. Phiên dài thì gõ /compact trước, hoặc mở phiên mới (./run-team.sh) và để Lead đọc lại results/." \
      "前のセッションを再開します。これまでの内容をすべて読み込むため、メッセージごとのトークンが増えます。長いセッションは先に /compact を入力するか、新しいセッション（./run-team.sh）を始めて Lead に results/ を読ませてください。"
  _prev=""; _id=0
  for _a in "${args[@]}"; do
    case "$_prev" in --resume|-r|--from-pr) case "$_a" in -*) ;; *) _id=1 ;; esac ;; esac
    _prev="$_a"
  done
  if [ "$_id" = "1" ] || printf '%s ' "${args[@]}" | grep -qE -- '(--continue|-c)( |$)'; then
    args+=("$RESUME_PROMPT")
  fi
fi
# The Lead session this run is in (.chat/lead-session.txt, written by web/chat.py hook); nothing when there is none yet.
lead_session() {
  local sid
  sid="$(tr -d '[:space:]' < .chat/lead-session.txt 2>/dev/null || true)"
  if [[ "$sid" =~ ^[A-Za-z0-9][A-Za-z0-9-]{7,63}$ ]]; then printf '%s' "$sid"; fi
}
rc=0
RESTARTED=0
while :; do
  write_mcp_config
  began=$SECONDS
  cp .chat/mcp.json .chat/mcp.loaded.json 2>/dev/null || true      # what this start of Claude Code loads: the page shows a server as ready only when it is in here
  claude --permission-mode "$PERM_MODE" --settings .claude/team.settings.json \
    --strict-mcp-config --mcp-config .chat/mcp.json \
    --append-system-prompt "You are the lead of the DEV Factory team described in CLAUDE.md. Always speak ${SPEAK}; write files in English." \
    "${args[@]}" || rc=$?
  # The page's "Update now": the Lead was stopped on purpose. Update, then open the team again with the same session (the Manager takes over from here).
  if [ -f .chat/update.request ]; then
    kill "$WEB_PID" 2>/dev/null || true
    exec "$PY" web/self_update.py run --here "$HERE"
  fi
  # The page's "Restart team" button leaves a flag and stops this Claude session: open the same session again, with its history and without any question.
  if [ ! -f .chat/restart ]; then
    # That session could not be opened again (Claude Code failed at once): start a fresh one instead of closing the team.
    if [ "$RESTARTED" = "1" ] && [ "$rc" -eq 1 ] && [ $((SECONDS - began)) -lt 15 ]; then
      say "The earlier session could not be opened again: starting a new one." "Không mở lại được phiên cũ: đang mở phiên mới." "前のセッションを再開できないため、新しいセッションを始めます。"
      rm -f .chat/lead-session.txt
      RESTARTED=0; rc=0; args=("/run-team"); continue
    fi
    break
  fi
  rm -f .chat/restart
  rc=0
  sid="$(lead_session)"
  if [ -n "$sid" ]; then args=(--resume "$sid" "$RESUME_PROMPT"); RESTARTED=1; fi
  say "Restarting the team..." "Đang khởi động lại team..." "チームを再起動しています..."
done
exit "$rc"
