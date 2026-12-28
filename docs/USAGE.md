# Dùng DEV Team

Sau khi [cài đặt](INSTALLATION.md), tài liệu này hướng dẫn mở team, dùng trang web và tạo một team mới.

## 1. Mở team

Có bốn cách, kết quả giống nhau:

- Bấm shortcut **RunTeam** trên Desktop.
- Trong **bất kỳ thư mục nào**, mở Claude Code và gõ **`/run-team`**: skill toàn cục này (cài ở `~/.claude/skills/run-team/` cùng lúc cài team, gỡ cùng team) mở một cửa sổ terminal mới chạy đúng như shortcut. Skill cùng tên của người dùng không bị ghi đè. Trong thư mục team, `/run-team` vẫn là quy trình của Team Lead.
- Team do DEV Factory **sinh ra** không dùng `/run-team` (đó là team gốc) mà dùng skill toàn cục thứ hai **`/runteam --<id>`** (cài ở `~/.claude/skills/runteam/`, cùng lúc và gỡ cùng lúc với `/run-team`, cũng không ghi đè skill cùng tên của bạn). `<id>` là `id` trong `manifest.json` của team đó: `/runteam --dev` mở team `dev`, team thứ hai cùng loại là `--dev2`, `--dev3`, hoặc id bạn tự đặt như `--devinter`, `--devinter2`. Id không tồn tại thì lệnh in danh sách id hiện có. Team sinh ra chạy ngay trong thư mục của nó (đó là nơi làm việc, phải nằm trong thư mục home), theo ngôn ngữ bạn chọn, tự hỏi một câu xác nhận trong terminal như team gốc, và dùng chung gói giọng nói `~/.claude/agent-team/models/` với team gốc. Terminal: `agent-team teams` (liệt kê id và thư mục), `agent-team register <thư mục team>` (đăng ký một team có `manifest.json` + `run-team.sh`; Manager cũng tự tìm trong `~/DevFactory`), `agent-team run <id>` (mở team).
- Chạy `./install.sh` rồi chọn **`[2] Mở DEV Team`**.
- Dùng lệnh:
  ```bash
  ~/.claude/agent-team/manager/bin/agent-team start dev-factory --workspace ~/DevFactory
  ```

`--workspace` là thư mục làm việc của team: phải nằm **trong thư mục home của bạn** (không phải chính home, không phải `~/.claude`). Team chỉ đọc và ghi trong thư mục này. Bản team được chép vào `<workspace>/dev-factory/`; thư mục có sẵn không bị ghi đè.

### Ngôn ngữ và một câu hỏi lúc mở

1. **Chọn ngôn ngữ** (chỉ khi bạn mở bằng terminal và không chỉ định `--vi`/`--en`/`--ja`): `[1]` Tiếng Việt, `[2]` English, `[3]` 日本語. Bấm Enter để giữ ngôn ngữ đang dùng (mặc định tiếng Việt). Mọi thông báo của lệnh mở team sau đó đều theo ngôn ngữ này. Ngôn ngữ cũng đổi được ngay trên trang web.
2. **Một câu hỏi duy nhất:** *"Bạn có cho phép Claude truy cập đầy đủ máy tính để team làm việc không? [Y/n]"*. **Enter hoặc `y` = cho phép** (mặc định); `n` = hủy. Câu hỏi hiện ở **mỗi lần mở** và không được nhớ. Phía trên nó có một đoạn nói rõ: vì chưa có sandbox, team có thể truy cập mọi thứ tài khoản của bạn truy cập được, hook và luật chỉ là lớp phụ, nên **đừng mở team trong thư mục chứa bí mật hay dữ liệu quan trọng.** Câu hỏi chỉ hỏi một lần dù bạn mở bằng menu, shortcut hay chạy `run-team.sh` trực tiếp. Không có terminal (chạy trong script) thì team không chạy.

