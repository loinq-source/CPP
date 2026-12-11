---
name: skill-authoring
description: Viết SKILL.md hoàn chỉnh theo danh mục đã duyệt (frontmatter, các mục bắt buộc, references/scripts khi cần) cùng cases.json và expected-results.md. Dùng sau khi role-skill-design được duyệt.
---

# skill-authoring

## Khi dùng
- Danh mục Skill của role đã được duyệt và cần viết nội dung, test cases.

## Khi không dùng
- Chưa có danh mục duyệt; cần sửa Skill đã phát hành (phải qua lifecycle); cần nghiên cứu nghiệp vụ mới.

## Đầu vào bắt buộc
`docs/skill-plans/<role-id>.md`; role spec; evidence; thư mục đích `agents/<role-id>/skills/<skill-id>/`.

## Các bước
1. Tạo `SKILL.md`: frontmatter `name` (= tên thư mục) và `description` (≤ ~300 ký tự, có "khi nào dùng"). Không thêm field chưa kiểm chứng.
2. Thân bắt buộc có các mục: Khi dùng; Khi không dùng; Đầu vào bắt buộc; Các bước; Đầu ra; Xử lý lỗi; Hỏi / xin phép.
3. Viết các bước thực hiện được (động từ cụ thể, tiêu chí xong), dùng thuật ngữ và ví dụ của đúng role — không dùng văn bản chung đổi tên.
4. Chỉ tạo `references/` khi tài liệu dài cần tách; `scripts/` khi cần chạy code (khai báo dependency); thân SKILL.md phải chỉ dẫn rõ khi nào đọc/chạy file đó vì file phụ không tự nạp.
5. Tạo `tests/skills/<role-id>/<skill-id>/cases.json` (mỗi case: `id`, `kind`, `input`, `expect`, `status: "NOT_RUN"`) và `expected-results.md`.
6. Tự kiểm: chạy `python scripts/validate_team.py` trên source; sửa lỗi cấu trúc.
7. Bàn giao cho qa-validator; sửa theo phản hồi, ghi lại thay đổi.

## Đầu ra
Thư mục Skill hoàn chỉnh + test cases. Trạng thái test luôn `NOT_RUN` cho tới khi có log chạy thật.

## Xử lý lỗi
- Validator báo thiếu mục → bổ sung, không tắt rule.
- Phát hiện nội dung bịa/ngoài evidence → xóa hoặc đánh dấu NEED_CONFIRM.

## Hỏi / xin phép
Hỏi Lead trước khi thêm script có network, ghi file ngoài thư mục job, hoặc dependency mới.
