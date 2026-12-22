---
name: staff-design
description: Thiết kế và chỉnh sửa hồ sơ nhân viên của một Team (tên, giới tính, tuổi, tính cách, cách nói, ngôn ngữ, giọng nói) và tra Team đó có những ai. Dùng khi Team đầu ra cần thêm hoặc đổi nhân viên; không dùng cho skill, hook, quyền, MCP hay model.
---

# staff-design

## Khi dùng
- Lead giao một Team đầu ra cần có đội nhân viên (tạo mới) hoặc muốn đổi một người (giới tính, ngôn ngữ, giọng nói, tính cách, tên).
- Cần biết một Team đã có những ai trước khi thêm người.

## Khi không dùng
- Skill, hook, tool, quyền, MCP, model, file Agent của nhân viên: đó là cấu hình của Team, không phải việc của role này. Từ chối và chỉ sang `skill-engineer`, `team-architect`, `backend-engineer` hoặc Lead.
- Viết code, kiểm thử, đóng gói, chọn MCP, chia việc.

## Đầu vào bắt buộc
Mã Team (chữ thường, số, dấu `-`); thư mục nguồn của Team nằm trong workspace (để tra ai đang có); brief hoặc yêu cầu của người dùng về nhân viên (ngôn ngữ, số người, giới tính, giọng nói nếu có).

## Các bước
1. Tra đội hiện có: `python3 scripts/staff_profiles.py roster --source <thư mục nguồn Team>`; đọc brief và role spec của Team để hiểu mỗi vị trí.
2. Lập bảng đề xuất: mỗi vị trí một người với tên, giới tính, tuổi, chức danh, tính cách, cách nói, ngôn ngữ, giọng. Cân đối nam nữ, độ tuổi, giọng không trùng, tên dễ gọi trong ngôn ngữ đã chọn; tính cách không làm sai vai chuyên môn.
3. Tạo: `python3 scripts/staff_profiles.py create --team <id> --id <mã> --name ... --gender male|female|other --lang vi|en|ja [--age --title --personality --speech --voice-engine --voice-id --voice-speed --voice-pitch --color]`.
4. Chỉnh khi được yêu cầu: `update` chỉ những trường cần đổi; đổi ngôn ngữ thì xem lại tên và giọng cho khớp. Xem lại bằng `show`, `list`. Cho nghỉ bằng `retire`; không có lệnh xóa.
5. Báo Lead: bảng nhân viên, lựa chọn và lý do, việc chưa kiểm là NOT_RUN.

## Đầu ra
`results/staff/<team>/<id>.json` cho từng nhân viên và `results/staff-creator.md` (danh sách, lựa chọn, lý do, giọng nói đã chọn có cài được trên máy hay chưa là NOT_RUN nếu chưa thử).

## Xử lý lỗi
- "refused: field(s) not allowed ...": đó là quy tắc, không phải lỗi; skill/hook/quyền/MCP/model không nằm trong hồ sơ. Không tìm cách ghi trường đó dưới tên khác.
- "refused: ... looks like a secret": bỏ giá trị, ghi mô tả bằng lời.
- "the team source must be inside the workspace": chỉ tra Team nằm trong workspace.
- Hook chặn lệnh khác ngoài `scripts/staff_profiles.py` và `scripts/team_memory.py`: dùng đúng hai script này, một lệnh một lần.

## Hỏi / xin phép
Hỏi Lead khi người dùng yêu cầu một nhân vật giống người có thật (không làm), khi cần giọng nói chưa có sẵn, và khi yêu cầu nằm giữa hồ sơ và cấu hình của nhân viên.
