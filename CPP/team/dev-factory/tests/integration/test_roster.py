"""config/roster.json: the single source of the cast (factory and generated teams), its readers and its generator."""
from __future__ import annotations

import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

os.environ["AGENT_TEAM_NO_UPDATE_CHECK"] = "1"
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import chat  # noqa: E402
import generate_team  # noqa: E402
import roster  # noqa: E402
import server  # noqa: E402
import validate_team  # noqa: E402
from test_team_tools import BRIEF, mk_job, pin  # noqa: E402


def manifest_ids(root: Path) -> list[str]:
    return [a["id"] for a in json.loads((root / "manifest.json").read_text(encoding="utf-8"))["agents"]]


class TestFactoryRoster(unittest.TestCase):
    def test_roster_matches_manifest_and_language_tables(self):
        r = roster.load(ROOT)
        self.assertEqual(roster.validate(r, manifest_ids(ROOT)), [])
        for lg in roster.LANGS:
            tx = (ROOT / ".claude" / "languages" / f"{lg}.md").read_text(encoding="utf-8")
            self.assertEqual(roster.render_language(tx, r, lg), tx, lg)      # the md files are exactly what the roster renders

    def test_kinds_duties_and_fixed_voices(self):
        c = {e["id"]: e for e in roster.cast(ROOT)}
        self.assertEqual(roster.id_of_kind("dispatcher", ROOT), "dispatcher")
        self.assertEqual(roster.id_of_kind("research", ROOT), "research-agent")
        self.assertEqual(roster.id_of_duty("mcp", ROOT), "mcp-curator")
        self.assertEqual(roster.id_of_duty("staff", ROOT), "staff-creator")
        self.assertEqual(c["lead"]["voice"]["speed"], 1.25)
        self.assertEqual(c["boss"]["names"]["vi"], "Sếp tổng")

    def test_voice_tables_agree_with_the_roster(self):
        sys.path.insert(0, str(ROOT / "voice"))
        import voice_ja
        import voice_vi
        for e in roster.cast(ROOT):
            if e["kind"] == "boss":
                continue
            self.assertEqual(voice_vi.CAST[e["id"]], e["voice"]["vi"], e["id"])
            self.assertEqual(voice_ja.CAST[e["id"]], e["voice"]["ja_app"], e["id"])
            self.assertEqual(voice_ja.CAST_CORE[e["id"]], e["voice"]["ja_core"], e["id"])

    def test_chat_roster_reads_the_roster_first(self):
        self.assertEqual(chat.roster("vi")["research-agent"], "Hà")
        tmp = Path(tempfile.mkdtemp(prefix="rs-"))
        old = chat.ROOT
        try:
            (tmp / "config").mkdir()
            r = json.loads((ROOT / "config" / "roster.json").read_text(encoding="utf-8"))
            for e in r["cast"]:
                if e["id"] == "research-agent":
                    e["names"]["vi"] = "Hạnh"
            (tmp / "config" / "roster.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
            chat.ROOT = tmp
            self.assertEqual(chat.roster("vi")["research-agent"], "Hạnh")
            (tmp / "config" / "roster.json").unlink()      # no roster: the old language-file path (no md here: ids only)
            (tmp / ".claude" / "languages").mkdir(parents=True)
            (tmp / ".claude" / "agents").mkdir()
            (tmp / ".claude" / "agents" / "x.md").write_text("x")
            (tmp / ".claude" / "languages" / "vi.md").write_text("| x | Xuân | nữ | v | 1 | t | s |\n")
            self.assertEqual(chat.roster("vi"), {"lead": "lead", "x": "Xuân"})
        finally:
            chat.ROOT = old
            shutil.rmtree(tmp, ignore_errors=True)


class TestRosterEndpoint(unittest.TestCase):
    def test_api_roster_needs_the_token_and_serves_the_cast_without_voices(self):
        tmp = Path(tempfile.mkdtemp(prefix="rs-"))
        srv, tok, port = server.serve(tmp, 0, tmp / "chat")
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            def get(h):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                c.request("GET", "/api/roster", headers=h)
                r = c.getresponse()
                return r.status, r.read()
            self.assertEqual(get({})[0], 403)
            st, b = get({"X-Token": tok})
            self.assertEqual(st, 200)
            d = json.loads(b)
            self.assertEqual(d["team_id"], "dev-factory")
            self.assertEqual([e["id"] for e in d["cast"]][:2], ["boss", "lead"])
            self.assertTrue(all("voice" not in e and "seat" in e and "colour" in e for e in d["cast"]))
        finally:
            srv.shutdown()
            srv.server_close()
            shutil.rmtree(tmp, ignore_errors=True)


class TestGeneratedRoster(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gr-"))
        self.ws = self.tmp / "ws"
        self.ws.mkdir()
        self.out = self.ws / "dev-sample"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def gen(self, brief=None, roles=("backend", "frontend", "qa", "research-agent", "ops-dispatch")):
        job = mk_job(self.ws, roles=[r for r in roles if r != "ops-dispatch"])
        b = json.loads(json.dumps(brief or BRIEF))
        if "ops-dispatch" in roles:
            b["roles"] = [r if r["id"] != "dispatcher" else {"id": "ops-dispatch", "department": "quality", "kind": "dispatcher"} for r in b["roles"]]
        (self.tmp / "brief.json").write_text(json.dumps(pin(b, job)), encoding="utf-8")
        return generate_team.generate(self.tmp / "brief.json", job, self.ws, self.out)

    def test_roster_is_complete_distinct_and_matches_the_files(self):
        self.gen()
        r = roster.load(self.out)
        self.assertEqual(roster.validate(r, manifest_ids(self.out)), [])
        c = {e["id"]: e for e in r["cast"]}
        self.assertEqual([e["kind"] for e in r["cast"]].count("boss"), 1)
        self.assertEqual(c["boss"]["names"], {"en": "Boss", "vi": "Sếp tổng", "ja": "社長"})
        self.assertEqual(c["lead"]["voice"]["speed"], 1.25)
        self.assertEqual(c["lead"]["gender"], "male")
        fac = {e["kind"]: e for e in roster.cast(ROOT)}
        for kind, rid in (("dispatcher", "ops-dispatch"), ("research", "research-agent")):          # fixed voices key on kind
            self.assertEqual(c[rid]["voice"], fac[kind]["voice"])
        for lg in roster.LANGS:
            names = [e["names"][lg] for e in r["cast"]]
            self.assertEqual(len(set(names)), len(names), lg)
        voices = [c[i]["voice"]["vi"] for i in ("backend", "frontend", "qa")]
        self.assertEqual(len(set(voices)), 3)
        self.assertEqual(roster.id_of_kind("dispatcher", self.out), "ops-dispatch")
        self.assertIsNone(roster.id_of_duty("mcp", self.out))            # this team has no curator

    def test_language_files_and_chat_follow_the_roster(self):
        self.gen()
        r = roster.load(self.out)
        for lg in roster.LANGS:
            tx = (self.out / ".claude" / "languages" / f"{lg}.md").read_text(encoding="utf-8")
            self.assertIn("| backend |", tx)
            self.assertNotIn("| skill-engineer |", tx)
            self.assertNotIn("Quân 33, Phong", tx)
            ids = [ln.split("|")[1].strip() for ln in tx.splitlines() if ln.startswith("| ") and "---" not in ln and not ln.startswith("| id")]
            self.assertEqual(ids, [e["id"] for e in r["cast"] if e["kind"] != "boss"])
            self.assertEqual(roster.render_language(tx, r, lg), tx)
        old = chat.ROOT
        try:
            chat.ROOT = self.out
            self.assertEqual(chat.roster("en")["backend"], next(e["names"]["en"] for e in r["cast"] if e["id"] == "backend"))
            self.assertEqual(chat.mention("@" + next(e["names"]["vi"] for e in r["cast"] if e["id"] == "qa") + " check", "vi"), "qa")
        finally:
            chat.ROOT = old

    def test_staff_profile_and_brief_override_defaults(self):
        job = mk_job(self.ws, roles=["backend", "frontend", "qa", "research-agent"])
        sd = job / "results" / "staff" / "dev-sample"
        sd.mkdir(parents=True)
        (sd / "qa.json").write_text(json.dumps({"id": "qa", "name": "Diệp", "gender": "female", "age": 41, "language": "vi",
                                                "title": "Kiểm thử", "color": "#112233", "status": "active"}), encoding="utf-8")
        b = json.loads(json.dumps(BRIEF))
        b["roles"][0]["names"] = {"vi": "Cường"}
        (self.tmp / "brief.json").write_text(json.dumps(pin(b, job)), encoding="utf-8")
        generate_team.generate(self.tmp / "brief.json", job, self.ws, self.out)
        c = {e["id"]: e for e in roster.cast(self.out)}
        self.assertEqual((c["qa"]["names"]["vi"], c["qa"]["gender"], c["qa"]["age"], c["qa"]["colour"], c["qa"]["titles"]["vi"]),
                         ("Diệp", "female", 41, "#112233", "Kiểm thử"))
        self.assertEqual(c["backend"]["names"]["vi"], "Cường")

    def test_twelve_members_get_distinct_seats_and_names(self):
        extra = [{"id": f"worker-{i}", "department": "engineering"} for i in range(7)]
        b = {**BRIEF, "roles": BRIEF["roles"] + extra}
        roles = ["backend", "frontend", "qa", "research-agent"] + [x["id"] for x in extra]
        job = mk_job(self.ws, roles=roles)
        (self.tmp / "brief.json").write_text(json.dumps(pin(b, job)), encoding="utf-8")
        generate_team.generate(self.tmp / "brief.json", job, self.ws, self.out)       # 5 + 7 = 12 members: the limit
        r = roster.load(self.out)
        self.assertEqual(roster.validate(r, manifest_ids(self.out)), [])

    def test_mcp_catalog_roles_are_this_teams_and_never_domains_stay(self):
        self.gen()
        cat = json.loads((self.out / "config" / "mcp-catalog.json").read_text(encoding="utf-8"))
        fac = json.loads((ROOT / "config" / "mcp-catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(set(cat["roles"]), set(manifest_ids(self.out)))
        self.assertEqual(cat["never"], fac["never"])
        self.assertIn("database", cat["roles"]["backend"]["allow"])
        self.assertNotIn("database", cat["roles"]["frontend"]["allow"])
        self.assertEqual(cat["roles"]["ops-dispatch"], {"allow": [], "deny": []})
        self.assertFalse(set(cat["never"]) & {d for p in cat["roles"].values() for d in p["allow"]})

    def test_brief_mcp_override_cannot_allow_a_never_domain(self):
        b = json.loads(json.dumps(BRIEF))
        b["roles"][0]["mcp"] = {"allow": ["payments"], "deny": []}
        with self.assertRaises(generate_team.GenError):
            self.gen(b)

    def test_validator_rejects_a_roster_that_differs_from_the_agents(self):
        self.gen()
        p = self.out / "config" / "roster.json"
        r = json.loads(p.read_text(encoding="utf-8"))
        r["cast"] = [e for e in r["cast"] if e["id"] != "qa"]
        p.write_text(json.dumps(r), encoding="utf-8")
        self.assertIn("ROSTER", {e["code"] for e in validate_team.validate(self.out).errors})
        p.unlink()
        self.assertIn("ROSTER", {e["code"] for e in validate_team.validate(self.out).errors})

    def hook(self, name, ev, root):
        env = {**os.environ, "AGENT_TEAM_CHAT_DIR": str(self.tmp / "chat")}
        return subprocess.run([sys.executable, "-X", "utf8", str(root / ".claude" / "hooks" / name)], input=json.dumps(ev).encode(),
                              capture_output=True, env=env, timeout=60)

    def test_hooks_use_the_roster_kinds_in_a_generated_team(self):
        self.gen()
        bash = lambda a, c: {"tool_name": "Bash", "agent_type": a, "tool_input": {"command": c}}
        # the dispatcher is whoever has kind dispatcher
        r = self.hook("guard_grants.py", bash("ops-dispatch", "python3 scripts/team_dispatch.py status"), self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.hook("guard_grants.py", bash("ops-dispatch", "ls"), self.out)
        self.assertEqual(r.returncode, 2)
        r = self.hook("guard_grants.py", bash("backend", "python3 scripts/team_dispatch.py open --agent backend --cap bash"), self.out)
        self.assertEqual(r.returncode, 2)
        # no staff-creator and no curator here: nobody but the Lead edits staff or proposes MCP
        r = self.hook("guard_grants.py", bash("qa", "python3 scripts/staff_profiles.py list --team x"), self.out)
        self.assertEqual(r.returncode, 2)
        r = self.hook("guard_mcp.py", bash("qa", "python3 scripts/mcp_broker.py propose --agent qa --server s --why w"), self.out)
        self.assertEqual(r.returncode, 2)
        # the quality gate knows the members from the manifest
        r = self.hook("check_deliverable.py", {"teammate_name": "backend"}, self.out)
        self.assertEqual(r.returncode, 2)

    def test_factory_hooks_keep_their_old_ids(self):
        bash = lambda a, c: {"tool_name": "Bash", "agent_type": a, "tool_input": {"command": c}}
        self.assertEqual(self.hook("guard_grants.py", bash("dispatcher", "python3 scripts/team_dispatch.py status"), ROOT).returncode, 0)
        self.assertEqual(self.hook("guard_mcp.py", bash("mcp-curator", "ls"), ROOT).returncode, 2)
        self.assertEqual(self.hook("guard_mcp.py", bash("qa-validator", "python3 scripts/mcp_broker.py propose --agent a --server s --why w"), ROOT).returncode, 2)


if __name__ == "__main__":
    unittest.main()
