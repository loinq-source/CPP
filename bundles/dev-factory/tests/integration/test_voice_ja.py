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
    {"name": "青山龍星", "styles": [{"name": "あまあま", "id": 15}, {"name": "ノーマル", "id": 16}]},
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
                 "qa-validator", "release-engineer", "dispatcher", "mcp-curator", "staff-creator"}
        self.assertEqual(set(voice_ja.CAST), roles)

    def test_resolve_picks_the_normal_style_and_skips_missing_characters(self):
        ids = voice_ja.resolve(voice_ja.speakers())
        self.assertEqual(ids["青山龍星"], 16)          # ノーマル, not あまあま
        self.assertEqual(ids["白上虎太郎"], 12)        # this character's plain style is ふつう
        self.assertNotIn("冥鳴ひまり", ids)            # not in this engine
        self.assertNotIn("ずんだもん", ids)            # not part of the cast

    def test_a_missing_character_falls_back_so_the_team_is_never_silent(self):
        ids = voice_ja.resolve(voice_ja.speakers())
        self.assertIsNotNone(voice_ja.voice_for(ids, "冥鳴ひまり"))
        self.assertIsNone(voice_ja.voice_for({}, "青山龍星"))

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
        self.assertIn("VOICEVOX:青山龍星", out)         # the credit line
        self.assertIn("冥鳴ひまり", out)                # reported as missing

    def test_check_fails_when_no_engine_answers(self):
        self.env["AGENT_TEAM_VOICEVOX_URL"] = "http://127.0.0.1:9"      # nothing listens on the discard port
        r = self.run_py("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not reachable", r.stderr.decode())

    def test_the_lead_is_male_and_speaks_half_again_faster(self):
        self.assertEqual(voice_ja.CAST["lead"], "青山龍星")
        self.assertTrue(voice_ja.CAST_CORE["lead"].startswith("男声"))
        self.assertEqual(voice_ja.SPEED["lead"], 1.25)
        self.assertEqual(voice_ja.clamp_speed("x"), 1.0)
        self.assertEqual(voice_ja.clamp_speed(9), 2.0)

    def test_say_writes_a_wav_file(self):
        out = Path(tempfile.mkdtemp()) / "x.wav"
        r = self.run_py("say", "lead", "おはようございます", str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(out.read_bytes().startswith(b"RIFF"))

    def test_engine_mode_follows_the_voice_protocol(self):
        lines = (json.dumps({"voice": "青山龍星", "text": "はい"}, ensure_ascii=False) + "\n" +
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


class TestPack(unittest.TestCase):
    """The offline pack (VOICEVOX Core): pins, the cast, safe unpacking, and verification of what is downloaded. No network."""

    def test_every_platform_has_pinned_files(self):
        import re
        for key, (f, sha, size) in {**{("w",) + k: v for k, v in voice_ja.PACK["wheels"].items()}, **{("o",) + k: v for k, v in voice_ja.PACK["onnxruntime"].items()}}.items():
            self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", sha), key)
            self.assertGreater(size, 1_000_000, key)
        self.assertEqual(set(voice_ja.PACK["wheels"]), set(voice_ja.PACK["onnxruntime"]))
        for f, sha, size in [voice_ja.PACK["dict"][:3]] + voice_ja.PACK["vvms"]:
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
        for label, f, size, url, sha in voice_ja.pack_plan():
            self.assertTrue(url.startswith("https://"), url)                 # only https, only the official hosts
            self.assertRegex(url, r"^https://(github\.com/VOICEVOX/|downloads\.sourceforge\.net/project/open-jtalk/)")

    def test_cast_is_five_female_five_male_and_all_different(self):
        self.assertEqual(set(voice_ja.CAST_CORE), set(voice_ja.CAST))
        voices = list(voice_ja.CAST_CORE.values())
        self.assertEqual(len(set(voices)), 10)                          # the staff-creator shares 女声1 with the skill-engineer
        self.assertEqual(sum(v.startswith("女声") for v in voices), 6)
        self.assertEqual(sum(v.startswith("男声") or v in ("玄野武宏", "剣崎雌雄") for v in voices), 5)

    def test_credit_line(self):
        self.assertEqual(voice_ja.credit_for({"女声1", "男声2"}), "VOICEVOX Nemo")
        self.assertEqual(voice_ja.credit_for({"女声1", "玄野武宏"}), "VOICEVOX Nemo, VOICEVOX:玄野武宏")

    def test_fetch_verifies_size_and_hash_and_deletes_a_wrong_file(self):
        import hashlib
        d = Path(tempfile.mkdtemp())
        src = d / "src.bin"
        src.write_bytes(b"hello pack")
        sha = hashlib.sha256(b"hello pack").hexdigest()
        voice_ja.fetch(src.as_uri(), d / "ok.bin", sha, 10)
        self.assertEqual((d / "ok.bin").read_bytes(), b"hello pack")
        with self.assertRaises(RuntimeError):
            voice_ja.fetch(src.as_uri(), d / "bad.bin", "0" * 64, 10)
        self.assertFalse((d / "bad.bin").exists())
        self.assertFalse((d / "bad.bin.part").exists())
        with self.assertRaises(RuntimeError):
            voice_ja.fetch(src.as_uri(), d / "bad2.bin", sha, 11)

    def test_safe_extract_refuses_paths_outside_and_skips_links(self):
        import io
        import tarfile
        d = Path(tempfile.mkdtemp())
        evil = d / "evil.tgz"
        with tarfile.open(evil, "w:gz") as t:
            info = tarfile.TarInfo("../escape.txt")
            info.size = 3
            t.addfile(info, io.BytesIO(b"bad"))
        with self.assertRaises(RuntimeError):
            voice_ja.safe_extract(evil, d / "out")
        self.assertFalse((d / "escape.txt").exists())
        fine = d / "fine.tgz"
        with tarfile.open(fine, "w:gz") as t:
            info = tarfile.TarInfo("lib/a.dylib")
            info.size = 2
            t.addfile(info, io.BytesIO(b"ok"))
            ln = tarfile.TarInfo("lib/link.dylib")
            ln.type = tarfile.SYMTYPE
            ln.linkname = "/etc/passwd"
            t.addfile(ln)
        voice_ja.safe_extract(fine, d / "out2")
        self.assertTrue((d / "out2" / "lib" / "a.dylib").is_file())
        self.assertFalse((d / "out2" / "lib" / "link.dylib").exists())

    def test_the_pack_is_used_when_installed_and_the_app_is_not_needed(self):
        d = Path(tempfile.mkdtemp())
        old = voice_ja.HOME
        try:
            voice_ja.HOME = d
            self.assertFalse(voice_ja.core_ready())
            (d / "core").mkdir()
            (d / "core" / "installed.json").write_text("{}")
            (d / "venv" / "bin").mkdir(parents=True)
            (d / "venv" / "bin" / "python").write_text("")
            self.assertTrue(voice_ja.core_ready())
        finally:
            voice_ja.HOME = old


if __name__ == "__main__":
    unittest.main()
