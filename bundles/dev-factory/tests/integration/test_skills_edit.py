"""Editing and adding Skills from the page: what is allowed, what is refused, and that nothing outside the Skill files can change."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "web"))
import skills_edit as se  # noqa: E402

DESC = "Mô tả đủ dài để qua kiểm tra: dùng khi người dùng cần báo cáo tuần và không dùng cho việc khác."


def skill_text(name="weekly-report", desc=DESC, extra_fm="", body_extra=""):
    secs = "\n".join(f"## {s}\n- nội dung cho {s}\n" for s in se.SECTIONS)
    return f"---\nname: {name}\ndescription: {desc}\n{extra_fm}---\n\n# {name}\n\n{secs}{body_extra}"


class TestSkillsEdit(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="se-"))
        self.root, self.chat = self.tmp / "proj", self.tmp / "proj" / ".chat"
        (self.root / ".claude" / "agents").mkdir(parents=True)
        (self.root / ".claude" / "agents" / "qa-validator.md").write_text(
            "---\nname: qa-validator\ndescription: x\ntools: Read\nskills: alpha-skill\nmodel: inherit\n---\nbody\n", encoding="utf-8")
        (self.root / ".claude" / "agents" / "plain-agent.md").write_text("---\nname: plain-agent\ntools: Read\n---\nbody\n", encoding="utf-8")
        for n in ("alpha-skill", "run-team"):
            d = self.root / ".claude" / "skills" / n
            d.mkdir(parents=True)
            (d / "SKILL.md").write_text(skill_text(n), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_save_backs_up_and_records_the_edit(self):
        new = skill_text("alpha-skill", body_extra="\n## Ghi chú\nthêm\n")
        r = se.save(self.root, self.chat, "alpha-skill", new)
        self.assertEqual(r["text"], new)
        self.assertEqual(len([f for f in (self.chat / "skill-backups").rglob("*") if f.is_file()]), 1)
        d = json.loads((self.chat / "user-edits.json").read_text())
        self.assertIn(".claude/skills/alpha-skill/SKILL.md", d["files"])

    def test_refusals(self):
        bad = {
            "extra fields": skill_text("alpha-skill", extra_fm="allowed-tools: Bash\n"),
            "wrong name": skill_text("other-name"),
            "short description": skill_text("alpha-skill", desc="quá ngắn"),
            "missing section": skill_text("alpha-skill").replace("## Đầu ra", "## Khác"),
            "inline command": skill_text("alpha-skill", body_extra="\n## Ghi chú\nrun !`ls`\n"),
            "secret": skill_text("alpha-skill", body_extra="\n## Ghi chú\nAKIAABCDEFGHIJKLMNOP\n"),
            "todo": skill_text("alpha-skill", body_extra="\n## Ghi chú\nTODO later\n"),
            "no frontmatter": "# only a title\n",
            "huge": skill_text("alpha-skill", body_extra="\n## Ghi chú\n" + "x" * 40000),
        }
        for label, text in bad.items():
            with self.assertRaises(se.SkillError, msg=label):
                se.save(self.root, self.chat, "alpha-skill", text)
        with self.assertRaises(se.SkillError):
            se.save(self.root, self.chat, "run-team", skill_text("run-team"))       # locked
        with self.assertRaises(se.SkillError):
            se.save(self.root, self.chat, "../etc", skill_text("alpha-skill"))     # unknown name
        self.assertEqual((self.root / ".claude/skills/alpha-skill/SKILL.md").read_text(encoding="utf-8"), skill_text("alpha-skill"))

    def test_create_adds_the_skill_to_the_member_only(self):
        se.create(self.root, self.chat, "qa-validator", "weekly-report", skill_text())
        self.assertTrue((self.root / ".claude/skills/weekly-report/SKILL.md").is_file())
        self.assertIn("skills: alpha-skill, weekly-report", (self.root / ".claude/agents/qa-validator.md").read_text(encoding="utf-8"))
        self.assertEqual(se.owners(self.root, "weekly-report"), ["qa-validator"])
        se.create(self.root, self.chat, "plain-agent", "second-skill", skill_text("second-skill"))
        self.assertIn("skills: second-skill", (self.root / ".claude/agents/plain-agent.md").read_text(encoding="utf-8"))
        d = json.loads((self.chat / "user-edits.json").read_text())["files"]
        self.assertIn(".claude/agents/qa-validator.md", d)

    def test_create_refusals(self):
        for agent, name in (("nobody", "good-name"), ("qa-validator", "Bad_Name"), ("qa-validator", "../escape"), ("qa-validator", "ab"),
                            ("qa-validator", "alpha-skill"), ("qa-validator", "run-team")):
            with self.assertRaises(se.SkillError, msg=f"{agent} {name}"):
                se.create(self.root, self.chat, agent, name, skill_text(name))
        self.assertFalse((self.root / ".claude/skills/good-name").exists())

    def test_links_are_refused(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "SKILL.md").write_text(skill_text("alpha-skill"), encoding="utf-8")
        d = self.root / ".claude" / "skills" / "alpha-skill"
        shutil.rmtree(d)
        d.symlink_to(outside)
        with self.assertRaises(se.SkillError):
            se.save(self.root, self.chat, "alpha-skill", skill_text("alpha-skill", body_extra="\n## Ghi chú\nx\n"))
        self.assertNotIn("Ghi chú", (outside / "SKILL.md").read_text(encoding="utf-8"))

    def test_the_real_skills_of_the_team_pass_the_same_rules(self):
        """The rules must not reject what the team already ships (the form is built from these files)."""
        bad = []
        for p in sorted((ROOT / ".claude" / "skills").glob("*/SKILL.md")):
            if p.parent.name in se.LOCKED:
                continue
            try:
                se.validate(p.parent.name, p.read_text(encoding="utf-8"))
            except se.SkillError as e:
                bad.append((p.parent.name, str(e)))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
