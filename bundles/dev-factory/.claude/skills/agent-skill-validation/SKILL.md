---
name: agent-skill-validation
description: Review độc lập và kiểm thử Agent, Skill, quyền và tích hợp của Team đầu ra; chạy validator và test trong sandbox, báo PASSED, FAILED, BLOCKED hoặc NOT_RUN kèm evidence. Dùng trước bàn giao.
---

# agent-skill-validation

## Khi dùng
- Có source Team (hoặc Skill/Agent riêng) cần kiểm tra trước khi bàn giao hoặc sau khi sửa.

## Khi không dùng
- Để tự duyệt sản phẩm do chính qa-validator vừa tạo; để sửa code (trả về role chịu trách nhiệm).

## Đầu vào bắt buộc
Đường dẫn source; brief và role spec; test cases; sandbox/workspace job.

## Các bước
1. **Static**: chạy `python scripts/validate_team.py <source>`; lưu JSON kết quả. Kiểm tra: không `agents/leader`, manifest khớp thư mục, frontmatter, mục bắt buộc của Skill, không trùng ID, không symlink/path traversal, không file secret.
2. **Review nội dung**: mỗi Skill khác nhau theo nghiệp vụ; trigger dương/âm; output contract rõ; có nguồn dẫn; không tool/field bịa; không prompt chung đổi tên.
3. **Quyền**: đối chiếu capability matrix với agent file; không bypass permission, không sudo, không ghi ngoài root.
4. **Test thật**: chỉ chạy script/test đã review, trong sandbox job với fixture giả; lưu log (lệnh, mã thoát, thời điểm).
5. Phân loại kết quả từng test: PASSED (có log) / FAILED / BLOCKED (nêu nguyên nhân) / NOT_RUN. Static pass không đồng nghĩa runtime pass.
6. Trả từng lỗi về đúng role chịu trách nhiệm kèm cách tái hiện.
7. Viết `docs/VALIDATION_REPORT.md` với bảng kết quả và giới hạn chưa kiểm chứng.

## Đầu ra
`docs/VALIDATION_REPORT.md`, log trong `tests/reports/`.

## Xử lý lỗi
- Không chạy được test (thiếu quyền/công cụ) → BLOCKED, không bỏ qua.
- Phát hiện secret → dừng, báo đường dẫn đã che, không in giá trị.

## Hỏi / xin phép
Hỏi Lead trước khi chạy script chưa review ngoài sandbox hoặc mở rộng quyền để test.
