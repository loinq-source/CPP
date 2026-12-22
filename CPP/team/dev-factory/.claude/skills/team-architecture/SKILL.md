---
name: team-architecture
description: Thiết kế cơ cấu Team đầu ra gồm bộ phận, role, manifest, workflow, ma trận quyền, runtime plan và hợp đồng tích hợp từ brief đã duyệt. Dùng ở giai đoạn thiết kế và tích hợp của job.
---

# team-architecture

## Khi dùng
- Brief đã duyệt và cần cơ cấu Team, manifest, workflow, capability matrix.

## Khi không dùng
- Chưa có brief; chỉ cần sửa text một role; triển khai code chi tiết.

## Đầu vào bắt buộc
`docs/brief.md` và `brief.json` đã duyệt, cùng `results/research/team-<loại>/blueprint.md` đã được Lead duyệt; ràng buộc runtime (interactive native hay supervisor); giới hạn tool/MCP.

## Các bước
1. Cơ cấu gồm **thành viên cốt lõi** (Boss là người dùng, Lead là main session không có file Agent, `dispatcher`, và một thành viên `research`) cộng các role chuyên môn mà lĩnh vực trong brief thực sự cần (tối đa 12 thành viên; không thêm người trùng việc, không ép đủ số lượng). Với mỗi role ghi lý do tồn tại, lấy từ `brief.json` và blueprint đã duyệt (mục 2 của blueprint phải khớp `brief.roles`). Nhóm thành bộ phận chỉ khi có ý nghĩa tổ chức — bộ phận không phải native team lồng.
2. Xác định đúng **một** Main Session Lead (`team_lead.kind = main-session`); không tạo `agents/leader/`; `agents[]` chỉ gồm teammate.
3. Viết `manifest.json`: id, version, kind `generated-team`, provenance (factory, job), departments, agents, dependency, validation `NOT_RUN`.
4. Viết capability matrix: role → Skill, tool, MCP, đường dẫn đọc/ghi; mặc định deny, cấp tối thiểu có lý do.
5. Viết `workflows/*.md`: luồng, gate duyệt, ai review ai, điều kiện BLOCKED.
6. Viết runtime plan: số teammate đồng thời, checkpoint, ngân sách; ghi rõ yêu cầu interactive CLI cho native và phương án thay thế phải được người dùng duyệt.
7. Tạo `docs/TEAM_PERMISSIONS.md` và dữ liệu cho `generate_diagrams.py`.
8. Đánh dấu rõ điểm cần người dùng duyệt (side effect, quyền, chi phí).

## Đầu ra
`manifest.json`, `workflows/`, `docs/TEAM_STRUCTURE.md`, `docs/TEAM_WORKFLOW.md`, `docs/TEAM_PERMISSIONS.md`.

## Xử lý lỗi
- Yêu cầu cần nested native team → từ chối, đề xuất Team độc lập chạy phiên riêng.
- Brief xung đột với giới hạn quyền → BLOCKED kèm lựa chọn tối thiểu.

## Hỏi / xin phép
Xin Lead/người dùng duyệt cơ cấu trước khi chuyển sang tạo Agent/Skill.
