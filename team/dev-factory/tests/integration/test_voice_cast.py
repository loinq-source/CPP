"""voice_cast.assign_cast: who speaks with which voice, for the factory and for generated teams."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "voice"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_team  # noqa: E402
import roster  # noqa: E402
import validate_team  # noqa: E402
import voice_cast  # noqa: E402
from test_team_tools import BRIEF, mk_job, pin  # noqa: E402


def fake(n: int, genders=None) -> dict:
    cast = [{"id": "boss", "kind": "boss"}, {"id": "lead", "kind": "lead"}, {"id": "dispatcher", "kind": "dispatcher"},
            {"id": "research-agent", "kind": "research"}]
    for i in range(n):
        e = {"id": f"m{i}", "kind": "member"}
        if genders:
            e["gender"] = genders[i % len(genders)]
        cast.append(e)
    return {"team_id": "t", "cast": cast}


class TestAssign(unittest.TestCase):
    def test_fixed_voices_by_kind(self):
        c = voice_cast.assign_cast(fake(2))
        self.assertEqual((c["ja_core"]["lead"], c["ja_app"]["lead"], c["speed"]["lead"]), ("男声1", "青山龍星", 1.25))
        self.assertEqual(c["ja_core"]["dispatcher"], "剣崎雌雄")
        self.assertEqual(c["ja_core"]["research-agent"], "女声2")
        self.assertNotIn("boss", c["vi"])

    def test_deterministic_and_by_gender(self):
        r = fake(4, ["female", "male"])
        self.assertEqual(voice_cast.assign_cast(r), voice_cast.assign_cast(json.loads(json.dumps(r))))
        c = voice_cast.assign_cast(r)
        self.assertEqual(c["ja_core"]["m0"], "女声1")
        self.assertEqual(c["ja_core"]["m1"], "玄野武宏")
        self.assertNotEqual(c["ja_core"]["m0"], c["ja_core"]["m2"])

    def test_wraps_with_twelve_members(self):
        c = voice_cast.assign_cast(fake(12))
        self.assertEqual(len(c["ja_core"]), 15)          # lead + dispatcher + research + 12 members
        self.assertTrue(all(v for v in c["vi"].values()))
        self.assertEqual(c["ja_core"]["m0"], c["ja_core"]["m8"])          # 4 female voices, wrapped
        self.assertTrue(set(c["ja_core"].values()) <= set(voice_cast.ALL_CORE))
        self.assertTrue(set(c["ja_app"].values()) <= set(voice_cast.ALL_APP))

    def test_credit_names_only_voices_used(self):
        c = voice_cast.assign_cast(fake(0))
        self.assertIn("VOICEVOX Nemo", c["credit"])
        self.assertIn("VOICEVOX:剣崎雌雄", c["credit"])
        self.assertNotIn("玄野武宏", c["credit"])

    def test_factory_roster_keeps_its_own_fixed_voices(self):
        c = voice_cast.assign_cast(roster.load(ROOT))
        for rid in ("lead", "research-agent", "dispatcher"):
            e = next(x for x in roster.cast(ROOT) if x["id"] == rid)
            self.assertEqual(c["ja_core"][rid], e["voice"]["ja_core"])
            self.assertEqual(c["vi"][rid], e["voice"]["vi"])


class TestGeneratedVoice(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vc-"))
        ws = self.tmp / "ws"
        ws.mkdir()
        job = mk_job(ws)
        (self.tmp / "b.json").write_text(json.dumps(pin(BRIEF, job)), encoding="utf-8")
        self.out = ws / "dev-sample"
        generate_team.generate(self.tmp / "b.json", job, ws, self.out)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_cast_json_covers_lead_and_every_agent(self):
        vc = json.loads((self.out / "voice" / "cast.json").read_text(encoding="utf-8"))
        ids = {a["id"] for a in json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))["agents"]} | {"lead"}
        for k in ("vi", "ja_core", "ja_app", "speed"):
            self.assertEqual(set(vc[k]), ids, k)
        r = {e["id"]: e for e in roster.cast(self.out)}
        for i in ids:
            self.assertEqual(r[i]["voice"]["ja_core"], vc["ja_core"][i])

    def test_validator_flags_a_missing_voice(self):
        self.assertEqual(validate_team.validate(self.out).errors, [])
        p = self.out / "voice" / "cast.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["vi"].pop("qa")
        p.write_text(json.dumps(d), encoding="utf-8")
        self.assertIn("GEN_VOICE_CAST", [e["code"] if isinstance(e, dict) else getattr(e, "code", str(e)) for e in validate_team.validate(self.out).errors])

    def test_engines_load_cast_json_and_keep_the_protocol(self):
        code = ("import sys,json;sys.path.insert(0,'voice');import voice_ja,voice_vi;"
                "print(json.dumps([sorted(voice_ja.CAST_CORE),sorted(voice_vi.CAST),voice_ja.SPEED,voice_ja.POOL_CORE[0] in voice_ja.POOL_CORE]))")
        r = subprocess.run([sys.executable, "-I", "-c", code], cwd=self.out, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        core, vi, speed, _ = json.loads(r.stdout)
        self.assertEqual(core, sorted(["lead", "backend", "frontend", "qa", "research-agent", "dispatcher"]))
        self.assertEqual(core, vi)
        self.assertEqual(speed["lead"], 1.25)

    def test_readme_lists_the_voices_used(self):
        t = (self.out / "voice" / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("skill-engineer", t)
        self.assertIn("backend", t)

    def test_factory_without_cast_json_uses_its_tables(self):
        import voice_ja
        self.assertFalse((ROOT / "voice" / "cast.json").exists())
        self.assertIn("skill-engineer", voice_ja.CAST)


if __name__ == "__main__":
    unittest.main()
