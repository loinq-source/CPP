# Workflow: create-team

Trạng thái job: DRAFT → RESEARCHING → DESIGN_REVIEW → AUTHORING → VALIDATING → SOURCE_READY (BLOCKED / CHANGES_REQUESTED / CANCELLED tại các gate).

| Bước | Chủ trì | Skill | Gate ra |
|---|---|---|---|
| 1 Brief | Lead | `team-brief` | Người dùng duyệt brief |
| 2 Cơ cấu | team-architect | `team-architecture` | Người dùng duyệt cơ cấu/quyền |
| 3 Research + Agent | research-agent | `role-research`, `agent-authoring` | Lead duyệt role spec + skill brief |
| 4 Danh mục Skill | skill-engineer | `role-skill-design` | Lead duyệt danh mục |
| 5 Viết Skill | skill-engineer | `skill-authoring` | validate_team.py đạt |
| 6 Tích hợp | backend/frontend-engineer | `runtime-integration`, `team-ui-development` (nếu brief yêu cầu) | Test của engineer có log |
| 7 QA độc lập | qa-validator | `agent-skill-validation` | Không còn FAILED/BLOCKED bắt buộc |
| 8 Bàn giao | release-engineer | `team-packaging` | Người dùng duyệt trước push/merge/release/cài |
| (suốt job) Điều phối | dispatcher | `work-dispatch`, `cost-and-access` | Bảng phân công + model + quyền được Lead duyệt; hồ sơ `results/dossier-<job>.md` nộp Lead trước bàn giao |

Quy tắc: Lead điều phối bằng `team-orchestration`; lỗi trả đúng role; không role nào tự duyệt sản phẩm của mình; checkpoint sau mỗi gate; SOURCE_READY không đồng nghĩa runtime verified/published/installed.
