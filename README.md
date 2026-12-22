# Agent Team Setup

Bộ cài **DEV Team – Team Builder** (`dev-factory`) cho [Claude Code](https://code.claude.com/docs/en/overview). Cài xong bạn có một team làm việc cùng bạn: **1 Team Lead + 10 teammate**. Team nhận yêu cầu qua một trang web trên máy bạn (chat, văn phòng 2D/3D) và dùng để nghiên cứu, thiết kế rồi tạo ra các team khác.

> **Đây là bản phát triển.** Lớp cách ly nghiêm ngặt (sandbox) chưa được kiểm chứng, nên trước khi chạy team hỏi bạn **đúng một câu**: có cho phép Claude truy cập đầy đủ máy tính để team làm việc không (mặc định là có). Đọc mục [Lưu ý an toàn](#lưu-ý-an-toàn) trước khi dùng.

## Phiên bản hiện tại

| | |
|---|---|
| Phiên bản team | **1.0.0**, kênh `dev` (số phiên bản được giữ nguyên có chủ đích; bản cài tự thay file khi nội dung đổi) |
| Hệ điều hành | **macOS** (mục tiêu chính). Windows 10/11 cài và quản lý được qua `install.ps1`, xem [docs/INSTALLATION.md](docs/INSTALLATION.md) |
| Claude Code đã thử | 2.1.345 (kiểm chứng đầy đủ); team đã chạy trên 2.1.355 |
| Lịch sử thay đổi | [team/dev-factory/CHANGELOG.md](team/dev-factory/CHANGELOG.md) |

Xem phiên bản đang cài trên máy: `~/.claude/agent-team/manager/bin/agent-team status dev-factory`.

## Yêu cầu

- macOS, `bash`, Git. **Python ≥ 3.10**: nếu máy đã có thì dùng luôn; nếu chưa có, bộ cài hỏi một lần rồi tự tải Python ổn định mới nhất (macOS/Linux: vào `~/.local/share/agent-team/python` bằng `uv`, không cần sudo; Windows: `winget --scope user`). Giọng nói: đã cài rồi thì không tải lại, chưa có mới tải (hỏi xác nhận một lần).
- Claude Code đã cài và đăng nhập (kiểm tra: `claude auth status`).
- Không cần `sudo`. Bộ cài không sửa `~/.claude/settings.json`, `CLAUDE.md` hay Agent/Skill có sẵn của bạn.

## Cài đặt

```bash
git clone -b AgentTeam https://github.com/loinq-source/CPP.git
cd CPP
./install.sh                             # mở menu cài đặt
```

Trong menu: chọn ngôn ngữ (VI / EN / JA), bộ cài tự tìm thư mục `.claude` của bạn (đã có thì dùng luôn, chưa có thì tự tạo thư mục gốc, không phải chọn), rồi chọn **`[1] Cài DEV Team`**. Cài đặt chạy luôn, không hỏi thêm. Muốn cài thẳng không qua menu: `./install.sh --install`.

Bộ cài đặt mọi thứ vào `~/.claude/agent-team/` và đặt một shortcut **RunTeam** ra Desktop. Cuối bước cài, bộ cài còn **thiết lập giọng nói** theo ngôn ngữ bạn đã chọn (tùy chọn, bỏ qua được): tiếng Việt/Anh tải giọng đọc sau khi hỏi xác nhận một lần; tiếng Nhật kiểm tra VOICEVOX bạn đang chạy. Gói cài (`bundles/`) đã có sẵn trong repo nên không cần dựng thêm. Nếu `./install.sh` báo `permission denied`, chạy `bash install.sh`.

### Windows 10/11

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Menu giống macOS. Cần Python ≥ 3.10, Git for Windows, Claude Code đã đăng nhập; không chạy bằng quyền Administrator. Chi tiết và giới hạn: [docs/INSTALLATION.md](docs/INSTALLATION.md).

### Menu cài đặt

| Mục | Việc |
|---|---|
| `[1]` Cài DEV Team | Cài team và shortcut RunTeam (không hỏi thêm) |
| `[2]` Mở DEV Team | Mở team, hỏi một câu xác nhận |
| `[3]` Cập nhật | `[1]` team, `[2]` bộ cài (Manager) |
| `[4]` Sửa chữa / Tiếp tục | Khôi phục file hỏng, thiếu |
| `[5]` Gỡ cài đặt | `[1]` team, `[2]` bộ cài |
| `[6]` Ngôn ngữ | VI / EN / 日本語 |

## Mở team

Chọn **`[2] Mở DEV Team`** trong menu (hoặc bấm shortcut RunTeam trên Desktop). Terminal cho bạn **chọn ngôn ngữ** (Enter = ngôn ngữ đang dùng) rồi hỏi **một câu duy nhất**: *"Bạn có cho phép Claude truy cập đầy đủ máy tính để team làm việc không? [Y/n]"*. Bấm Enter (hoặc `y`) để chạy, gõ `n` để hủy. Sau đó mở trang **http://127.0.0.1:8787/** (địa chỉ đầy đủ kèm mã truy cập được in trong terminal) và gõ yêu cầu cho Team Lead.

Hướng dẫn dùng trang web và quy trình tạo team: [docs/USAGE.md](docs/USAGE.md).

## Dùng team

Trang web có chat với Team Lead, văn phòng 3D/2D, sự kiện thật và thanh thời gian. Điểm chính:

- **Giao việc**: gõ yêu cầu trong chat (Enter gửi, Shift+Enter xuống dòng; nút kẹp giấy hoặc kéo-thả để đính kèm file và ảnh; nút `@` gọi tên một thành viên để giao việc trực tiếp).
- **Văn phòng**: 3D kéo để xoay, giữ nút giữa chuột (hoặc Shift) và kéo để dịch camera, cuộn để phóng to, bấm vào người để xem thẻ. Tin nhắn của agent hiện thành biểu tượng thư nhỏ (rê chuột để đọc). Khi giao việc, người giao cầm hồ sơ đi đến người nhận; lúc rảnh, nhân viên ra sofa, bàn tròn nghỉ, ăn uống hoặc xem điện thoại. Thanh trạng thái dưới tên cho biết đang làm hay rảnh.
- **Tạo team mới**: gõ yêu cầu, ví dụ *"Tạo Team DEV gồm Backend, Frontend, QA cho dự án SaaS Python"*. Quy trình: Brief → Cơ cấu → Nghiên cứu và Agent → Skill → QA độc lập → Bàn giao source. Lead **dừng chờ bạn duyệt** ở các cổng quan trọng; đẩy lên Git, phát hành, cài thêm thư viện luôn cần bạn xác nhận từng bước. Kết quả nằm ở thư mục `results/` của workspace. Mở team vừa tạo bằng `/runteam --<id>` hoặc `agent-team run <id>`.
- Chi tiết từng thành phần của trang: [docs/USAGE.md](docs/USAGE.md).

### Team làm việc thế nào

- **Chỉ báo "xong" khi đã kiểm**: `qa-validator` kiểm độc lập đúng bản sẽ giao (kể cả gói zip đóng lại cuối cùng). Lead kèm bảng tiêu chí và bằng chứng (lệnh, file, log). Phần chưa chạy được ghi `NOT_RUN`, bị chặn ghi `BLOCKED`.
- **Hỏi bạn ít mà đúng chỗ**: việc đã giao, đảo ngược được, trong dự án thì team làm luôn rồi báo. Việc xóa, làm trống dữ liệu, ghi vào bản cài chưa giao, cài đặt, publish, bí mật, mở rộng quyền thì Lead hỏi một câu có/không.
- **Bị chặn thì dừng**: khi hook hoặc luật cấm chặn một thao tác, thành viên dừng và báo nguyên văn lý do, không đổi cách để làm cho bằng được.
- **Quyền mở theo từng việc**: ghi file, chạy lệnh, web đóng sẵn; Lead duyệt, dispatcher mở cho đúng người, đúng task và đóng khi xong. Mỗi job có `results/dispatch-<job>.md` (kế hoạch) và `results/dossier-<job>.md` (hồ sơ).
- **Chat ngắn**: mỗi tin tối đa 2 câu; tin dài quá 300 ký tự, có bảng hoặc danh sách bị từ chối. Chi tiết nằm trong file ở `results/`.
- **Vùng team được ghi**: `results/`, `.claude/skills/` của workspace và thư mục team khác trong `~/.claude/agent-team/teams/` (trừ chính `dev-factory`). Team không sửa mã, cấu hình, hook, agent hay settings của chính mình; `~/.claude/skills/run-meta-team/` chỉ để đọc.

Quy tắc đầy đủ: [team/dev-factory/CLAUDE.md](team/dev-factory/CLAUDE.md) và Skill [run-team](team/dev-factory/.claude/skills/run-team/SKILL.md).

## Sửa team

Có ba mức, tất cả đều **không sửa bản cài gốc** và giữ nguyên khi cập nhật:

| Muốn sửa | Làm ở đâu | Lưu ở đâu |
|---|---|---|
| **Người trong team**: tên, tuổi, giới tính, tính cách, chiều cao, cân nặng, vóc dáng (vai, ngực, eo, hông, tay, đùi, bắp chân, bàn chân, cổ, đầu), khuôn mặt (độ rộng mặt, hàm, mắt, lông mày, mũi, môi, màu mắt, màu môi), 15 kiểu tóc, râu, kính, mũ và **56 món trang phục** (áo, áo khoác, váy liền, quần/váy, tất, giày dép, phụ kiện), mỗi món có 3 đến 5 màu cộng một màu tùy chọn | Menu **Agent** (≡) trên trang web: trang tạo nhân vật có mô hình 3D xoay được, các nút Toàn thân / Khuôn mặt / Thân trên / Chân, Đi bộ / Đứng, Ngẫu nhiên, Về mặc định, Hoàn tác, **Lưu** | `.chat/agents.json` trong workspace (không đổi giọng nói, Skill, quyền) |
| **Skill, MCP** của từng thành viên | Nút **Skill và MCP**, **MCP** trên trang: bật/tắt, sửa SKILL.md bằng form, thêm Skill mới | Workspace; bản cũ ở `.chat/skill-backups/` |
| **Cơ cấu, vai trò, quy trình** của team | Nhờ Team Lead trong chat (qua quy trình duyệt ở trên), hoặc sửa source trong `team/dev-factory/` (nếu bạn phát triển bộ cài) rồi dựng lại gói | Thư mục team sinh ra, hoặc repo |

Sau khi đổi Skill mới hoặc danh sách Skill của thành viên, bấm **Khởi động lại team** trên trang để chắc chắn áp dụng. Giọng nói, đổi ngôn ngữ (VI/EN/日本語) cũng đổi ngay trên trang.

## Cập nhật

```bash
cd CPP && git pull                       # lấy bản mới của bộ cài
./install.sh                             # menu [3] Cập nhật
```

- `[3] → [1]` cập nhật **DEV Team**. Dữ liệu và bản sao lưu của bạn không bị ghi đè.
- `[3] → [2]` cập nhật **bộ cài đặt (Manager)**.
- Hỏng hoặc thiếu file: `[4] Sửa chữa / Tiếp tục DEV Team`. Quay lại bản trước: `agent-team rollback dev-factory`.
- Trang web có **chuông thông báo**: chấm đỏ khi có bản team mới hoặc bộ cài có thay đổi mới trên kho mã. Chuông chỉ báo, không tự cập nhật.
- Sau khi cập nhật, đóng cửa sổ team đang chạy và mở lại (RunTeam). Phiên bản team giữ `1.0.0` có chủ đích; bộ cài tự thay file khi nội dung đổi.
- Lệnh trực tiếp: `M=~/.claude/agent-team/manager/bin/agent-team; $M update dev-factory --bundle bundles/dev-factory --lock bundle.lock.json --allow-unsigned` (tương tự `repair`; `$M status dev-factory` xem phiên bản). Gói trong repo chưa được ký nên phải có `--allow-unsigned`; Manager vẫn kiểm digest từng file. Menu `[3]` tự thêm cờ này.
- Team phải đang tắt thì mới cập nhật được; nếu không, Manager báo "Team đang chạy ở một cửa sổ khác".

Chi tiết: [docs/UPDATE.md](docs/UPDATE.md).

## Gỡ cài đặt

Chạy `./install.sh` rồi chọn **`[5] Gỡ cài đặt`**:

- `[1] Gỡ DEV Team`: hỏi hai câu `[y/N]` (Enter = N): có gỡ team không, và có xóa luôn dữ liệu và bản sao lưu không. Gỡ xong, shortcut RunTeam trên Desktop cũng bị xóa.
- `[2] Gỡ bộ cài đặt`: chỉ xóa thư mục bộ cài này (hỏi `[y/N]`). Team đã cài và các team bạn tạo ra không bị động tới.

- **Xóa một team do Factory tạo ra**: team sinh ra chỉ là một thư mục trong workspace (mặc định `~/DevFactory`) và một dòng trong sổ đăng ký. Xóa thư mục đó bằng Finder hoặc terminal của bạn (team không tự xóa file của bạn); sổ đăng ký tự bỏ team không còn thư mục. Xem danh sách bằng `agent-team teams`.
- **Xóa dữ liệu**: `.chat/` (hội thoại, `agents.json`, bản sao lưu Skill) và `results/` (kết quả, ghi nhớ) nằm trong workspace; chỉ bị xóa khi bạn chọn xóa dữ liệu ở bước gỡ hoặc xóa thư mục workspace.

Chi tiết: [docs/UNINSTALL.md](docs/UNINSTALL.md).

## Lệnh Manager

```bash
M=~/.claude/agent-team/manager/bin/agent-team
$M status dev-factory      # phiên bản, trạng thái
$M list                    # các team đã cài
$M start dev-factory --workspace ~/DevFactory   # mở team
$M teams                   # các team Factory đã tạo
$M register <thư mục team> # đăng ký một team (manifest.json + run-team.sh)
$M run <id>                # mở một team đã tạo (hoặc /runteam --<id> trong Claude Code)
$M update | repair | rollback | uninstall dev-factory
$M language vi|en|ja
```

Trong thư mục team: `bash run-team.sh check`, `--vi/--en/--ja`, `voice-vi`, `voice-ja`. Trong Claude Code ở bất kỳ thư mục nào: `/run-team` mở team gốc.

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

## Meta-Team

Meta-Team (đánh giá và đề xuất cải thiện Agent, Team) nằm cùng repo, ở nhánh riêng [`MetaTeam`](https://github.com/loinq-source/CPP/tree/MetaTeam).

## Nhánh và phiên bản

| Nhánh | Nội dung | Tag phiên bản |
|---|---|---|
| `AgentTeam` (mặc định) | Agent Team: bộ cài, Manager, source `dev-factory` | `AgentTeam-v<phiên bản>` |
| `MetaTeam` | Meta-Team và skill `/run-meta-team` | `MetaTeam-v<phiên bản>` |

Nhánh `main` cũ đã bỏ. Bản clone cũ đang ở `main`: chạy `git fetch origin && git switch AgentTeam` (thư mục bộ cài cũng vậy, để chuông cập nhật hoạt động lại).

## Nguồn

Mọi thông tin trong README này lấy từ mã nguồn và tài liệu của chính repo; bên ngoài là tài liệu chính thức của các công cụ được dùng.

**Trong repo**
- Menu và luồng cài, cập nhật, gỡ: [setup/main.py](setup/main.py), [setup/install_menu.py](setup/install_menu.py), [setup/update_menu.py](setup/update_menu.py), [setup/uninstall_menu.py](setup/uninstall_menu.py), [locales/vi.json](locales/vi.json)
- Lệnh của Manager: [manager/cli.py](manager/cli.py), vị trí cài và shortcut: [manager/install.py](manager/install.py)
- Phiên bản, digest: [bundle.lock.json](bundle.lock.json), [team/dev-factory/manifest.json](team/dev-factory/manifest.json), [team/dev-factory/version.json](team/dev-factory/version.json)
- Thành phần team (Lead + 10 teammate) và lịch sử: [team/dev-factory/manifest.json](team/dev-factory/manifest.json), [team/dev-factory/CHANGELOG.md](team/dev-factory/CHANGELOG.md)
- Lệnh mở team và cờ: [team/dev-factory/run-team.sh](team/dev-factory/run-team.sh)
- Cách team làm việc, quyền và giới hạn: [team/dev-factory/CLAUDE.md](team/dev-factory/CLAUDE.md), [team/dev-factory/.claude/team.settings.json](team/dev-factory/.claude/team.settings.json), [team/dev-factory/web/chat.py](team/dev-factory/web/chat.py)

**Bên ngoài**
- Claude Code: https://code.claude.com/docs/en/overview
- Python: https://www.python.org/downloads/
- Git: https://git-scm.com/downloads, Git for Windows: https://gitforwindows.org/
- Kho mã của dự án: https://github.com/loinq-source/CPP
