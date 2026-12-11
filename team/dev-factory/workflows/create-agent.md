# Workflow: create-agent

1. Đầu vào: role spec đã duyệt + evidence.
2. research-agent chạy `agent-authoring` → `.claude/agents/<role>.md`, `docs/skill-briefs/<role>.md`.
3. Kiểm tra: frontmatter chỉ field đã kiểm chứng; không `leader`; tên không trùng.
4. QA chạy validator; Lead duyệt; chuyển skill brief cho skill-engineer.