Sau đó Claude Code mở trong terminal với team, và trình duyệt mở trang web của team. Trạng thái cài đặt không bị đổi thành `READY` dù bạn trả lời có.

### Hộp thoại quyền

Claude Code vẫn hỏi bạn trước khi làm nhiều việc (chạy lệnh, ghi file...). Hộp thoại này hiện **trong cửa sổ terminal**, không phải trên trang web. Nếu trang web im lặng và Team Lead không trả lời, hãy nhìn vào terminal xem có hộp thoại nào đang chờ bạn duyệt không.

## 2. Trang web của team

Địa chỉ: **http://127.0.0.1:8787/**. Nếu cổng 8787 đang bận, team lấy một cổng trống khác. Địa chỉ đầy đủ có kèm mã truy cập (`?t=...`) được in ra terminal, dòng bắt đầu bằng `Open:`. Mã này chỉ đúng cho một lần chạy và trang chỉ mở được từ máy bạn.

| Thành phần | Dùng để |
|---|---|
| **Chat với team** | Gõ yêu cầu cho Team Lead (Enter để gửi, Shift+Enter xuống dòng). Tin dài được rút gọn, có nút "Xem thêm" |
| **Chuông thông báo** (bên trái nút 3D) | Có chấm đỏ khi có **bản team mới** (bộ cài nhớ có build khác bản đang chạy) hoặc **bộ cài có thay đổi mới** (thư mục bộ cài là git và đang tụt so với kho mã). Bấm chuông để xem cách cập nhật. Trang chỉ báo, không tự cập nhật; kiểm tra kho mã (`git fetch`, tối đa 30 phút một lần) tắt bằng `AGENT_TEAM_NO_UPDATE_CHECK=1` |
| **Văn phòng 3D / 2D** (nút 3D, 2D ở trên) | Xem team làm việc. 3D: kéo để xoay, giữ nút giữa chuột (hoặc Shift) kéo để dịch camera, cuộn để phóng to, bấm vào một người để xem thẻ thông tin. 2D: sơ đồ nhìn từ trên xuống, cùng dữ liệu |
| **Sự kiện thật** | Bảng các lệnh team thực sự đã chạy (không có nội dung file hay kết quả lệnh) |
| **Thanh thời gian** | Kéo lùi để xem lại team đã làm gì; nút **Trực tiếp** quay về hiện tại |
| **Agent** (menu ≡) | Trang tạo nhân vật: mô hình 3D xoay được, chỉnh vóc dáng, khuôn mặt, tóc và 56 món trang phục nhiều màu cho từng người; lưu ở `.chat/agents.json` |
| **VI / EN / 日本語** | Đổi ngôn ngữ trang và ngôn ngữ làm việc của team |
| **Giọng nói: bật/tắt** | Đọc to các câu trả lời mới của Lead bằng giọng trình duyệt (không gửi đi đâu) |
| **MCP** | Xem và bật/tắt các kết nối MCP của team |
| **Skill và MCP** | Bật/tắt Skill và MCP cho từng agent. Bấm tên một Skill để sửa SKILL.md bằng form (7 mục có chú thích, có thể bắt đầu từ Skill sẵn có), rồi **Lưu** hoặc **Huỷ**. Nút **+ Thêm skill** của mỗi thành viên tạo Skill mới và tự thêm vào danh sách `skills:` của người đó. Bản cũ được lưu ở `.chat/skill-backups/`; bản bạn sửa không bị ghi đè khi bộ cài làm mới team. Nội dung bị từ chối nếu có lệnh nhúng, bí mật, hoặc tên/mô tả sai quy tắc. Sửa Skill đang có thì Claude Code thường nhận ngay; Skill mới hoặc đổi danh sách của thành viên thì bấm **Khởi động lại team** để chắc chắn áp dụng |
| **Ẩn chat** | Thu cột chat để văn phòng rộng hơn |

### Đọc văn phòng

