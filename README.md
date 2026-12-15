# Agent Team Setup

Bộ cài **DEV Team – Team Builder** (`dev-factory`) cho [Claude Code](https://code.claude.com/docs/en/overview). Cài xong bạn có một team làm việc cùng bạn: **1 Team Lead + 9 teammate**. Team nhận yêu cầu qua một trang web trên máy bạn (chat, văn phòng 2D/3D) và dùng để nghiên cứu, thiết kế rồi tạo ra các team khác.

> **Đây là bản phát triển.** Lớp cách ly nghiêm ngặt (sandbox) chưa được kiểm chứng, nên trước khi chạy team hỏi bạn **đúng một câu**: có cho phép Claude truy cập đầy đủ máy tính để team làm việc không (mặc định là có). Đọc mục [Lưu ý an toàn](#lưu-ý-an-toàn) trước khi dùng.

## Phiên bản hiện tại

| | |
|---|---|
| Phiên bản team | **1.0.0**, kênh `dev` (số phiên bản được giữ nguyên có chủ đích; bản cài tự thay file khi nội dung đổi) |
| Hệ điều hành | **macOS** (mục tiêu chính). Windows 10/11 cài và quản lý được qua `install.ps1`, xem [docs/INSTALLATION.md](docs/INSTALLATION.md) |
| Claude Code đã thử | 2.1.345 |
| Lịch sử thay đổi | [team/dev-factory/CHANGELOG.md](team/dev-factory/CHANGELOG.md) |

Xem phiên bản đang cài trên máy: `~/.claude/agent-team/manager/bin/agent-team status dev-factory`.

## Yêu cầu

- macOS, `bash`, Git. **Python ≥ 3.10**: nếu máy đã có thì dùng luôn; nếu chưa có, bộ cài hỏi một lần rồi tự tải Python ổn định mới nhất (macOS/Linux: vào `~/.local/share/agent-team/python` bằng `uv`, không cần sudo; Windows: `winget --scope user`). Giọng nói: đã cài rồi thì không tải lại, chưa có mới tải (hỏi xác nhận một lần).
- Claude Code đã cài và đăng nhập (kiểm tra: `claude auth status`).
- Không cần `sudo`. Bộ cài không sửa `~/.claude/settings.json`, `CLAUDE.md` hay Agent/Skill có sẵn của bạn.

## Cài đặt

```bash
git clone https://github.com/loinq-source/CPP.git
cd CPP
./install.sh                             # mở menu cài đặt
```

Trong menu: chọn ngôn ngữ (VI / EN / JA), bộ cài tự tìm thư mục `.claude` của bạn (đã có thì dùng luôn, chưa có thì tự tạo thư mục gốc, không phải chọn), rồi chọn **`[1] Cài DEV Team`**. Cài đặt chạy luôn, không hỏi thêm. Muốn cài thẳng không qua menu: `./install.sh --install`.

Bộ cài đặt mọi thứ vào `~/.claude/agent-team/` và đặt một shortcut **RunTeam** ra Desktop. Cuối bước cài, bộ cài còn **thiết lập giọng nói** theo ngôn ngữ bạn đã chọn (tùy chọn, bỏ qua được): tiếng Việt/Anh tải giọng đọc sau khi hỏi xác nhận một lần; tiếng Nhật kiểm tra VOICEVOX bạn đang chạy. Gói cài (`bundles/`) đã có sẵn trong repo nên không cần dựng thêm. Nếu `./install.sh` báo `permission denied`, chạy `bash install.sh`.

## Mở team

Chọn **`[2] Mở DEV Team`** trong menu (hoặc bấm shortcut RunTeam trên Desktop). Terminal cho bạn **chọn ngôn ngữ** (Enter = ngôn ngữ đang dùng) rồi hỏi **một câu duy nhất**: *"Bạn có cho phép Claude truy cập đầy đủ máy tính để team làm việc không? [Y/n]"*. Bấm Enter (hoặc `y`) để chạy, gõ `n` để hủy. Sau đó mở trang **http://127.0.0.1:8787/** (địa chỉ đầy đủ kèm mã truy cập được in trong terminal) và gõ yêu cầu cho Team Lead.

Hướng dẫn dùng trang web và quy trình tạo team: [docs/USAGE.md](docs/USAGE.md).

## Cập nhật

```bash
cd CPP && git pull                       # lấy bản mới của bộ cài
./install.sh                             # menu [3] Cập nhật
```

- `[3] → [1]` cập nhật **DEV Team**. Dữ liệu và bản sao lưu của bạn không bị ghi đè.
- `[3] → [2]` cập nhật **bộ cài đặt (Manager)**.
- Hỏng hoặc thiếu file: `[4] Sửa chữa`. Quay lại bản trước: `agent-team rollback dev-factory`.

Chi tiết: [docs/UPDATE.md](docs/UPDATE.md).

## Gỡ cài đặt

Chạy `./install.sh` rồi chọn **`[5] Gỡ cài đặt`**:

- `[1] Gỡ DEV Team`: hỏi hai câu `[y/N]` (Enter = N): có gỡ team không, và có xóa luôn dữ liệu và bản sao lưu không. Gỡ xong, shortcut RunTeam trên Desktop cũng bị xóa.
- `[2] Gỡ bộ cài đặt`: chỉ xóa thư mục bộ cài này (hỏi `[y/N]`). Team đã cài và các team bạn tạo ra không bị động tới.

Chi tiết: [docs/UNINSTALL.md](docs/UNINSTALL.md).

## Lưu ý an toàn

Hiện team **không nằm trong sandbox**: nó chỉ được bảo vệ bởi hộp thoại quyền, luật cấm và hook (lớp phụ). Team có thể chạm tới những gì tài khoản của bạn chạm được. **Không mở team trong thư mục chứa bí mật hoặc dữ liệu quan trọng.** Mô hình bảo mật và giới hạn: [docs/SECURITY.md](docs/SECURITY.md).

## Gặp lỗi?

Xem [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md). Các lỗi hay gặp: `permission denied` khi chạy `install.sh`, `unrecognized arguments: --trial-unverified`, trang web không mở.

## Tài liệu chi tiết

| Tài liệu | Nội dung |
|---|---|
| [docs/INSTALLATION.md](docs/INSTALLATION.md) | Cài đặt từng bước (macOS, Windows), nơi file được cài, trạng thái sau cài |
| [docs/USAGE.md](docs/USAGE.md) | Mở team, trang web (chat, 2D/3D, phòng Sếp, đường truyền tin), tạo một team mới |
| [docs/UPDATE.md](docs/UPDATE.md) | Cập nhật, sửa chữa, quay lại bản trước |
| [docs/UNINSTALL.md](docs/UNINSTALL.md) | Gỡ team, gỡ bộ cài, xóa dữ liệu |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Lỗi thường gặp và cách xử lý |
| [docs/SECURITY.md](docs/SECURITY.md) | Mô hình bảo mật và giới hạn |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kiến trúc kỹ thuật cho người phát triển |
| [docs/R06_REQUIREMENTS_MATRIX.md](docs/R06_REQUIREMENTS_MATRIX.md) | Ma trận yêu cầu và kiểm thử |
| [team/dev-factory/CHANGELOG.md](team/dev-factory/CHANGELOG.md) | Lịch sử thay đổi của team |
| [team/dev-factory/voice/README.md](team/dev-factory/voice/README.md) | Giọng nói tiếng Việt (tùy chọn) |

## Phát triển

```bash
python3 tests/test_installer.py                                   # test bộ cài và Manager
python3 team/dev-factory/scripts/validate_team.py team/dev-factory  # kiểm tra cấu trúc team
python3 packaging/build_installer.py                              # dựng lại bundles/ và bundle.lock.json
```

`bundles/` và `bundle.lock.json` là file **sinh tự động**, không sửa tay; sửa trong `team/dev-factory/` rồi dựng lại. Cấu trúc thư mục: `install.sh` / `install.ps1` (menu cài đặt), `setup/` (các menu), `manager/` (Manager cài lâu dài), `packaging/` (dựng và xác minh gói), `schemas/`, `team/dev-factory/` (source của team), `docs/`.

## Nguồn

Mọi thông tin trong README này lấy từ mã nguồn và tài liệu của chính repo; bên ngoài là tài liệu chính thức của các công cụ được dùng.

**Trong repo**
- Menu và luồng cài, cập nhật, gỡ: [setup/main.py](setup/main.py), [setup/install_menu.py](setup/install_menu.py), [setup/update_menu.py](setup/update_menu.py), [setup/uninstall_menu.py](setup/uninstall_menu.py), [locales/vi.json](locales/vi.json)
- Lệnh của Manager: [manager/cli.py](manager/cli.py), vị trí cài và shortcut: [manager/install.py](manager/install.py)
- Phiên bản, digest: [bundle.lock.json](bundle.lock.json), [team/dev-factory/manifest.json](team/dev-factory/manifest.json), [team/dev-factory/version.json](team/dev-factory/version.json)
- Thành phần team (Lead + 9 teammate) và lịch sử: [team/dev-factory/manifest.json](team/dev-factory/manifest.json), [team/dev-factory/CHANGELOG.md](team/dev-factory/CHANGELOG.md)
- Lệnh mở team và cờ: [team/dev-factory/run-team.sh](team/dev-factory/run-team.sh)

**Bên ngoài**
- Claude Code: https://code.claude.com/docs/en/overview
- Python: https://www.python.org/downloads/
- Git: https://git-scm.com/downloads, Git for Windows: https://gitforwindows.org/
- Kho mã của dự án: https://github.com/loinq-source/CPP
