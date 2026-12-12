---
name: cost-and-access
description: Chọn model rẻ nhất đủ dùng cho từng việc (đọc file xuống model thấp nhất) và quản lý quyền (hook) từng thành viên theo nguyên tắc Lead duyệt, Dispatcher mở, task xong thì đóng. Dùng khi phân công task hoặc khi một thành viên cần thêm/bớt quyền.
---

# cost-and-access (Dispatcher)

## Khi dùng
- Đang lập kế hoạch phân công và cần chọn model cho từng task.
- Một thành viên cần quyền `write`, `bash` hoặc `web` cho một task cụ thể.
- Cuối task cần xác nhận quyền đã đóng.

## Khi không dùng
- Khi muốn nới các guard P0 (secret, ngoài workspace, xóa file, push, cài thêm phụ thuộc): không thể mở, và không bao giờ đề xuất mở.
- Khi muốn đổi model của teammate đang chạy: Claude Code chỉ đọc model lúc teammate bắt đầu; ghi kế hoạch để Lead áp dụng ở lần tạo sau.

## Đầu vào bắt buộc
Loại việc của task (`config/model-policy.json`); người làm; quyền task thực sự cần; quyết định của Lead (`approve`).

## Các bước
1. Chọn model: `python3 scripts/team_dispatch.py suggest --kind <loại việc>`. Đọc file, quét, tra cứu, tóm tắt, định dạng luôn `haiku` (script từ chối cao hơn). Viết/sửa/test thường `sonnet`. Thiết kế khó hoặc rà soát bảo mật mới `opus`, kèm lý do.
2. Ghi: `python3 scripts/team_dispatch.py model --agent <id> --kind <loại> --task <task> --why "<lý do ngắn>"`. Nếu cố ý chọn cao hơn chính sách thì thêm `--tier` và nêu lý do; hồ sơ sẽ đánh dấu "above policy".
3. Quyền: mặc định mọi thành viên chỉ đọc được (Read/Grep/Glob) và viết báo cáo/ghi chú của mình. Với task cần ghi file, chạy lệnh hoặc dùng web: đề xuất cho Lead đúng quyền và đúng task, kèm lý do.
4. Sau khi Lead `approve`: `python3 scripts/team_dispatch.py open --agent <id> --cap <write|bash|web> --task <task>` (có thời hạn, mặc định 90 phút).
5. Khi task xong quyền tự đóng (hook); xác nhận bằng `status`, còn mở thì `close --agent <id>`.

## Đầu ra
Các dòng model và quyền đã ghi trong trạng thái của team (xem bằng `report`), cùng đề xuất gửi Lead. Không đưa số tiền hay phần trăm tiết kiệm nếu chưa đo.

## Xử lý lỗi
- "no Lead approval": chưa được duyệt, hỏi Lead; không dùng cách khác để mở.
- "pinned to the lowest model": loại việc đọc/tra cứu không được dùng model cao; đổi loại việc cho đúng hoặc tách task.
- Hook chặn một thao tác của thành viên: đó là quyền đang đóng, không phải lỗi; xử lý bằng quy trình duyệt.

## Hỏi / xin phép
Luôn hỏi Lead trước khi mở quyền và trước khi chọn model cao hơn chính sách. Không tự duyệt cho chính mình.