- **Sếp** (bạn) ngồi trong **phòng kính riêng** ở góc sau bên phải.
- **Bàn đầu**, gần phòng Sếp nhất: **Team Lead** và **Điều phối**. Hai hàng còn lại là các teammate chuyên môn, hàng xa Sếp nhất có cả Công cụ MCP.
- Agent đang làm việc có **vòng xanh** quanh ghế và dấu chấm xanh trên nhãn tên. Số cạnh tên là số sự kiện của agent đó.
- (Chỉ ở **2D**) **đường nét đứt có phong thư chạy** nối hai agent khi họ vừa trao đổi với nhau (gửi tin hoặc giao việc) trong 15 giây gần nhất. Phong thư chạy theo chiều gửi; hội thoại hai chiều hiện thành hai đường. Màu theo agent gửi, mờ dần khi cũ. Đường này chỉ vẽ từ **trao đổi có thật** ghi trong log, nên team phải thật sự gửi tin giữa các agent thì mới thấy.

## 3. Tạo một team mới

Gõ vào chat điều bạn muốn, ví dụ: *"Tạo Team DEV gồm Backend, Frontend, QA cho dự án SaaS Python"*. Team Lead làm theo các bước, và **dừng lại chờ bạn duyệt** ở những chỗ quan trọng:

1. **Brief**: Lead chuẩn hóa yêu cầu, bạn duyệt.
2. **Cơ cấu**: chọn các vai thật sự cần, bạn duyệt.
3. **Nghiên cứu và Agent**: nghiên cứu có nguồn, tạo định nghĩa Agent cho từng vai.
4. **Skill**: tạo Skill riêng cho từng vai, kèm test case.
5. **QA độc lập**, rồi **bàn giao**: source team mới, sơ đồ và báo cáo kiểm tra.

Team mới nằm ở thư mục bạn chọn, độc lập với Factory. Đẩy lên Git, phát hành hay cài đặt luôn cần bạn xác nhận từng bước. Kết quả của team được ghi vào thư mục `results/` (nơi duy nhất team được ghi).

## 4. Đội ngũ

Team gồm **1 Team Lead** (phiên chính, không phải một Agent riêng) và **10 teammate**:

| Vai | Việc chính |
|---|---|
| Research | Nghiên cứu có nguồn |
| Skill | Thiết kế và viết Skill |
| Architect | Thiết kế cơ cấu team |
| Backend, Frontend | Làm phần kỹ thuật |
| QA | Kiểm tra độc lập |
| Release | Đóng gói, bàn giao |
| Điều phối (Dispatcher) | Chia việc, chọn mức model vừa đủ cho từng việc |
| Công cụ MCP (MCP curator) | Chọn và quản lý kết nối MCP |
| Nhân sự (Staff creator) | Tạo và sửa hồ sơ nhân viên của team đầu ra (tên, tính cách, giọng nói), không đụng Skill, quyền, MCP |

Team còn **ghi nhớ bài học** vào `results/memory/` khi làm việc; ghi nhớ giữ lại sau khi cập nhật.

## 5. Lệnh hữu ích

Chạy trong thư mục team (`<workspace>/dev-factory/`):

```bash
bash run-team.sh check        # cho biết còn thiếu gì
bash run-team.sh --en         # mở team bằng tiếng Anh (--vi, --ja tương tự)
bash run-team.sh voice-vi     # cài giọng đọc tiếng Việt (hỏi xác nhận, tải khoảng 1,2 GB)
bash run-team.sh voice-ja     # cài gói giọng tiếng Nhật VOICEVOX (tải ~150 MB sau một lần xác nhận)
```

### Giọng đọc tiếng Nhật (VOICEVOX)

Gói chạy **offline**, 10 giọng khác nhau (5 nữ, 5 nam), mỗi thành viên một giọng:

