---
name: work-dispatch
description: Chia job thành task cho từng thành viên, theo dõi tiến độ và lập hồ sơ tổng hợp nộp cho Lead (bảng phân công, model đã dùng, quyền đã mở/đóng, bằng chứng, việc chưa xong). Dùng khi Lead cần phân công hoặc cần hồ sơ cuối job.
---

# work-dispatch (Dispatcher)

## Khi dùng
- Brief và cơ cấu đã được duyệt, Lead cần bảng phân công cho các thành viên.
- Job đã xong một chặng hoặc xong hẳn và Lead cần hồ sơ tổng hợp.

## Khi không dùng
- Khi chưa có brief được duyệt (việc của Lead và `team-brief`).
- Khi cần làm việc chuyên môn (nghiên cứu, viết skill, code, QA, đóng gói): việc của role tương ứng.
- Khi cần duyệt kết quả: QA độc lập và Lead duyệt, không phải Dispatcher.

## Đầu vào bắt buộc
Brief đã duyệt (`docs/brief.md`); danh sách thành viên và Skill của họ (`.claude/agents/*.md`); giới hạn đồng thời (`config/defaults.json`); trạng thái job do Lead cung cấp.

## Các bước
1. Đọc `results/memory/MEMORY.md` và tìm ghi chú liên quan tới loại job này.
2. Tách job thành task nhỏ, ngắn, càng độc lập càng tốt, có thứ tự phụ thuộc; **trải đều cho các thành viên** (không để ai rảnh lâu, không dồn một cục việc dài vào một người khiến người khác phải đợi; việc chờ-được cho người sắp rảnh làm trước); mỗi task có: id, người làm (đúng role sở hữu Skill), đầu vào, đầu ra, tiêu chí xong, loại việc (`read`, `scan`, `write`, `code`, `test`, `design`...), quyền cần mở (`write`, `bash`, `web`; không cần thì ghi "không").
3. Với từng task, dùng Skill `cost-and-access` để chọn model và đề xuất quyền; ghi vào bảng phân công `results/dispatch-<job>.md` và gửi Lead duyệt (nêu rõ phần cần Lead `approve`).
4. Sau khi Lead duyệt: ghi model bằng `python3 scripts/team_dispatch.py model ...`, mở quyền bằng `open`, báo Lead để Lead giao task và tạo teammate đúng model.
5. Theo dõi: khi một task xong, kiểm tra `python3 scripts/team_dispatch.py status` rằng quyền của người đó đã đóng; còn mở thì `close`.
6. **Mọi job** (kể cả job sửa lỗi, bảo trì) đều có `results/dispatch-<job>.md` và `results/dossier-<job>.md`; job nhỏ một người thì báo Lead "không lập, lý do". Cuối job lập `results/dossier-<job>.md`: bảng phân công và trạng thái (PASSED/FAILED/BLOCKED/NOT_RUN/NEED_CONFIRM), bằng chứng (đường dẫn) của từng người, kết quả `python3 scripts/team_dispatch.py report` (model và nhật ký quyền), việc chưa xong, rủi ro. Gửi Lead.

## Đầu ra
`results/dispatch-<job>.md` (kế hoạch) và `results/dossier-<job>.md` (hồ sơ nộp Lead). Không có số liệu tiết kiệm bịa ra: chỉ nêu tier đã chọn, lý do và nhật ký quyền.

## Xử lý lỗi
- Script từ chối mở quyền vì thiếu `approve`: dừng, báo Lead cần duyệt; không tìm cách vòng.
- Một thành viên báo thiếu quyền (bị chặn): ghi nhu cầu, hỏi Lead; không tự mở khi chưa duyệt.
- Quyền tự đóng khi thành viên rảnh mà việc chưa xong: báo Lead; đề xuất mở lại sát lúc thành viên làm tiếp, không mở sớm.
- Hồ sơ cuối job phải có dòng "quyền còn mở: N" lấy từ `status`; N > 0 thì liệt kê và `close` trước khi nộp.
- Thiếu bằng chứng của một task: đánh dấu NOT_RUN hoặc NEED_CONFIRM trong hồ sơ, không điền "đạt".

## Hỏi / xin phép
Hỏi Lead trước khi mở bất kỳ quyền nào (`write`, `bash`, `web`), trước khi dùng model cao hơn mức chính sách, và khi hai task giao cho cùng một người xung đột nhau.
