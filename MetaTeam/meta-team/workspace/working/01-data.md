# 01-data.md: Dữ liệu đánh giá dev-factory (evaluation 20261218-1540-dev-factory)

Nguồn chính: `/Users/lift/.claude/agent-team/teams/meta-team/workspace/input/team-tasks.json` (530KB, đọc bằng Grep và đọc theo offset). Phạm vi theo `/Users/lift/.claude/agent-team/teams/meta-team/workspace/working/00-scope.md`. Đây là tóm tắt dữ liệu, không có điểm số hay nhận xét.

## 1. Dữ liệu có sẵn

### 1.1 team-tasks.json (nhật ký hoạt động)
- Đường dẫn: `workspace/input/team-tasks.json`, dòng 2–21 là `export_info`.
- Team: `dev-factory`. Xuất lúc 2026-12-18T15:35:22+07:00. `total_tasks` = 12, `format_version` = 1.0.
- Ghi rõ trong `data_notes` (dòng 9–20): chỉ là hoạt động, không có điểm, đánh giá, xếp hạng hay nhận xét. Nội dung và kết quả của tool call không được ghi. Lý luận của Agent không được ghi. Text tin nhắn trực tiếp giữa các Agent là `null`.
- Cấu trúc mỗi task (12 task, `team_task_id` tại dòng 24, 1258, 1721, 1971, 2817, 4783, 5000, 6454, 7127, 8470, 9232, 14165):
  - `time`, `participants` (số action và `tools_used` theo từng Agent), `workflow.order_of_work`, `mcp` (`servers_used`, `access_events`, `granted_at_export`), `coordination` (`handoffs`, `messages`, `dispatch_records`), `shared_resources`, `agent_tasks` (mỗi task có `execution_process`), `kept_until`.
- Ngày ghi nhận: 2026-12-18 (các task từ khoảng 13:29 đến 15:30). `kept_until` là 2027-01-17 (30 ngày sau hoạt động cuối).
- Tên Agent có trong dữ liệu (xác nhận theo `agent_id`): `lead` (Minh Duc), `qa-validator` (Thao), `dispatcher` (Quan), `research-agent`, `team-architect`, `skill-engineer`, `backend-engineer`, `release-engineer`. `frontend-engineer` và `mcp-curator` chỉ xuất hiện trong `granted_at_export`.
- Tên task: `task_name` đôi khi khác `original_request` hoặc bị cắt ngắn (ví dụ task_1797577082299 và task_1797575355668). Tên "tiếp tục Meta Team" và "tiếp tục Meta-Team" khác nhau về dấu gạch nối.
- Thời lượng task cấp team và cấp `agent_tasks` không khớp hoàn toàn (ví dụ task "leader chạy lệnh đi": 649 giây ở cấp team, các `agent_tasks` ghi 221, 548, 312, 648 giây). Đây là dữ liệu gốc, chưa phân tích.
- Dữ liệu MCP: task đầu tiên (dòng 102–103) có `servers_used: []` và `access_events: []`. Các sự kiện `granted_at_export` ghi trạng thái `connected`, `by: user` (ví dụ dòng 106–112, playwright, context7, fetch, github, blender, sentry).

### 1.2 Cấu hình và file Team (đường dẫn `/Users/lift/.claude/agent-team/teams/dev-factory/releases/1.0.0/`)
Chỉ liệt kê tên, chưa mở nội dung cấu hình.
- Tài liệu: `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/TEAM_STRUCTURE.md`, `docs/WORKFLOW.md`, `docs/diagrams/organization.mmd`, `docs/diagrams/permissions.mmd`, `context/` (6 file: claude-docs, deletion, lead-manual, memory, reporting, security).
- Metadata: `manifest.json`, `version.json`, `.github/workflows/team-ci.yml`, `.gitignore`.
- Cấu hình: `config/` gồm `allowed_paths.json`, `defaults.json`, `mcp-catalog.json`, `model-policy.json`, `roster.json`. Thêm `team.settings.json` tại `.claude/team.settings.json`.
- MCP: `mcp/permissions.json`, `mcp/servers.json`.
- Scripts (9 file trong `scripts/`): `generate_diagrams.py`, `generate_team.py`, `mcp_broker.py`, `roster.py`, `staff_profiles.py`, `team_dispatch.py`, `team_id.py`, `team_memory.py`, `validate_team.py`, `voice_cast.py`.
- Agent definitions (10 file trong `.claude/agents/`): backend-engineer, dispatcher, frontend-engineer, mcp-curator, qa-validator, release-engineer, research-agent, skill-engineer, staff-creator, team-architect.
- Skill (16 thư mục có `SKILL.md` trong `.claude/skills/`): agent-authoring, agent-skill-validation, cost-and-access, mcp-curation, role-research, role-skill-design, run-team, runtime-integration, skill-authoring, staff-design, team-architecture, team-brief, team-orchestration, team-packaging, team-ui-development (kèm `references/3d-and-design.md`), work-dispatch.
- Hooks (12 file trong `.claude/hooks/`): `_common.py`, audit_log, check_deliverable, guard_bash, guard_config, guard_grants, guard_mcp, guard_model, guard_paths, guard_read_size, permission_bridge, usage_watch.
- Khác: `run-team.sh`, `runtime/requirements.lock`, `setup/` (4 file), `web/` (gồm `server.py`, `chat.py`, `config.py`, `permissions.py`, `self_update.py`, `task_export.py`, `tts.py`, `updates.py`, các file edit, và `static/`), `voice/` (voice_ja.py, voice_vi.py), `tools/avatars/` (nhiều file Python và build), `templates/team/` (9 file), `workflows/` (6 file), `results/memory/MEMORY.md`.
- Tests (ước lượng từ tên file, không đọc nội dung): khoảng 45 file trong `tests/` gồm `agents/`, `integration/`, `security/`, `skills/` (cases.json và expected-results.md), và các test cấp gốc.

