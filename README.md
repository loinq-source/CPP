# Agent Team Setup

Bộ cài **DEV Team – Team Builder** (`dev-factory`) cho Claude Code. Setup mang sẵn một Team có 1 Main Session (Team Lead) + 7 teammate; Team này dùng để nghiên cứu, thiết kế và tạo ra các Team khác theo yêu cầu của bạn.

> **Trạng thái hiện tại: bản phát triển (chưa phát hành).** Bundle chưa được ký, Factory chưa qua kiểm chứng runtime. Xem mục "Giới hạn hiện tại" trước khi dùng.

## 1. Yêu cầu

- macOS (mục tiêu MVP). Windows/Linux chưa được nghiệm thu.
- Python ≥ 3.10, `bash`, Git.
- Claude Code (CLI tương tác) đã đăng nhập: `claude auth status`.
- Không cần `sudo`. Setup không sửa `~/.claude/settings.json`, `CLAUDE.md`, Agent/Skill có sẵn của bạn.

## 2. Cài đặt

Dùng **bản Installer đầy đủ** (có thư mục `bundles/dev-factory`). Clone nhánh `main` chỉ dành cho phát triển; cần dựng bundle trước:

```bash
python3 packaging/build_installer.py        # chỉ khi làm từ source
```

Chạy Setup:

```bash
bash install.sh
```

1. Chọn ngôn ngữ (VI / EN / JA).
2. Chọn `[1] Setup DEV Team - Team Builder`, cài đặt chạy luôn, không hỏi gì. Câu hỏi duy nhất là lúc mở team: "Bạn có xác nhận cho team này truy cập toàn bộ máy tính để làm việc không? [y/N]". Cập nhật và sửa chữa cũng không hỏi; chỉ việc gỡ (xóa) mới bắt gõ xác nhận.
3. Setup cài Manager và Factory vào `~/.claude/agent-team/` và báo trạng thái kèm bằng chứng từng kiểm tra.

Bundle chưa ký (bản phát triển) bị từ chối mặc định. Chỉ khi chấp nhận rủi ro mới bật: `AGENT_TEAM_ALLOW_UNSIGNED=1 bash install.sh`.

Trạng thái sau cài:

| Trạng thái | Ý nghĩa |
|---|---|
| `READY` | Mọi kiểm tra bắt buộc đạt, có thể mở Factory |
| `CONFIG_REQUIRED` | Thiếu thứ bạn cần cấu hình (đăng nhập Claude, voice, web-app, kiểm chứng cách ly) |
| `ERROR` | Có kiểm tra bắt buộc thất bại |

## 3. Mở Factory và tạo một Team

Khi `READY`, mở từ menu `[2] Open DEV Team` hoặc bằng lệnh:

```bash
~/.claude/agent-team/manager/bin/agent-team start dev-factory --workspace ~/Projects/my-project
```

`--workspace` phải là thư mục con trong HOME của bạn (không phải HOME, không phải `~/.claude`). Factory chỉ đọc/ghi trong thư mục này.

Trong phiên Claude Code, nói với Team Lead bạn muốn Team gì (ví dụ: "Tạo Team DEV gồm Backend, Frontend, QA cho dự án SaaS Python"). Quy trình:

1. **Brief** – Lead chuẩn hóa yêu cầu, bạn duyệt.
2. **Cơ cấu** – chọn role thực sự cần, bạn duyệt.
3. **Research + Agent** – nghiên cứu có nguồn, tạo định nghĩa Agent cho từng role.
4. **Skill** – tạo Skill riêng cho từng role, kèm test case.
5. **QA** độc lập, rồi **bàn giao**: source Team mới + sơ đồ + báo cáo kiểm tra.

Team mới nằm ở thư mục bạn chọn, độc lập với Factory. Đẩy lên Git, phát hành hay cài đặt luôn cần bạn xác nhận từng bước.

## 4. Cập nhật, sửa chữa, gỡ

Từ menu Setup hoặc bằng CLI (đường dẫn tuyệt đối, dùng được cả khi đã xóa thư mục Setup):

```bash
M=~/.claude/agent-team/manager/bin/agent-team
$M status dev-factory
$M update dev-factory --bundle <bundle> --lock <bundle.lock.json>
$M repair dev-factory --bundle <bundle> --lock <bundle.lock.json>
$M rollback dev-factory
$M uninstall dev-factory            # giữ data/ và backups/
$M uninstall dev-factory --purge    # xóa cả data/backups sau khi xác nhận riêng
```

Cài, cập nhật, sửa chữa chạy không hỏi; thao tác xóa (gỡ) vẫn hiện xem trước và cần bạn gõ xác nhận; không có cờ `--yes`. Gỡ Factory không động tới cấu hình Claude của bạn, Manager hay các Team đã tạo. Gỡ bộ Setup: `bash scripts/remove_setup.sh`.

## 5. Giới hạn hiện tại

- **Chưa mở được Factory:** kiểm tra `strict_isolation` đang `BLOCKED` vì chưa chạy PoC sandbox/ACL cho Main Session và teammate, nên Factory chưa lên `READY`. Đây là hành vi đúng theo thiết kế, không tự hạ chuẩn.
- Voice (VI/EN/JA) và Web App 2D/3D chưa có; hai mục này cũng giữ trạng thái `CONFIG_REQUIRED`.
- Chưa có chữ ký/trust root cho bundle; chưa kiểm thử trên macOS thật.
- Broker duyệt xóa P0/P1/P2 cho Agent, hook và một phần Skill chuyên sâu chưa hoàn tất.
- Chưa tách nhánh `team/dev-factory`; source Factory đang ở `team/dev-factory/` trên `main`.

Chi tiết yêu cầu và danh sách kiểm thử: `AGENT_TEAM_SETUP_PROJECT_R06.md`, `docs/R06_REQUIREMENTS_MATRIX.md`.

## 6. Phát triển

```bash
python3 tests/test_installer.py          # test Installer/Manager
python3 team/dev-factory/scripts/validate_team.py team/dev-factory
```

Cấu trúc: `install.sh`/`install.ps1` (menu duy nhất), `setup/`, `manager/` (Manager lâu dài), `packaging/` (dựng và xác minh bundle), `schemas/`, `team/dev-factory/` (source Factory), `bundles/` (sinh tự động, không sửa tay).
