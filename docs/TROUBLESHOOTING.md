# Xử lý lỗi thường gặp

Tìm theo thông báo lỗi bạn thấy. Chưa thấy lỗi của mình ở đây? Xem file bằng chứng trong `~/.claude/agent-team/logs/` và chạy `~/.claude/agent-team/manager/bin/agent-team status dev-factory`.

## Khi cài đặt

### `permission denied: ./install.sh`
File chưa có quyền thực thi trên bản bạn clone. Chạy bằng `bash install.sh`, hoặc `chmod +x install.sh`. Bản mới của repo đã sửa sẵn quyền này; chạy `git pull` để lấy.

### `ERROR: bundles/dev-factory or bundle.lock.json is missing` (mã thoát 20)
Thư mục bạn đang chạy không phải một bộ cài đầy đủ (thiếu `bundles/` hoặc `bundle.lock.json`). Clone lại repo, hoặc nếu bạn đã xóa chúng, chạy `python3 packaging/build_installer.py` để dựng lại.

### `ERROR: Python >= 3.10 is required` (mã thoát 21)
Cài Python 3.10 trở lên (https://www.python.org/downloads/). Nếu máy có nhiều bản Python, chỉ định bản dùng: `AGENT_TEAM_PYTHON=/đường/dẫn/python3 ./install.sh`.

### `EOFError: EOF when reading a line`
Bạn chạy `install.sh` ở nơi không có bàn phím (ví dụ trong một script, hoặc đầu vào bị chuyển hướng). Menu cần được chạy trong một terminal tương tác.

### Bộ cài dừng và nhắc về `CLAUDE_CONFIG_DIR` hoặc symlink
Bộ cài không tự chọn nơi cài khi `CLAUDE_CONFIG_DIR` trỏ đi nơi khác hoặc `~/.claude` là symlink. Bỏ biến đó (hoặc dùng thư mục `.claude` thật) rồi chạy lại.

### Windows: từ chối chạy
Bộ cài không chạy bằng quyền Administrator. Mở một PowerShell thường. Cần Git for Windows để có `bash.exe`.

## Khi mở team

### `agent-team: error: unrecognized arguments: --trial-unverified`
Lệnh `agent-team` trên máy là một **bản Manager cũ**, không hiểu cờ mà menu mới gửi. Cập nhật Manager: `./install.sh` → `[3] → [2]`. Nếu sau đó vẫn lỗi, file `~/.claude/agent-team/manager/bin/agent-team` có thể là bản cũ không thuộc bộ cài này (bộ cài cố ý không ghi đè file lạ). Kiểm tra: dòng đầu có `python -m agent_team` là bản cũ. Sao lưu rồi thay bằng bản của bộ cài (xem hàm `install_manager` trong [manager/install.py](../manager/install.py)), hoặc gỡ và cài lại Manager.

### Mở team lên thấy chữ tiếng Anh / không hiểu gì
Chạy `run-team.sh` trong terminal sẽ hiện câu chọn ngôn ngữ (`[1]` Tiếng Việt, `[2]` English, `[3]` 日本語); Enter giữ ngôn ngữ đang dùng. Bản cũ của `run-team.sh` chỉ dịch một câu hỏi và để các dòng còn lại bằng tiếng Anh: cập nhật team (`[3] → [1]`). Chỉ định thẳng bằng `bash run-team.sh --vi` (hoặc `--en`, `--ja`). Phần giao diện của chính Claude Code (khung nhập, hộp thoại quyền) do Claude Code quyết định ngôn ngữ, không phải bộ cài này.

### Trang web báo `forbidden` (HTTP 403)
Bạn mở `http://127.0.0.1:8787/` **không có mã truy cập**. Dùng đúng địa chỉ có `?t=...` in ra terminal (dòng `Open:`). Mã chỉ đúng cho một lần chạy; mở lại team thì có mã mới.

### Trang web không mở được / sai cổng
Cổng 8787 có thể đang bận; team tự lấy một cổng trống khác. Xem dòng `Open:` trong terminal để biết địa chỉ thật.

### Team Lead không trả lời
Kiểm tra theo thứ tự:
1. Nhìn **cửa sổ terminal** của Claude Code: có hộp thoại quyền nào đang chờ bạn duyệt không?
2. Bảng **Sự kiện thật** trên trang có dòng mới không? Nếu có, Lead đang làm việc.
3. Lead có thể đang chuẩn hóa yêu cầu thành brief và chờ bạn duyệt trong chat.
4. Cửa sổ terminal của team còn mở không? Khi nó đóng, máy chủ web dừng theo.

### Bộ cài báo "Chưa cài giọng nói" ở cuối bước cài
Không phải lỗi: giọng nói là tùy chọn và việc cài team đã xong. Bộ cài in sẵn lệnh để làm sau (`bash bundles/dev-factory/run-team.sh --<ngôn ngữ> voice-vi` hoặc `voice-ja`). Muốn bỏ hẳn bước này, đặt `AGENT_TEAM_SKIP_VOICE=1`.

### `VOICEVOX is not reachable` khi chạy `voice-ja app`
(Chỉ ở chế độ app; chế độ mặc định là gói offline.) VOICEVOX chưa chạy, hoặc chạy ở cổng khác. Bật ứng dụng VOICEVOX (hoặc Docker/engine) rồi chạy lại. Cổng khác 50021: đặt `AGENT_TEAM_VOICEVOX_URL=http://127.0.0.1:<cổng>`. Địa chỉ không phải máy này bị từ chối có chủ đích. Xem [USAGE.md](USAGE.md).

### Không thấy đường nét đứt giữa các agent
Đường nối chỉ hiện khi hai agent **thật sự** trao đổi (công cụ `SendMessage`, hoặc Lead giao việc cho teammate) trong 15 giây gần nhất. Team đang chờ việc thì không có đường nào. Xem bảng "Sự kiện thật": có dòng `SendMessage` hoặc `Agent` là có trao đổi. Các sự kiện ghi trước khi cập nhật không có thông tin người nhận nên không vẽ được.

### Trang bị nháy liên tục
Đây là lỗi của các bản trang cũ (giao diện bị dựng lại mỗi 1,5 giây). Cập nhật team (`[3] → [1]`) và tải lại trang.

### `/runteam --<id>` báo không có team với id đó (`TEAM_UNKNOWN`)
Lệnh in danh sách id hiện có (`agent-team teams` cũng in). Team vừa sinh ra mà chưa có trong danh sách: chạy `agent-team register <thư mục team>` (thư mục phải nằm trong thư mục home, có `manifest.json` với `id` và `run-team.sh` ở gốc), hoặc để team trong `~/DevFactory` để Manager tự tìm. `TEAM_ID_TAKEN`: id đó đang thuộc thư mục khác, hãy đặt id khác (ví dụ `dev2`). Không có lệnh `/runteam` trong Claude Code: skill chỉ có sau khi cài hoặc cập nhật team (và bị gỡ cùng team); từ terminal vẫn dùng `agent-team run <id>`.

### Team sinh ra hỏi lại câu xác nhận hoặc không có giọng nói
Team sinh ra tự hỏi một câu xác nhận trong terminal của nó (Enter = đồng ý); không có terminal thì không chạy, đúng như team gốc. Giọng nói dùng chung gói ở `~/.claude/agent-team/models/`: nếu thiếu, chạy `bash run-team.sh voice-vi` (hoặc `voice-ja`) trong thư mục team một lần; các team khác dùng lại.

### Chữ tiếng Việt/Nhật bị méo trên Windows
Đã sửa trong bản mới (đọc và ghi UTF-8). Cập nhật team.

## Khi cập nhật, sửa chữa, gỡ

### "đang có phiên chạy" / không cập nhật hoặc gỡ được
Đóng cửa sổ team đang mở rồi thử lại. Cửa sổ chỉ bị đóng đột ngột thì không chặn nữa.

### Danh sách "xung đột" / "file được giữ lại"
Đó là file bạn đã sửa tay sau khi cài. Bộ cài cố ý không ghi đè hay xóa chúng. Muốn dùng bản gốc, xóa file đó rồi chạy `[4] Sửa chữa`.

### Cập nhật báo "đã mới nhất" nhưng bạn đã `git pull`
Gói cài không đổi nội dung so với bản đã cài (số phiên bản vẫn là `1.0.0` có chủ đích). Kiểm tra `git log` xem `git pull` có lấy commit mới không.

## Nguồn

- Mã thoát 20 và 21: [install.sh](../install.sh)
- Cờ `--trial-unverified`: [manager/cli.py](../manager/cli.py), [setup/update_menu.py](../setup/update_menu.py)
- Mã truy cập, cổng, 403: [team/dev-factory/web/server.py](../team/dev-factory/web/server.py)
- Đường truyền tin: [team/dev-factory/web/static/index.html](../team/dev-factory/web/static/index.html), [team/dev-factory/.claude/hooks/audit_log.py](../team/dev-factory/.claude/hooks/audit_log.py)
- Lỗi UTF-8 trên Windows: [docs/ARCHITECTURE.md](ARCHITECTURE.md) (mục "Voice chat on/off and the Windows codepage fix")
- Python: https://www.python.org/downloads/ · Git for Windows: https://gitforwindows.org/
