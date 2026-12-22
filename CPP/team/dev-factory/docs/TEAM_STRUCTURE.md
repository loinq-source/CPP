# Cấu trúc DEV Factory

Sơ đồ sinh tự động từ manifest: `docs/diagrams/organization.mmd`, `docs/diagrams/permissions.mmd` (chạy `python scripts/generate_diagrams.py .`).

| Thành phần | Vai trò | Skill sở hữu |
|---|---|---|
| Main Session (Team Lead), không phải Agent | Điều phối, review, tổng hợp, gate | `team-brief`, `team-orchestration` (và được gọi mọi Skill của Factory) |
| `research-agent` | Nghiên cứu chức vụ có nguồn, viết role spec + agent file + skill brief | `role-research`, `agent-authoring` |
| `skill-engineer` | Thiết kế và viết Skill kèm test case | `role-skill-design`, `skill-authoring` |
| `team-architect` | Cơ cấu, manifest, workflow, ma trận quyền | `team-architecture` |
| `backend-engineer` | Backend/runtime/setup của Team đầu ra | `runtime-integration` |
| `frontend-engineer` | UI và sơ đồ 2D/3D | `team-ui-development` |
| `qa-validator` | Review độc lập, test, báo cáo evidence | `agent-skill-validation` |
| `release-engineer` | Đóng gói, sơ đồ, tài liệu, release candidate | `team-packaging` |
| `dispatcher` | Chia việc, chọn model rẻ nhất đủ dùng, mở/đóng quyền từng người theo quyết định của Lead, nộp hồ sơ | `work-dispatch`, `cost-and-access` |

Quy tắc: không có `agents/leader/`; teammate chỉ dùng Skill của role mình; không có native team lồng nhau.
Lớp bảo vệ: hook (`.claude/hooks/`), rule (`context/`) là lớp phụ; ranh giới thật là sandbox OS và broker xóa của Manager (xem `docs/SECURITY.md` ở nhánh `main`).
