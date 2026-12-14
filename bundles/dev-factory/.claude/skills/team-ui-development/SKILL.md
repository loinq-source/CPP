---
name: team-ui-development
description: Xây UI chat, màn hình trạng thái job, phê duyệt và sơ đồ tổ chức 2D/3D cho Team đầu ra, dùng React/TypeScript và dữ liệu sự kiện thật từ backend. Dùng khi brief yêu cầu giao diện.
---

# team-ui-development

## Khi dùng
- Brief có yêu cầu web UI cho Team: chat, trạng thái, sơ đồ, evidence, phê duyệt.

## Khi không dùng
- Team không yêu cầu UI; thay đổi backend; hiển thị trạng thái không có nguồn sự kiện.

## Đầu vào bắt buộc
Hợp đồng API/WebSocket từ backend; manifest/inventory để vẽ sơ đồ; phiên bản dependency đã khóa.

## Các bước
1. Định nghĩa kiểu TypeScript cho sự kiện từ hợp đồng; không tự bịa loại sự kiện.
2. Dựng màn hình: tạo Team, sơ đồ bộ phận/Agent, trạng thái Research/Skill/QA, evidence, diff, test report, hộp phê duyệt.
3. Sơ đồ 2D có animation và góc nhìn 3D (Three.js) sinh từ manifest; gắn nhãn rõ "Thiết kế" vs "Đang chạy". Cần dựng model 3D hoặc quyết định thiết kế: đọc `references/3d-and-design.md` (ngân sách, vật liệu, camera, token, tương phản) và ghi nguồn.
4. Trạng thái "đang chạy" chỉ khi có sự kiện runtime thật (process/event đã xác minh); nếu mất kết nối thì hiển thị UNKNOWN, không đoán.
5. Phê duyệt (xóa P1, publish...) phải đi qua kênh tin cậy của backend; UI không tự quyết định.
6. Không lưu token/secret ở localStorage hoặc log; i18n qua file locale vi/en/ja.
7. Viết test component và e2e với dữ liệu giả; build bằng lockfile; ghi log build/test thật.

## Đầu ra
Mã nguồn `web-app/frontend`, build, test và ảnh/ghi chú kiểm tra trực quan.

## Xử lý lỗi
- Backend chưa có sự kiện → hiển thị trạng thái rỗng/NOT_CONNECTED, không mock như thật.
- Build fail → báo FAILED kèm log.

## Hỏi / xin phép
Hỏi trước khi thêm thư viện npm mới (lý do, license) hoặc mở cổng ngoài loopback.
