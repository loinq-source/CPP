"""Agent/Skill content tests: ownership, uniqueness, no copy-pasted skills (FAC-05), role isolation wording (ACL-01 static)."""
from __future__ import annotations

import json
import re
import sys
import unittest
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_team as vt  # noqa: E402

TEAMMATES = ["research-agent", "skill-engineer", "team-architect", "backend-engineer",
             "frontend-engineer", "qa-validator", "release-engineer"]


def skills_of(agent: str) -> list[str]:
    d = ROOT / "agents" / agent / "skills"
    return sorted(x.name for x in d.iterdir() if (x / "SKILL.md").is_file()) if d.is_dir() else []


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w\-]{4,}", text.lower()))


class TestAgents(unittest.TestCase):
    def test_exactly_seven_and_each_has_skills(self):
        self.assertEqual(sorted(d.name for d in (ROOT / "agents").iterdir() if d.is_dir()), sorted(TEAMMATES))
        for a in TEAMMATES:
            self.assertTrue(skills_of(a), a)

    def test_frontmatter_only_verified_fields(self):
        for a in TEAMMATES:
            fm, _ = vt.parse_frontmatter((ROOT / "agents" / a / "AGENT.md").read_text(encoding="utf-8"))
            self.assertEqual(set(fm), {"name", "description"}, a)

    def test_agent_lists_exactly_its_own_skills(self):
        for a in TEAMMATES:
            body = (ROOT / "agents" / a / "AGENT.md").read_text(encoding="utf-8")
            section = body.split("## Skill của bạn", 1)[1]
            listed = set(re.findall(r"`([a-z0-9\-]+)`", section.split("Không gọi", 1)[0]))
            self.assertEqual(listed, set(skills_of(a)), a)
            self.assertIn("Không gọi Skill của role khác", section)

    def test_no_agent_claims_another_agents_skill(self):
        owner = {s: a for a in TEAMMATES for s in skills_of(a)}
        for a in TEAMMATES:
            body = (ROOT / "agents" / a / "AGENT.md").read_text(encoding="utf-8").split("## Skill của bạn")[0]
            for s, o in owner.items():
                if o != a:
                    self.assertNotIn(f"`{s}`", body, f"{a} mentions {s}")

    def test_eleven_skills_unique_ids_lead_has_two(self):
        lead = sorted(d.name for d in (ROOT / "skills").iterdir() if d.is_dir())
        self.assertEqual(lead, ["team-brief", "team-orchestration"])
        all_ids = lead + [s for a in TEAMMATES for s in skills_of(a)]
        self.assertEqual(len(all_ids), 11)
        self.assertEqual(len(set(all_ids)), 11)

    def test_fac05_skills_are_not_renamed_copies(self):
        paths = list((ROOT / "agents").glob("*/skills/*/SKILL.md")) + list((ROOT / "skills").glob("*/SKILL.md"))
        texts = {p.parent.name: tokens(p.read_text(encoding="utf-8").split("---", 2)[2]) for p in paths}
        for (a, ta), (b, tb) in combinations(texts.items(), 2):
            jac = len(ta & tb) / len(ta | tb)
            self.assertLess(jac, 0.6, f"{a} vs {b} too similar ({jac:.2f})")

    def test_skills_forbid_unsafe_shortcuts(self):
        for p in (ROOT / "agents").glob("*/skills/*/SKILL.md"):
            t = p.read_text(encoding="utf-8").lower()
            self.assertNotIn("dangerously-skip-permissions", t.replace("--dangerously-skip-permissions", "ok"), p.name)
            self.assertNotIn("sudo ", t, p.name)

    def test_every_case_is_not_run_until_executed(self):
        for p in (ROOT / "tests" / "skills").rglob("cases.json"):
            for c in json.loads(p.read_text(encoding="utf-8")):
                self.assertEqual(c["status"], "NOT_RUN", f"{p.parent.name}/{c['id']} claims a result without evidence")

    def test_lead_docs_state_limits(self):
        t = (ROOT / "config" / "team-lead.md").read_text(encoding="utf-8")
        for needle in ("P1", "P2", "sudo", "NOT_RUN", "dữ liệu"):
            self.assertIn(needle.lower(), t.lower(), needle)


if __name__ == "__main__":
    unittest.main(verbosity=2)
