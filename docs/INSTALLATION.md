# Cài đặt

Hướng dẫn cài DEV Team từng bước. Tóm tắt nhanh nằm trong [README](../README.md).

## 1. Chuẩn bị

| Cần có | Kiểm tra |
|---|---|
| macOS (Windows xem mục 5) | |
| Python ≥ 3.10 | `python3 --version` |
| Git | `git --version` |
| Claude Code, đã đăng nhập | `claude auth status` |

Không cần `sudo`. Nếu biến `CLAUDE_CONFIG_DIR` trỏ đi nơi khác, hoặc `~/.claude` là symlink, bộ cài **dừng lại và báo bạn** thay vì tự chọn nơi cài.

## 2. Lấy bộ cài

```bash
git clone https://github.com/loinq-source/CPP.git
cd CPP
```

Gói cài (`bundles/dev-factory` và `bundle.lock.json`) đã nằm sẵn trong repo. Chỉ khi bạn tự sửa source trong `team/dev-factory/` mới cần dựng lại bằng `python3 packaging/build_installer.py`.

## 3. Chạy bộ cài

```bash
./install.sh
```

Nếu báo `permission denied`, chạy `bash install.sh`.

1. **Chọn ngôn ngữ**: `[1]` Tiếng Việt, `[2]` English, `[3]` 日本語. Ngôn ngữ này cũng là ngôn ngữ làm việc của team.
2. **Chọn thư mục `.claude`**: một cửa sổ chọn thư mục hiện ra. Vào thư mục người dùng của bạn và chọn thư mục tên `.claude`. Bộ cài chỉ cài vào đó. Nếu không mở được cửa sổ, bộ cài dùng thư mục tìm thấy tự động và chờ bạn bấm Enter đồng ý.
3. **Menu chính**:

| Mục | Làm gì |
|---|---|
| `[1]` Cài DEV Team - Team Builder | Cài team. Bộ cài in ra những gì sẽ ghi rồi cài luôn, không hỏi thêm; cuối cùng thiết lập giọng nói (xem dưới) |
| `[2]` Mở DEV Team | Mở team (xem [USAGE.md](USAGE.md)) |
| `[3]` Cập nhật DEV Team / bộ cài đặt | Xem [UPDATE.md](UPDATE.md) |
| `[4]` Sửa chữa / Tiếp tục DEV Team | Khôi phục file thiếu, làm tiếp một lần cài dở |
| `[5]` Gỡ cài đặt | Xem [UNINSTALL.md](UNINSTALL.md) |
| `[6]` Ngôn ngữ | Đổi ngôn ngữ, được lưu cho team |
| `[0]` Thoát | |

Muốn cài thẳng, bỏ qua menu: `./install.sh --install`.

### Giọng nói khi cài

Cuối bước `[1]`, bộ cài thiết lập luôn **giọng nói** của team theo ngôn ngữ bạn đã chọn ở đầu. Đây là phần tùy chọn: không thiết lập được cũng **không làm hỏng việc cài**, bộ cài chỉ in lệnh để làm sau.

| Ngôn ngữ | Bộ cài làm gì |
|---|---|
| Tiếng Việt, English | Chạy `run-team.sh voice-vi`: liệt kê những gì sẽ tải (khoảng 1,2 GB, từ PyPI và Hugging Face), **hỏi xác nhận một lần** `[y/N]`; trả lời `N` hoặc Enter thì không tải gì |
| 日本語 | Chạy `run-team.sh voice-ja`: liệt kê gói VOICEVOX offline (~150 MB, 10 giọng), hỏi xác nhận một lần rồi cài, in dòng credit |

Gói giọng nằm ở `~/.claude/agent-team/models/` và **dùng chung** cho team gốc lẫn các team sinh ra (tải một lần, không tải lại cho từng team); gói do bản cài cũ để ở `teams/dev-factory/models/` vẫn được dùng. Xong thì kiểm tra `voice` của team chuyển sang `PASSED`. Giọng đã thiết lập từ trước thì bước này tự bỏ qua. Muốn không bao giờ chạy bước này: đặt `AGENT_TEAM_SKIP_VOICE=1` trước `./install.sh`. Làm sau bằng tay: `bash bundles/dev-factory/run-team.sh --vi voice-vi` (hoặc `--ja voice-ja`). Chi tiết giọng tiếng Nhật và giấy phép: [USAGE.md](USAGE.md).

## 4. Bộ cài làm gì và cài vào đâu

Bộ cài kiểm tra gói (digest, cấu trúc, không có file giống bí mật), cài Manager, đặt bản team vào thư mục riêng, tạo môi trường chạy (`.venv`) và chạy các kiểm tra sức khỏe. Mọi thứ nằm dưới `~/.claude/agent-team/`:

