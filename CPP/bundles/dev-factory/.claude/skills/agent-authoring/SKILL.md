---
name: agent-authoring
description: Viết agent file hợp lệ cho một role từ role spec đã duyệt và tạo skill brief chuyển cho Skill Engineer. Dùng sau khi role-research hoàn tất và role spec được duyệt.
---

# agent-authoring

## Khi dùng
- Role spec đã được duyệt và cần Agent definition cùng skill brief.

## Khi không dùng
- Role spec chưa được duyệt; cần viết nội dung Skill (việc của skill-engineer); cần cấu hình runtime/manifest toàn Team (việc của team-architect).

## Đầu vào bắt buộc
`docs/roles/<role-id>.md` đã duyệt; evidence trong `research/<role-id>/`; danh sách tool/MCP được duyệt cho role; mode/phiên bản Claude đích.

## Các bước
1. Tạo `.claude/agents/<role-id>.md` với frontmatter chỉ gồm `name` (= role-id, kebab-case) và `description` (khi nào dùng, khi nào không); thêm field runtime khác chỉ nếu đã được kiểm chứng ở version đích.
2. Thân agent file: vai trò, trách nhiệm cụ thể, đầu ra, giới hạn, danh sách Skill sở hữu, ranh giới quyền. Mọi câu phải truy được về role spec hoặc brief.
3. Không đưa tool/MCP ngoài danh sách được duyệt; không viết "có thể làm mọi thứ".
4. Tạo `docs/skill-briefs/<role-id>.md`: với mỗi năng lực cần Skill ghi trigger, task mẫu, dữ liệu vào, kết quả mong đợi, edge cases, nguồn evidence liên quan.
5. Tự kiểm: tên không trùng role khác, không có `leader`, mô tả không chung chung.

## Đầu ra
`.claude/agents/<role-id>.md`, `docs/skill-briefs/<role-id>.md`.

## Xử lý lỗi
- Role spec thiếu thông tin → trả NEED_CONFIRM cho Lead, không tự bịa.
- Trùng tên với role/Skill có sẵn → đề xuất tên khác, chờ duyệt.
- Field frontmatter chưa rõ có hỗ trợ không → không dùng, ghi vào danh sách cần kiểm chứng.

## Hỏi / xin phép
Hỏi Lead trước khi thêm tool/MCP có quyền ghi, network hoặc credential cho role.
