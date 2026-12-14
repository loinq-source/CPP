"""voice_ja.py talks to a VOICEVOX engine on this computer. Here the engine is a fake HTTP server on 127.0.0.1 (no real VOICEVOX,
no network): it checks the character lookup, the two-step synthesis, the loopback-only rule and the engine protocol."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VOICE = ROOT / "voice" / "voice_ja.py"
sys.path.insert(0, str(ROOT / "voice"))
import voice_ja  # noqa: E402

SPEAKERS = [
    {"name": "九州そら", "styles": [{"name": "あまあま", "id": 15}, {"name": "ノーマル", "id": 16}]},
    {"name": "白上虎太郎", "styles": [{"name": "ふつう", "id": 12}, {"name": "わーい", "id": 32}]},
    {"name": "ずんだもん", "styles": [{"name": "ノーマル", "id": 3}]},
]
SEEN = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/version":
            self._send(b'"0.99.0"')
        elif self.path == "/speakers":
            self._send(json.dumps(SPEAKERS, ensure_ascii=False).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n)
        if self.path.startswith("/audio_query"):
            SEEN.append(("audio_query", self.path))
            self._send(json.dumps({"query": "ok"}).encode())
        elif self.path.startswith("/synthesis"):
            SEEN.append(("synthesis", self.path, json.loads(body)))
            self._send(b"RIFF....WAVEfake", "audio/wav")
        else:
            self.send_error(404)


class TestVoiceJa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        SEEN.clear()
        self.env = {**os.environ, "AGENT_TEAM_VOICEVOX_URL": self.url}
        os.environ["AGENT_TEAM_VOICEVOX_URL"] = self.url

    def run_py(self, *args, stdin=None):
        return subprocess.run([sys.executable, "-I", str(VOICE), *args], input=stdin, capture_output=True, env=self.env, timeout=30)

    def test_cast_covers_every_teammate_and_the_lead(self):
        roles = {"lead", "research-agent", "skill-engineer", "team-architect", "backend-engineer", "frontend-engineer",
                 "qa-validator", "release-engineer", "dispatcher", "mcp-curator"}
        self.assertEqual(set(voice_ja.CAST), roles)

    def test_resolve_picks_the_normal_style_and_skips_missing_characters(self):
        ids = voice_ja.resolve(voice_ja.speakers())
        self.assertEqual(ids["九州そら"], 16)          # ノーマル, not あまあま
        self.assertEqual(ids["白上虎太郎"], 12)        # this character's plain style is ふつう
        self.assertNotIn("冥鳴ひまり", ids)            # not in this engine
        self.assertNotIn("ずんだもん", ids)            # not part of the cast

    def test_a_missing_character_falls_back_so_the_team_is_never_silent(self):
        ids = voice_ja.resolve(voice_ja.speakers())
        self.assertIsNotNone(voice_ja.voice_for(ids, "冥鳴ひまり"))
        self.assertIsNone(voice_ja.voice_for({}, "九州そら"))

    def test_synthesis_is_two_steps_with_the_style_id(self):
        wav = voice_ja.synth("こんにちは", 16)
        self.assertTrue(wav.startswith(b"RIFF"))
        self.assertEqual([s[0] for s in SEEN], ["audio_query", "synthesis"])
        self.assertIn("speaker=16", SEEN[0][1])
        self.assertIn("%E3%81%93", SEEN[0][1])        # the text is URL-encoded
        self.assertEqual(SEEN[1][2], {"query": "ok"})  # the query goes back unchanged

    def test_empty_text_makes_no_sound_and_no_request(self):
        self.assertEqual(voice_ja.synth("   ", 16), b"")
        self.assertEqual(SEEN, [])

    def test_only_this_computer_is_accepted(self):
        for bad in ("http://example.com:50021", "https://127.0.0.1:50021", "http://192.168.1.5:50021", "http://127.0.0.1.evil.com:50021"):
            os.environ["AGENT_TEAM_VOICEVOX_URL"] = bad
            with self.assertRaises(ValueError, msg=bad):
                voice_ja.base_url()
        os.environ["AGENT_TEAM_VOICEVOX_URL"] = "http://localhost:50021"
        self.assertEqual(voice_ja.base_url(), "http://localhost:50021")

    def test_check_command_reports_credit_and_missing_voices(self):
        r = self.run_py("check")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout.decode()
        self.assertIn("0.99.0", out)
        self.assertIn("VOICEVOX:九州そら", out)         # the credit line
        self.assertIn("冥鳴ひまり", out)                # reported as missing

    def test_check_fails_when_no_engine_answers(self):
        self.env["AGENT_TEAM_VOICEVOX_URL"] = "http://127.0.0.1:9"      # nothing listens on the discard port
        r = self.run_py("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not reachable", r.stderr.decode())

    def test_say_writes_a_wav_file(self):
        out = Path(tempfile.mkdtemp()) / "x.wav"
        r = self.run_py("say", "lead", "おはようございます", str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(out.read_bytes().startswith(b"RIFF"))

    def test_engine_mode_follows_the_voice_protocol(self):
        lines = (json.dumps({"voice": "九州そら", "text": "はい"}, ensure_ascii=False) + "\n" +
                 json.dumps({"voice": "ずんだもん", "text": "x"}, ensure_ascii=False) + "\n").encode()
        r = self.run_py(stdin=lines)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout
        self.assertTrue(out.startswith(b"ready\n"))
        rest = out[len(b"ready\n"):]
        n, _, rest = rest.partition(b"\n")
        self.assertEqual(int(n), len(b"RIFF....WAVEfake"))
        self.assertTrue(rest.startswith(b"RIFF"))
        tail = rest[int(n):]
        self.assertEqual(tail, b"0\n")                 # a voice that is not in the cast: no sound, no error


if __name__ == "__main__":
    unittest.main()
