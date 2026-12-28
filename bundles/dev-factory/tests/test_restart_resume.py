"""The start loop of run-team.sh (the real text of the script, a stand-in `claude`): "Restart team" goes on with the running session."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [p for p in (ROOT / "run-team.sh", ROOT / "templates" / "team" / "run-team.sh") if p.is_file()]

HARNESS = r'''
set -euo pipefail
mkdir -p .chat
say() { :; }; write_mcp_config() { echo '{}' > .chat/mcp.json; }
PERM_MODE=auto; SPEAK=x; WEB_PID=0; PY=false; HERE=.; ADD_DIR=(); PROJ_NOTE=""; n=0
claude() {
  local a p="" id=none last="${*: -1}"
  for a in "$@"; do [ "$p" = "--resume" ] && id="$a"; p="$a"; done
  n=$((n + 1)); [ "$last" = "$RESUME_PROMPT" ] && last=PROMPT
  echo "$id:$last" >> calls; step
}
restart() { : > .chat/restart; return 143; }
'''


def run(script: Path, step: str) -> tuple[list[str], int]:
    text = script.read_text(encoding="utf-8")
    prompt = next(x for x in text.splitlines() if x.startswith("RESUME_PROMPT="))
    loop = text[text.index("lead_session() {"):text.index("\ndone\n", text.index("lead_session() {")) + 6]
    with tempfile.TemporaryDirectory() as d:
        code = HARNESS + prompt + "\nstep() { " + step + "; }\nargs=(\"/run-team\")\n" + loop + 'exit "$rc"\n'
        r = subprocess.run(["bash", "-c", code], cwd=d, capture_output=True, text=True, timeout=30)
        calls = Path(d) / "calls"
        return calls.read_text(encoding="utf-8").split("\n")[:-1] if calls.exists() else [r.stderr], r.returncode


@unittest.skipIf(os.name == "nt", "run-team.sh is a bash script")
class TestRestartResume(unittest.TestCase):
    def check(self, step, calls, rc):
        for s in SCRIPTS:
            with self.subTest(script=str(s.relative_to(ROOT))):
                self.assertEqual(run(s, step), (calls, rc))

    def test_each_restart_goes_on_with_the_running_session(self):
        self.check('[ "$n" -ge 3 ] || { echo "session-000$n" > .chat/lead-session.txt; restart; }',
                   ["none:/run-team", "session-0001:PROMPT", "session-0002:PROMPT"], 0)

    def test_a_session_that_cannot_be_opened_gives_a_new_one_once(self):
        self.check('case "$n" in 1) echo gone-session > .chat/lead-session.txt; restart ;; *) return 1 ;; esac',
                   ["none:/run-team", "gone-session:PROMPT", "none:/run-team"], 1)

    def test_no_or_a_malformed_session_id_starts_a_new_one(self):
        self.check('[ "$n" != 1 ] || restart', ["none:/run-team", "none:/run-team"], 0)
        self.check('[ "$n" != 1 ] || { echo "--bad; x" > .chat/lead-session.txt; restart; }', ["none:/run-team", "none:/run-team"], 0)

    def test_the_team_ends_as_before_without_a_restart(self):
        self.check("return 0", ["none:/run-team"], 0)
        self.check("return 1", ["none:/run-team"], 1)
        self.check('case "$n" in 1) echo session-0001 > .chat/lead-session.txt; restart ;; *) return 130 ;; esac',      # Ctrl+C soon after a restart
                   ["none:/run-team", "session-0001:PROMPT"], 130)


if __name__ == "__main__":
    unittest.main()
