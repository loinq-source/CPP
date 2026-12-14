# Workflow: research-role

1. Lead giao: role ID, brief, nguồn được phép, quyền web (có/không).
2. research-agent chạy `role-research` → `sources.json`, `findings.md`, `docs/roles/<role>.md`.
3. Mâu thuẫn/không đủ nguồn → NEED_CONFIRM hoặc BLOCKED, trả Lead.
4. Lead review: mỗi kết luận quan trọng phải có nguồn hoặc nhãn giả định. Không đạt → CHANGES_REQUESTED.
5. Người dùng/Lead duyệt role spec trước khi sang create-agent.

## Biến thể: đề xuất cả Team (ví dụ team BA)
1. Lead giao loại Team + brief + quyền web. research-agent đọc `context/claude-docs.md` và tài liệu chính thức, rồi viết `results/research/team-<loại>/blueprint.md` (thành viên, Skill, MCP, hook chặn file nguy hiểm, luồng phối hợp, nguồn).
2. Lead duyệt blueprint (mỗi kết luận có nguồn hoặc nhãn `assumed`); chưa đạt → CHANGES_REQUESTED.
3. Chỉ khi Lead duyệt, Lead giao blueprint cho dispatcher để phân công, chọn model rẻ nhất đủ dùng và mở quyền từng thành viên.
