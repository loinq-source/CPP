# Chuẩn Claude dùng trong Factory (tham chiếu nội bộ)

Trạng thái: **cần xác minh theo version thực tế** (Claude Code 2.1.345 trên máy phát triển). Dưới đây là điều R06 yêu cầu kiểm chứng, không phải khẳng định đã thực nghiệm.

| Chủ đề | Nguồn | Trạng thái |
|---|---|---|
| Native Agent Teams: chỉ interactive session; một team/session; teammate không tạo teammate | S1 agent-teams | NEED_VERIFY (PoC P0) |
| Trường `skills` của subagent không preload cho native teammate | S1 | NEED_VERIFY; không dùng làm bằng chứng ACL |
| Agent file: frontmatter `name`, `description` | S2 sub-agents | NEED_VERIFY ở version đích |
| Skill: thư mục có `SKILL.md`, YAML `name`/`description`; file phụ không tự nạp | S3 skills, S8 | NEED_VERIFY |
| `allowed-tools` của Skill không phải hàng rào chặn tool | S3 | Không coi là enforcement |
| Settings/permissions: deny rule chỉ là lớp phụ; cần sandbox OS | S4, S5 | NEED_VERIFY (P0) |
| Hooks: event/schema theo version | S6 | NEED_VERIFY |

Quy tắc dự án: không dùng field frontmatter chưa kiểm chứng; không dùng `claude -p`/SDK để giả lập native team; không bypass permission.
