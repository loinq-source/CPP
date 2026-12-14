# Kiến thức nền: thiết kế 3D, model 3D và thiết kế giao diện (cho frontend-engineer)

Dùng khi brief cần cảnh 3D, model, sơ đồ hoặc giao diện đẹp. Đây là bản tóm tắt để làm việc; **mọi claim sẽ đưa vào báo cáo phải có nguồn** (xem "Nguồn cần đọc") hoặc ghi `assumed`.

## 1. Đường ống 3D trên web
- **Định dạng**: glTF/GLB là định dạng truyền tải chuẩn (Khronos). Giữ một nguồn gốc (Blender hoặc mã sinh) và xuất GLB; không commit file nhị phân lớn khi mã sinh được.
- **Công cụ**: Three.js (hoặc WebGL/Canvas 2D khi cảnh nhỏ như văn phòng team: painter's algorithm, không cần thư viện). Chọn thư viện theo lockfile, hỏi trước khi thêm dependency.
- **Ngân sách**: số tam giác, số draw call, kích thước texture; dùng instancing cho vật lặp lại, LOD cho cảnh lớn, nén (Draco/meshopt, texture KTX2) khi file lớn. Đo (FPS, kích thước) rồi mới tối ưu.
- **Camera và ánh sáng**: orbit giới hạn góc, tỉ lệ thống nhất (1 đơn vị = 1 m), ánh sáng 3 điểm hoặc môi trường, đổ bóng chỉ nơi cần; vật liệu PBR (màu nền, độ nhám, kim loại).
- **Truy cập được**: luôn có mô tả chữ/2D thay thế, tôn trọng `prefers-reduced-motion`, không để thông tin chỉ nằm trong cảnh 3D.

## 2. Làm model 3D
- **Từ khối cơ bản**: ghép hộp, trụ, cầu; chia nhóm theo đồ vật; gốc tọa độ ở đáy; đặt tên đối tượng rõ ràng.
- **Mô hình hóa**: low-poly trước, thêm chi tiết khi cần; UV gọn; một vật liệu cho nhiều phần khi được; chuẩn hóa tỉ lệ và hướng trục trước khi xuất.
- **Sinh bằng mã**: Python `bpy` (Blender) hoặc hàm dựng hình trong JS để model tái lập và diff được.
- **Kiểm tra**: mở lại file xuất, kiểm tra tỉ lệ, bình thường (normals), kích thước và số tam giác; chụp ảnh từ 3 góc.

## 3. Thiết kế giao diện (designer)
- **Hệ thống**: lưới và khoảng cách theo bội số, thang chữ giới hạn (3 đến 5 cỡ), design token cho màu, bo góc, đổ bóng, chuyển động.
- **Phân cấp thị giác**: một hành động chính mỗi màn hình; tương phản (WCAG AA ít nhất 4.5:1 cho chữ thường); trạng thái rỗng, đang tải, lỗi đều có thiết kế.
- **Chuyển động**: ngắn (khoảng 150 đến 300 ms), có ý nghĩa (báo thay đổi), không chặn thao tác, tắt được.
- **Quy trình với designer**: đọc kỹ file thiết kế (token, component, biến thể) trước khi code; không tự đổi thiết kế; ghi chênh lệch thành câu hỏi cho Lead.

## 4. Nguồn cần đọc (kiểm tra URL còn sống, ghi ngày truy cập)
- Three.js: tài liệu và manual chính thức (threejs.org/docs, threejs.org/manual).
- glTF 2.0: đặc tả của Khronos Group (khronos.org/gltf).
- Blender: sách hướng dẫn chính thức (docs.blender.org/manual) và Python API (docs.blender.org/api).
- Thiết kế: Material Design 3 (m3.material.io), Apple Human Interface Guidelines (developer.apple.com/design), WCAG 2.2 (w3.org/WAI/standards-guidelines/wcag).
- Công cụ thiết kế đang dùng trong brief (ví dụ Figma): trang trợ giúp chính thức của công cụ đó.

## 5. Truy cập và kết nối (không có "quyền toàn bộ")
- Đọc web để nghiên cứu cần quyền `web`; ghi file, chạy lệnh cần `write`, `bash`. Cả ba **đóng mặc định**: xin Lead mở qua dispatcher, đúng việc, đúng thời hạn.
- MCP vẽ/3D/thiết kế (Figma, Blender...) chỉ qua `mcp-curator` → Lead duyệt → **người dùng tự kết nối**. Team không cài gì. Server có tool chạy mã tùy ý (ví dụ chạy Python trong Blender) chỉ dùng trong môi trường cô lập và tắt tool đó nếu không cần.
