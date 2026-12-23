---
name: team-orchestration
description: Phân công task cho các teammate (qua dispatcher), quản lý gate, checkpoint và trạng thái job tạo Team, review kết quả và tổng hợp bàn giao. Dùng cho Lead trong toàn bộ vòng đời một job.
---

# team-orchestration (Lead)

## Khi dùng
- Brief đã duyệt và cần chạy job qua các giai đoạn DESIGN_REVIEW → AUTHORING → VALIDATING.
- Cần giao task, nhận kết quả, từ chối/trả lại, hoặc checkpoint job.
- Job **bảo trì**: sửa lỗi, chạy thử, đóng gói lại một team đã có hoặc đã cài (xem mục Bảo trì).

## Khi không dùng
- Khi chưa có brief được duyệt; khi cần thao tác lifecycle Manager (update/uninstall) — chuyển cho người dùng.

## Đầu vào bắt buộc
Brief đã duyệt; danh sách role; workspace job; giới hạn đồng thời (`config/defaults.json: max_concurrent_teammates`).

## Các bước
1. Nhờ `dispatcher` lập bảng phân công theo thứ tự phụ thuộc: research-agent → blueprint của team mới được Lead duyệt (hash ghi vào brief.json) → skill-engineer → (architect, backend, frontend) → qa-validator → release-engineer; team đầu ra luôn có Boss, Lead, dispatcher và research (xem mục Thành viên cốt lõi trong CLAUDE.md), kèm **model cho từng task** (đọc file/quét/tra cứu/tóm tắt luôn `haiku`) và quyền cần mở (`write`, `bash`, `web`). Duyệt bảng này; với mỗi quyền thật sự cần chạy `python3 scripts/team_dispatch.py approve ...` rồi bảo dispatcher `open`. Khi tạo teammate, dùng đúng model trong kế hoạch.
2. Giao task bằng thông điệp có: mục tiêu, đầu vào (đường dẫn trong workspace), đầu ra mong đợi, giới hạn, tiêu chí xong.
3. Chia việc đều: ai rảnh thì giao ngay phần việc độc lập, chia task dài thành các task ngắn song song để không ai phải đợi một người; xem `run-team` mục 4a-2. Giữ tối đa N teammate chạy đồng thời; chạy tuần tự khi cần tiết kiệm ngân sách nhưng vẫn tách danh tính trách nhiệm.
4. Review từng đầu ra theo danh sách tiêu chí nghiệm thu đã lập: có evidence? đúng owner? đúng schema? Không đạt → trả lại đúng role kèm lý do cụ thể và lặp cho tới khi đạt 100%; chỉ giao kết quả cho Sếp khi mọi tiêu chí PASSED. Một role bị trả lại 2 lần cho cùng lỗi → đổi phương án (chia nhỏ, đổi người hoặc ghép đôi, nhờ research-agent/team-architect), xem `run-team` mục 4a.
5. Không cho role tự duyệt sản phẩm của chính mình; QA phải độc lập.
6. Cập nhật trạng thái job và ghi checkpoint (`jobs/<id>/state.json`) sau mỗi gate; cho phép resume.
7. Job chỉ được đóng khi có `results/dispatch-<job>.md` và `results/dossier-<job>.md` (job nhỏ một người: ghi một dòng "không lập, lý do" trong báo cáo). Khi hoàn tất, nhận hồ sơ `results/dossier-<job>.md` từ dispatcher (kèm nhật ký quyền và model) và kiểm tra mọi quyền đã đóng. Tổng hợp báo cáo: file đã tạo, test PASSED/FAILED/BLOCKED/NOT_RUN, giới hạn chưa kiểm chứng.

## Bảo trì (sửa lỗi, chạy thử, đóng gói team đã có)
Phần lớn job thực tế là loại này, không phải tạo team mới. Làm theo thứ tự, mỗi bước có bằng chứng:
1. Ghi tiêu chí nghiệm thu từ yêu cầu của Sếp và **đích** (team nào, bản nguồn hay bản cài). Đích chưa rõ → hỏi một lần (`run-team` 3d).
2. Sao lưu file sẽ đụng tới (ghi đường dẫn bản sao lưu vào báo cáo).
3. Sửa trên bản nguồn hoặc bản sao, không sửa thẳng bản cài khi chưa được giao.
4. `qa-validator` kiểm độc lập; có lỗi thì trả lại, lặp tới khi PASSED.
5. Đóng gói hoặc chép vào đích khi đã được duyệt. Chép vào `~/.claude/agent-team/teams/<id>` xong thì đóng dấu bản dựng: `python3 web/team_build.py stamp <thư mục đó>`; trang của đúng team đó báo có bản mới (Sếp bấm Update now hoặc `agent-team update <id>`).
6. `qa-validator` kiểm **đúng bản cuối** (gói hoặc bản đã chép), không dùng lại kết quả trước bước 5.
7. Kiểm mọi quyền đã đóng (`team_dispatch.py status`).
8. Báo Sếp một tin chốt theo nhãn PASSED / FAILED / BLOCKED / NOT_RUN / NEED_CONFIRM, nêu rõ phần chưa chạy thật.

## Đầu ra
Trạng thái job, log phân công, báo cáo bàn giao. Không tự tuyên bố runtime verified hoặc published.

## Xử lý lỗi
- Teammate trả kết quả thiếu evidence → CHANGES_REQUESTED.
- Phát hiện secret hoặc yêu cầu ra ngoài workspace → dừng task đó, báo người dùng.
- Teammate bị hook chặn → teammate dừng và báo nguyên văn; Lead quyết theo `run-team` 3d, không để teammate tự lách.
- Vượt ngân sách/số lượt → dừng, checkpoint, hỏi người dùng.

## Hỏi / xin phép
Hỏi người dùng tại mỗi gate duyệt (cơ cấu, role spec, bàn giao) và trước mọi push/merge/publish/cài đặt, xóa P1, hoặc mở rộng workspace.
