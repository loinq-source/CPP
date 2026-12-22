# Workflow: release-team

1. Điều kiện vào: QA đạt, người dùng yêu cầu bàn giao.
2. release-engineer chạy `team-packaging`: sơ đồ deterministic, tài liệu, digest, commit local khi được yêu cầu.
3. Người dùng duyệt từng bước riêng: push, merge, publish, cập nhật catalog, ký release, cài instance (Public/Private do người dùng chọn cho Team đầu ra).
4. Không dùng HEAD không pin; chỉ phát hành từ commit cố định.
