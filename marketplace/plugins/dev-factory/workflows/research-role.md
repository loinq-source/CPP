# Workflow: research-role

1. Lead giao: role ID, brief, nguồn được phép, quyền web (có/không).
2. research-agent chạy `role-research` → `sources.json`, `findings.md`, `docs/roles/<role>.md`.
3. Mâu thuẫn/không đủ nguồn → NEED_CONFIRM hoặc BLOCKED, trả Lead.
4. Lead review: mỗi kết luận quan trọng phải có nguồn hoặc nhãn giả định. Không đạt → CHANGES_REQUESTED.
5. Người dùng/Lead duyệt role spec trước khi sang create-agent.
