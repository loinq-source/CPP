---
name: runtime-integration
description: Xây backend, adapter runtime, script setup và lifecycle bằng Python cho Team đầu ra, có integration test chạy trong sandbox job. Dùng khi thiết kế đã duyệt yêu cầu phần runtime hoặc backend.
---

# runtime-integration

## Khi dùng
- Team đầu ra cần `setup/`, backend API, adapter khởi chạy phiên, script validate/generate.

## Khi không dùng
- Chỉ UI; sửa Manager/installer của bộ cài; thay đổi active release Factory.

## Đầu vào bắt buộc
Manifest + runtime plan đã duyệt; danh sách dependency được duyệt; workspace job; yêu cầu quyền/đường dẫn.

## Các bước
1. Đọc thiết kế; liệt kê module, giao diện, dữ liệu vào/ra, lỗi có thể xảy ra.
2. Dùng venv riêng của job; dependency chỉ từ `runtime/requirements.lock` đã duyệt (kèm hash khi khả dụng). Không `pip install` ngoài lock.
3. Viết code nhỏ, tách module; ghi file bằng temp + rename (atomic); hàm idempotent; xử lý ngoại lệ có thông báo rõ, không nuốt lỗi.
4. Kiểm tra mọi đường dẫn: realpath nằm trong workspace, từ chối symlink thoát root và `..`.
5. Server (nếu có): bind loopback, port theo session, session token, kiểm tra Origin; không chạy shell tự do.
6. Không đưa secret vào log/prompt; redact trước khi ghi.
7. Viết test (unit + integration) bằng fixture giả; chạy và lưu log thật vào `tests/` hoặc báo cáo.
8. Bàn giao cho QA kèm danh sách file, lệnh chạy test, kết quả.

## Đầu ra
Code backend/setup, lockfile, test và log chạy test.

## Xử lý lỗi
- Test fail → sửa hoặc báo FAILED; không bỏ qua hay xóa test.
- Thiếu dependency/lock → NEED_CONFIRM, không cài tự do.

## Hỏi / xin phép
Hỏi trước khi cài dependency mới, mở network, chạy script chưa review ngoài sandbox hoặc đụng file ngoài phạm vi job.
