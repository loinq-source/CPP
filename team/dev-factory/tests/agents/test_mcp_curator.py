"""mcp-curator member: file shape like the other teammates, its own skill only, no unsafe wording, not a renamed copy of another skill."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_team as vt  # noqa: E402

AGENT = ROOT / ".claude" / "agents" / "mcp-curator.md"
SKILL = ROOT / ".claude" / "skills" / "mcp-curation" / "SKILL.md"


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[\w\-]{4,}", text.lower()))


class TestMcpCurator(unittest.TestCase):
    def test_frontmatter_matches_other_teammates(self):
        fm, body = vt.parse_frontmatter(AGENT.read_text(encoding="utf-8"))
        self.assertEqual(set(fm), {"name", "description", "tools", "skills", "model", "color"})
        self.assertEqual(fm["name"], "mcp-curator")
        self.assertEqual(fm["skills"], "mcp-curation")
        tools = [t.strip() for t in fm["tools"].split(",")]
        self.assertNotIn("Agent", tools)
        self.assertNotIn("PowerShell", tools)
        section = body.split("## Skill của bạn", 1)[1]
        self.assertEqual(set(re.findall(r"`([a-z0-9\-]+)`", section.split("Không gọi", 1)[0])), {"mcp-curation"})
        self.assertIn("Không gọi Skill của role khác", section)

    def test_skill_exists_with_required_sections(self):
        fm, body = vt.parse_frontmatter(SKILL.read_text(encoding="utf-8"))
        self.assertEqual(fm["name"], "mcp-curation")
        for h in ("## Khi dùng", "## Khi không dùng", "## Đầu vào bắt buộc", "## Các bước", "## Đầu ra", "## Xử lý lỗi", "## Hỏi / xin phép"):
            self.assertIn(h, body)

    def test_no_other_agent_mentions_the_skill_and_curator_names_no_other_skill(self):
        for f in (ROOT / ".claude" / "agents").glob("*.md"):
            if f.stem != "mcp-curator":
                self.assertNotIn("`mcp-curation`", f.read_text(encoding="utf-8").split("## Skill của bạn")[0], f.stem)
        body = AGENT.read_text(encoding="utf-8").split("## Skill của bạn")[0]
        for d in (ROOT / ".claude" / "skills").iterdir():
            if d.is_dir() and d.name not in ("mcp-curation", "run-team"):
                self.assertNotIn(f"`{d.name}`", body, d.name)

    def test_states_the_role_rule_and_the_limits(self):
        t = AGENT.read_text(encoding="utf-8") + SKILL.read_text(encoding="utf-8")
        for must in ("không cài", "chức vụ", "approve", "connected", "bí mật", "scripts/mcp_broker.py"):
            self.assertIn(must, t)
        self.assertNotIn("sudo ", t.lower())
        self.assertNotIn("dangerously-skip-permissions", t.lower())

    def test_skill_is_not_a_renamed_copy(self):
        mine = tokens(SKILL.read_text(encoding="utf-8").split("---", 2)[2])
        for p in (ROOT / ".claude" / "skills").glob("*/SKILL.md"):
            if p.parent.name in ("mcp-curation", "run-team"):
                continue
            other = tokens(p.read_text(encoding="utf-8").split("---", 2)[2])
            self.assertLess(len(mine & other) / len(mine | other), 0.6, p.parent.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
