---
name: team-packaging
description: Đóng gói Team đầu ra đã qua QA thành release candidate gồm sơ đồ deterministic, tài liệu, changelog, digest và commit/PR chuẩn bị cục bộ, không push hay publish. Dùng sau khi qa-validator báo đạt.
---

# team-packaging

## Khi dùng
- QA đã báo đạt các gate bắt buộc và cần bàn giao source/package.

## Khi không dùng
- QA chưa đạt; muốn push/merge/publish/cài (cần người dùng duyệt riêng); sửa nghiệp vụ Team.

## Đầu vào bắt buộc
Source Team đã qua QA; `docs/VALIDATION_REPORT.md`; output root đã duyệt.

## Các bước
1. Xác nhận báo cáo QA không còn FAILED/BLOCKED bắt buộc; còn thì dừng.
2. Chạy `scripts/generate_diagrams.py`; chạy lại và so sánh để chắc chắn kết quả deterministic; sơ đồ phải khớp manifest/inventory.
3. Quét source: không placeholder/endpoint giả, không credential, runtime, log, memory riêng; không symlink thoát root.
4. Viết/cập nhật README, CHANGELOG, `docs/TEAM_*.md`; ghi rõ `runtime_verification` và `release_status`.
5. Tính digest từng file và của cả package; ghi `version.json` (commit để trống nếu chưa commit).
6. Chuẩn bị Git cục bộ trên worktree sạch: `git add` theo danh sách file cụ thể; tạo commit/branch `team/<team-id>` cục bộ **chỉ khi được yêu cầu**.
7. Lập bản tóm tắt cho người dùng: file, digest, rủi ro, điều chưa kiểm chứng, các bước cần duyệt tiếp theo.
8. Ghi trong bản tóm tắt cách chạy Team: lệnh `/runteam --<id>` (id = `manifest.json` `id`, lấy từ kết quả `generate_team.py`: trường `command`) và lệnh đăng ký `agent-team register <thư mục team>` (trường `register`); Team sinh ra KHÔNG dùng `/run-team`. Việc đăng ký là bước người dùng chạy hoặc duyệt, không tự chạy.

## Đầu ra
Package/release candidate, sơ đồ, tài liệu, digest, tóm tắt bàn giao.

## Xử lý lỗi
- Sơ đồ lệch source → sinh lại; vẫn lệch → báo FAILED.
- Phát hiện secret → dừng, không commit, báo đường dẫn đã che.

## Hỏi / xin phép
Mọi `git push`, merge, publish, cập nhật catalog, ký release và cài instance thật phải được người dùng xác nhận rõ ràng; không có signing key trong tool context.
