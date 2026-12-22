# Workflow: create-skill

1. skill-engineer chạy `role-skill-design` → `docs/skill-plans/<role>.md`; Lead duyệt.
2. skill-engineer chạy `skill-authoring` → `SKILL.md`, `cases.json`, `expected-results.md`; chạy validator.
3. qa-validator review độc lập (trigger dương/âm, thiếu dữ liệu, lỗi công cụ, quyền, dẫn nguồn).
4. Lỗi trả skill-engineer; lặp tới khi đạt. Test chưa chạy giữ `NOT_RUN`.
5. Skill nằm trong workspace job; không nạp vào Factory/Team sản xuất.