### 1.3 Profile và session
- `/Users/lift/.claude/agent-team/teams/dev-factory/profiles/1.0.0-a7f9d7c26056/inventory.json`: 1 file. Có `acl` (lead, teammates), `digest`, `mapping_verified: false`, `note` ghi "Discovery/invocation/ACL enforcement in Claude Code is NOT_RUN (P0 PoC)", `release: 1.0.0`, `skills` (mỗi mục có id, owner, path, sha256).
- `/Users/lift/.claude/agent-team/teams/dev-factory/data/sessions/`: 42 file `*.json` (chỉ đếm và đặt tên, không mở nội dung).

## 2. Dữ liệu thiếu hoặc không được ghi nhận
- Trạng thái (`status`) của `agent_tasks` là `null` (ví dụ dòng 536, 944, 1129). Không có trạng thái kết quả cho bất kỳ task nào.
- Mô tả (`description`) là `null` ở các `agent_tasks` đã xem.
- Nguyên nhân lỗi, cách xử lý lỗi và kết quả không được hệ thống ghi nhận (`data_notes`, dòng 14).
- Nội dung tham số và output của tool call không được ghi (`data_notes`, dòng 11).
- Nội dung tin nhắn trực tiếp giữa Agent là `null` (dòng 13, 16).
- Không có điểm, đánh giá hay kết quả kiểm thử trong team-tasks.json (dòng 10).
- Không có nội dung của `config/`, `mcp/`, `team.settings.json`, `inventory.json` chi tiết và `data/sessions/*.json` trong phạm vi lần đọc này. Chỉ có tên và số lượng.
- Trạng thái phê duyệt thực tế của ACL và discovery Skill: `NOT_RUN` (inventory.json, dòng 80). `mapping_verified` là `false`.
- Không có tài liệu hay log chứng minh kết quả đầu ra (file output sản phẩm) của các task. Chỉ có tên file ghi (`files.written`, không rõ tạo mới hay ghi đè).
- Không có dữ liệu so sánh chuẩn (benchmark) hay phiên bản trước để đối chiếu.

## 3. Chuyên môn cần thiết
Dựa trên các file đã liệt kê:
1. Thiết kế và điều phối đa Agent (vai trò lead, dispatcher, handoff, ACL) để phân tích `team-tasks.json` và `docs/WORKFLOW.md`.
2. Prompt và thiết kế Agent/Skill (agent-authoring, skill-authoring, role-skill-design) để đọc `.claude/agents/` và `.claude/skills/`.
3. Bảo mật và quyền Claude Code (hooks guard_*, permission_bridge, `config/allowed_paths.json`, `mcp/permissions.json`, `context/security.md`).
4. MCP và tích hợp công cụ (`mcp/servers.json`, `config/mcp-catalog.json`, `scripts/mcp_broker.py`).
5. Quản lý chi phí và mô hình (`config/model-policy.json`, `hooks/usage_watch.py`, `hooks/guard_model.py`, skill cost-and-access).
6. Backend Python và web (`web/server.py`, `scripts/`, `setup/`, `runtime/requirements.lock`).
7. QA và kiểm thử (`tests/`, `.github/workflows/team-ci.yml`, skill agent-skill-validation).
8. Phát hành và đóng gói (`manifest.json`, `version.json`, `CHANGELOG.md`, team-packaging).
9. Frontend và 3D (`web/static/`, `tools/avatars/`, skill team-ui-development). Cần xác nhận có thuộc phạm vi đánh giá hay không.
10. Giọng nói và đa ngôn ngữ (`voice/voice_ja.py`, `voice/voice_vi.py`, `languages/`). Cần xác nhận có thuộc phạm vi hay không.

Specialist-builder cần được báo về mục 1, 2 và 3 trước. Các mục 9 và 10 chỉ cần khi Leader xác nhận chúng nằm trong phạm vi.

## 4. Ghi chú nguồn
- Bộ dữ liệu này không chứa thông tin đăng nhập, khóa hay token đã biết. Các trường bị che đã được thay bằng `[masked]` trong export (`data_notes`, dòng 18).
- Không đọc file `.env` hoặc file bí mật nào.
