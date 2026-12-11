---
name: role-skill-design
description: Từ skill brief và role spec, quyết định danh mục Skill cho một role (chia nhỏ ở mức hợp lý, trigger, ranh giới, dependency) trước khi viết. Dùng khi nhận skill brief từ research-agent.
---

# role-skill-design

## Khi dùng
- Vừa nhận skill brief và cần quyết định có bao nhiêu Skill, mỗi Skill làm gì.

## Khi không dùng
- Đã có danh mục được duyệt và chỉ cần viết nội dung (dùng `skill-authoring`); cần nghiên cứu role.

## Đầu vào bắt buộc
`docs/skill-briefs/<role-id>.md`, `docs/roles/<role-id>.md`, `.claude/agents/<role-id>.md`.

## Các bước
1. Gom các năng lực trong brief theo tiêu chí: cùng trigger, cùng đầu vào/đầu ra, cùng mức rủi ro thì gộp; khác thì tách.
2. Mỗi Skill phải có thể mô tả trong một câu `description` chứa cả "khi nào dùng". Nếu không, chia lại.
3. Với mỗi Skill định nghĩa: id (kebab-case, không trùng trong Team), trigger dương, trigger âm (khi KHÔNG dùng), đầu vào, đầu ra, nhu cầu `references/` `scripts/` `assets/` (chỉ khi cần) và lý do.
4. Xác định tool/quyền Skill cần; đối chiếu với danh sách quyền của role — không vượt.
5. Liệt kê dependency của script (nếu có) để khai báo lockfile; ghi rủi ro.
6. Lập kế hoạch test: tối thiểu trigger dương, trigger âm, thiếu dữ liệu, lỗi công cụ, giới hạn quyền, dẫn nguồn.
7. Gửi danh mục cho Lead duyệt trước khi viết.

## Đầu ra
`docs/skill-plans/<role-id>.md` (danh mục Skill + test plan).

## Xử lý lỗi
- Brief mâu thuẫn hoặc thiếu edge case → trả Lead/research-agent kèm câu hỏi cụ thể.
- Hai Skill chồng trigger → hợp nhất hoặc làm rõ ranh giới.

## Hỏi / xin phép
Hỏi Lead nếu cần Skill chạy script, truy cập mạng hoặc ghi ngoài thư mục Skill.
