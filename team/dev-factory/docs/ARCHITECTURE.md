# Architecture (dev-factory)

- **Main Session = Team Lead** (`CLAUDE.md` + `.claude/skills/run-team/SKILL.md`). Không phải Agent; không có `agents/leader/`.
- **7 teammate** trong `agents/`, mỗi role sở hữu Skill riêng. Lead dùng được mọi Skill cùng instance qua runtime mapping được kiểm chứng (chưa PoC).
- Team đầu ra là source độc lập, chạy phiên riêng, không nested native team.
- Enforcement quyền (sandbox, broker xóa) thuộc Manager/runtime, không thuộc prompt — xem R06 §16.
- Trạng thái hiện tại: seed P1, validator tĩnh. Runtime: NOT_RUN. Strict mode: BLOCKED cho tới khi PoC chứng minh.