1. Chạy `bash run-team.sh --ja voice-ja`. Lệnh liệt kê file sẽ tải (kèm dung lượng, kiểm SHA-256), in điều khoản và dòng credit, hỏi `[y/N]` **một lần** rồi cài vào `models/voice-ja/`. Chọn tiếng Nhật lúc cài thì bộ cài đã chạy lệnh này ở cuối bước cài.
2. Dùng giọng nào cũng **phải ghi credit**: `VOICEVOX Nemo`, `VOICEVOX:剣崎雌雄`, `VOICEVOX:玄野武宏` (điều khoản: https://voicevox.hiroshiba.jp/term/).
3. Muốn dùng ứng dụng VOICEVOX tự bật thay vì gói: `bash run-team.sh voice-ja app`.

Các giọng đọc cục bộ (tiếng Việt, tiếng Nhật) là tùy chọn và tách khỏi nút "Giọng nói" trên trang web (nút đó dùng giọng của trình duyệt). Xem [team/dev-factory/voice/README.md](../team/dev-factory/voice/README.md). Giọng tiếng Nhật mới thử với engine giả, **chưa thử với VOICEVOX thật**.

## Nguồn

- Cách mở team, chọn ngôn ngữ, câu hỏi xác nhận, cờ và lệnh: [team/dev-factory/run-team.sh](../team/dev-factory/run-team.sh), [manager/launch.py](../manager/launch.py), [setup/update_menu.py](../setup/update_menu.py) (hàm `open_factory`), [locales/vi.json](../locales/vi.json)
- Trang web (chat, 2D/3D, thanh thời gian, đường truyền tin, đa ngôn ngữ, giọng nói): [team/dev-factory/web/static/index.html](../team/dev-factory/web/static/index.html), [team/dev-factory/web/server.py](../team/dev-factory/web/server.py)
- Ghi người nhận tin cho đường truyền tin (chỉ tên, không có nội dung): [team/dev-factory/.claude/hooks/audit_log.py](../team/dev-factory/.claude/hooks/audit_log.py)
- Cài đặt agent, MCP, ngôn ngữ: [docs/ARCHITECTURE.md](ARCHITECTURE.md) (các mục "Agent settings", "Language switch")
- Giọng đọc cục bộ: [team/dev-factory/voice/README.md](../team/dev-factory/voice/README.md), [team/dev-factory/voice/voice_ja.py](../team/dev-factory/voice/voice_ja.py); VOICEVOX: https://voicevox.hiroshiba.jp/ , https://github.com/VOICEVOX/voicevox_engine
- Đội ngũ 10 teammate: [team/dev-factory/manifest.json](../team/dev-factory/manifest.json); quy trình tạo team: [team/dev-factory/docs/WORKFLOW.md](../team/dev-factory/docs/WORKFLOW.md)
- Bộ nhớ của team: [docs/ARCHITECTURE.md](ARCHITECTURE.md) (mục "Team memory")
- Hộp thoại quyền của Claude Code: https://code.claude.com/docs/en/overview

## Xuất team cho người khác

Trên trang của team, mở menu ☰ và bấm **Xuất team (zip)**. Hộp thoại có ô **Xuất cả data của team** (mặc định không tick), sau đó máy hỏi nơi lưu file.

- Không tick: chỉ có team (agent, skill, hook, trang web, giọng nói, tên và ngoại hình đã đổi).
- Có tick: thêm chat, `results/` và `project/`. Thư mục dự án nằm ngoài team không được xuất.
- Không bao giờ xuất: file trông giống bí mật (`.env`, key, credentials), id phiên, quyết định cấp quyền, kết nối MCP, `node_modules`, `.git`.

Người nhận giải nén zip rồi chạy `bash setup.sh` (macOS có thể bấm đúp `setup.command`). Team được cài vào `~/DevFactory/<id>`, không ghi đè team đã có, và tự mở. Máy cần Claude Code đã đăng nhập và Python 3.10 trở lên; không cần cài Manager.