```
~/.claude/agent-team/
├── manager/                 Manager: lệnh agent-team (cài lâu dài)
├── models/                  giọng nói dùng chung cho MỌI team (voice-vi, voice-ja; tải một lần)
├── registry/generated-teams.json   danh sách id -> thư mục của các Team do DEV Factory sinh ra
└── teams/dev-factory/
    ├── releases/<phiên bản>/  bản team đã cài
    ├── data/                  dữ liệu của team (giữ lại khi gỡ)
    └── backups/               bản sao lưu (giữ lại khi gỡ)
```

Ngoài ra bộ cài đặt một shortcut **RunTeam** ra Desktop (bấm vào là mở team), Skill `/agent-team` để quản trị, Skill `/run-team` (mở team gốc từ mọi thư mục) và Skill `/runteam --<id>` (mở một Team do DEV Factory sinh ra, xem [USAGE.md](USAGE.md)). Nếu tên bị trùng với thứ đã có, bộ cài báo và **để nguyên**, không ghi đè.

**Không bị đụng tới:** `~/.claude/settings.json`, `CLAUDE.md`, Agent và Skill có sẵn, thông tin đăng nhập.

Lệnh `agent-team` của Manager nằm ở `~/.claude/agent-team/manager/bin/agent-team`.

## 5. Trạng thái sau khi cài

| Trạng thái | Ý nghĩa |
|---|---|
| `READY` | Mọi kiểm tra bắt buộc đạt, mở team bình thường |
| `CONFIG_REQUIRED` | Còn thứ cần cấu hình (đăng nhập Claude, giọng nói, kiểm chứng cách ly). Giọng nói tiếng Việt: `bash run-team.sh voice-vi`; tiếng Nhật: bật VOICEVOX rồi `bash run-team.sh --ja voice-ja` (xem [USAGE.md](USAGE.md)) |
| `ERROR` | Có kiểm tra bắt buộc thất bại; xem file bằng chứng trong `~/.claude/agent-team/logs/` rồi chạy lại bộ cài hoặc chọn `[4]` |

Hiện nay team **chưa thể đạt `READY`**, vì lớp cách ly nghiêm ngặt (sandbox) chưa được kiểm chứng. Đây là hành vi đúng theo thiết kế. Team vẫn mở được: trước khi chạy, team hỏi bạn đúng một câu có cho phép Claude truy cập đầy đủ máy tính không (mặc định là có), xem [USAGE.md](USAGE.md) và [SECURITY.md](SECURITY.md).

Cài lại khi đã cài sẵn là an toàn: bộ cài báo "đã cài sẵn", chỉ tạo lại shortcut bị thiếu.

## 6. Windows

Trạng thái: cài và quản lý được team, nhưng chưa mở được team theo đường chuẩn (cùng lý do cách ly như trên).

Cần: Windows 10/11, Python ≥ 3.10, **Git for Windows** (dùng `bash.exe` của nó để chạy `run-team.sh`; có thể đổi bằng biến `AGENT_TEAM_BASH`), Claude Code đã đăng nhập. **Không chạy bằng quyền Administrator**, bộ cài từ chối.

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Menu giống macOS. Lệnh Manager: `%USERPROFILE%\.claude\agent-team\manager\bin\agent-team.cmd status dev-factory`. Shortcut `RunTeam` trên Desktop mở team trực tiếp.

Đã thử trên Windows 11 (thư mục home tạm: cài, `status`, từ chối `start`, không đụng settings) và trên GitHub Actions (`windows-latest`). **Chưa kiểm chứng:** quyền NTFS, một phiên team Claude Code thật, cảnh báo Windows Defender/SmartScreen.

## Nguồn

- Menu và thứ tự các bước: [setup/main.py](../setup/main.py), [setup/install_menu.py](../setup/install_menu.py), [locales/vi.json](../locales/vi.json)
- Nơi cài, shortcut, Skill `/agent-team`, kiểm tra bắt buộc: [manager/install.py](../manager/install.py), [manager/security.py](../manager/security.py)
- Bộ cài chọn thư mục `.claude`, từ chối `CLAUDE_CONFIG_DIR` / symlink: [manager/security.py](../manager/security.py)
- Windows: [install.ps1](../install.ps1), kết quả thử trong [docs/evidence/](evidence/)
- Python: https://www.python.org/downloads/ · Git: https://git-scm.com/downloads · Git for Windows: https://gitforwindows.org/ · Claude Code: https://code.claude.com/docs/en/overview
