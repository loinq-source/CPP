# dev-factory (source canonical)

DEV Team — Team Builder: 1 Main Session (Team Lead) + 8 teammate (7 chuyên môn + 1 điều phối viên). Tạo Team mới: research → Agent → Skill → QA → source/package.

- Lead: `CLAUDE.md` + `.claude/skills/run-team/SKILL.md` (không có `agents/leader/`).
- Teammate: `.claude/agents/<id>.md`, Skill tại `.claude/skills/<skill>/SKILL.md`.
- Lead Skill (Team-scoped): `.claude/skills/team-brief`, `.claude/skills/team-orchestration`.
- Kiểm tra tĩnh: `python scripts/validate_team.py .`
- Trạng thái: seed P1, chưa runtime-verified, chưa phát hành.
