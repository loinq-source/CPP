# CPP-TeamAgent — Tài liệu dự án dễ hiểu

**Phiên bản tài liệu:** R09 (điều chỉnh phạm vi theo xác nhận của người dùng, 14/12/2026). **Team:** `dev-factory` 1.0.0. **Trạng thái:** Draft, chưa nghiệm thu thực tế.

## 1. Mục tiêu — Dự án dùng để làm gì?

CPP-TeamAgent là bộ cài đặt và quản lý **một Team duy nhất: DEV Factory**, được đóng gói sẵn trong bộ cài. DEV Factory là đội AI chuyên nghiên cứu, thiết kế, xây dựng, kiểm thử và đóng gói các Team khác theo yêu cầu, ví dụ BA Team, SEO Team hoặc DEV Team. Các Team này là sản phẩm đầu ra, không phải Team có sẵn trong bộ cài. Không có danh sách lựa chọn Team để cài hoặc cơ chế tải nhiều Team từ Git.

Người dùng cài DEV Factory, mở Team, nhập yêu cầu và nhận mã nguồn Team mới sau khi đội ngũ nghiên cứu, thiết kế, xây dựng và kiểm tra. Việc phát hành hoặc cài Team mới cần người dùng phê duyệt riêng.

```mermaid
flowchart TD
 A[Người dùng] --> B[Bộ cài CPP-TeamAgent]
 B --> C[Manager]
 C -->|Cài bundle có sẵn| D[DEV Factory trong .claude]
 D -->|Khởi động| F[Leader và các thành viên]
 A -->|Yêu cầu tạo Team| F
 F -->|Nghiên cứu, xây dựng, kiểm thử| E[Mã nguồn Team mới]
 E --> G[BA Team]
 E --> H[DEV Team]
 E --> I[Team khác theo yêu cầu]
```

*Hình 1 — Mục đích và kiến trúc tổng thể.*

**Chú thích:** Ô chữ nhật là người hoặc thành phần; mũi tên là hướng chuyển giao công việc.

**Giải thích:** Người dùng mở bộ cài; bộ cài giao việc cho Manager; Manager cài và mở DEV Factory; DEV Factory tạo mã nguồn Team theo yêu cầu. Manager là chương trình Python, không phải thành viên AI. Các nhánh BA Team, DEV Team và Team khác chỉ minh họa sản phẩm đầu ra; chúng không tự động được cài bởi Manager. **Nguyên tắc: một bộ cài → một DEV Factory → nhiều sản phẩm Team theo yêu cầu.**

## 2. Input và cấu hình — Cấu trúc dự án trước khi cài

```text
CPP-TeamAgent/
├── install.sh / install.ps1 # Mở bộ cài
├── setup/                   # Menu cài đặt
├── manager/                 # Xử lý cài đặt và quản lý
├── team/dev-factory/        # Mã nguồn Team
├── bundles/dev-factory/     # Bản đóng gói để cài
├── packaging/               # Công cụ đóng gói
├── catalog/                 # Tệp danh mục còn rỗng, không dùng để chọn Team
├── locales/                 # Ngôn ngữ menu
├── schemas/                 # Kiểm tra cấu trúc JSON
├── tests/                   # Kiểm thử bộ cài
├── docs/                    # Tài liệu
└── .github/                 # CI
```

*Sơ đồ thư mục 1 — Các thành phần chính của repository.*

**Giải thích từng thư mục:**

| Thành phần | Chứa gì và dùng để làm gì? |
|---|---|
| `install.sh`, `install.ps1` | Mở bộ cài trên môi trường Bash hoặc PowerShell. |
| `setup/` | Menu chọn ngôn ngữ, cài, cập nhật và gỡ Team. |
| `manager/` | Chương trình thực hiện các thao tác trên file và quản lý phiên bản. |
| `team/dev-factory/` | Source gốc của DEV Factory, nơi developer sửa code. |
| `bundles/dev-factory/` | Bản sao đã đóng gói để Manager cài đặt. |
| `packaging/` | Tạo, ký và kiểm tra bundle. |
| `catalog/` | Thư mục tồn tại trong source, danh mục hiện rỗng; không phải chức năng lựa chọn hoặc tải Team. |
| `locales/` | Nội dung menu tiếng Việt, Anh, Nhật. |
| `schemas/` | Quy tắc kiểm tra cấu trúc manifest, registry và bundle. |
| `tests/` | Kiểm thử Installer và Manager Broker. |
| `docs/` | Hướng dẫn, kiến trúc, bảo mật và bằng chứng kiểm thử. |
| `.github/` | Quy trình CI trên GitHub. |

**Tại sao có hai bản Team?** Source trong `team/` dùng để phát triển; `packaging/` tạo bundle trong `bundles/` để phân phối. Khi sửa source cần build lại bundle. File `bundle.lock.json` chứa thông tin kiểm tra tính toàn vẹn của bản đóng gói.

## 3. Luồng xử lý — Khi bấm cài Team, hệ thống tự sắp xếp file như thế nào?

Bộ cài chỉ cài DEV Factory từ bundle có sẵn trong repository. Người dùng không chọn Team hay nguồn tải; Manager luôn xử lý bundle DEV Factory. Manager tự xác định HOME và vị trí `.claude`, không cần AI phân loại file.

### 3.0. Người dùng thao tác thế nào?

Chạy `./install.sh` (mở menu trên macOS; Windows dùng `install.ps1`). Chọn VI, EN hoặc JA. Hộp chọn thư mục yêu cầu chọn đúng `.claude` của tài khoản hiện tại, không phải một thư mục tùy ý. Nếu không mở được hộp thoại, bộ cài hiển thị đường dẫn mặc định và chờ xác nhận. Chọn [1] để cài; menu in bản xem trước rồi tự thực hiện, không hỏi xác nhận lần nữa. Trường hợp còn dữ liệu từ lần gỡ trước, bộ cài hỏi dùng lại hoặc giữ riêng. Lệnh `./install.sh --install` đi thẳng vào luồng cài sau khi chọn ngôn ngữ, bỏ qua menu và hộp chọn thư mục.

| Mục menu | Tác dụng |
|---|---|
| [1] Cài DEV Team | Cài bundle có sẵn |
| [2] Mở DEV Team | Khởi chạy Team đã cài |
| [3] Cập nhật | Chọn cập nhật Team hoặc Manager |
| [4] Sửa chữa | Khôi phục file thiếu hoặc tiếp tục cài |
| [5] Gỡ cài đặt | Chọn gỡ Team hoặc thư mục bộ cài |
| [6] Ngôn ngữ | Lưu VI/EN/JA cho Team |
| [0] Thoát | Đóng menu |

Menu nằm trong `setup/main.py` (điều phối thao tác), còn `setup/install_menu.py` (chuyển bundle và lock sang Manager) thực hiện nhánh cài đặt. Không cần sudo. Nếu `CLAUDE_CONFIG_DIR` trỏ nơi khác hoặc thư mục `.claude` là symlink, bộ cài từ chối thay vì tự chọn đích.

```mermaid
flowchart TD
 A[Chọn ngôn ngữ và xác nhận .claude] --> A1[Chọn 1: Cài Team]
 A1 --> B[Manager đọc bundle và lock]
 B --> C{Bundle và đích hợp lệ?}
 C -->|Không| X[Dừng cài đặt]
 C -->|Có| D[Sao chép vào thư mục tạm]
 D --> E{Hash đúng?}
 E -->|Không| Y[Rollback và báo lỗi]
 E -->|Có| F[Chuyển vào release chính thức]
 F --> G[Ghi registry và active release]
 G --> H[Chuẩn bị runtime và kiểm tra]
```

*Hình 2 — Luồng tự động cài Team vào `.claude`.*

**Chú thích:** Ô chữ nhật là công đoạn; hình thoi là bước kiểm tra; mũi tên Có/Không biểu thị kết quả kiểm tra.

**Giải thích:** Install chuyển yêu cầu cho Manager. Manager kiểm tra bundle, in bản xem trước (menu tự chấp thuận), sau đó sao chép vào thư mục tạm theo cấu trúc có sẵn. Nếu hash sai, dừng và rollback phần transaction được ghi nhận. Nếu đúng, chuyển sang release chính thức, ghi active release và registry, tạo runtime/profile, ghi ownership, tạo shortcut RunTeam và chạy health check. Cài xong file chưa đồng nghĩa Team đã READY. Cuối luồng menu cài đặt còn thiết lập giọng nói tùy chọn theo ngôn ngữ đã chọn; nếu không thành công, bộ cài vẫn giữ Team đã cài.

### 3.1. Quy tắc tự động phân bổ

Manager giữ nguyên đường dẫn tương đối của file. Ví dụ file Agent trong bundle luôn được đặt vào thư mục Agent tương ứng trong release. `manager/utils.py` xác định thư mục gốc từ HOME; `manager/install.py` thực hiện cài và `manager/bundle.py` hỗ trợ xác minh bundle.

| Nguồn (bên trong bundle) | Đích (bên trong release) | Chức năng |
|---|---|---|
| `.claude/agents/` | `.claude/agents/` | Định nghĩa Agent. |
| `.claude/skills/` | `.claude/skills/` | Các Skill. |
| `.claude/hooks/` | `.claude/hooks/` | Kiểm soát tool. |
| `.claude/team.settings.json` | `.claude/team.settings.json` | Cấu hình riêng của Team. |
| `workflows/` | `workflows/` | Quy trình phối hợp. |
| `scripts/` | `scripts/` | Công cụ hỗ trợ. |
| `web/` | `web/` | Giao diện web. |
| `CLAUDE.md` | `CLAUDE.md` | Luật chung. |
| `manifest.json` | `manifest.json` | Thông tin Team. |
| `run-team.sh` | `run-team.sh` | Script khởi động. |

**Giải thích bảng:** Nguồn là `bundles/dev-factory/`, tức bản phân phối. Đích là `~/.claude/agent-team/teams/dev-factory/releases/1.0.0/`, tức nơi giữ release đã cài. Manager đọc danh sách file tương đối từ bundle.lock.json, kiểm tra đường dẫn an toàn, tạo thư mục cha, sao chép từng file và kiểm tra SHA-256. Thư mục tạm `.staging-<version>-<digest12>` nằm dưới releases/; khi digest toàn cây đúng, đổi tên thành thư mục phiên bản. Gói chưa ký số: hash kiểm tra toàn vẹn, không chứng minh nguồn phát hành đáng tin. Chỉ commit khi hợp lệ. Bảng là ví dụ ánh xạ, không phải danh sách file hard-code.

Ví dụ cụ thể: file `.claude/agents/research-agent.md` trong bundle được nối nguyên đường dẫn tương đối vào release root; Manager không chuyển file này vào Agent toàn cục. Tương tự với từng thư mục Skill và Hook. Khi mở Team, Claude đọc bản project trong workspace chứ không đọc trực tiếp thư mục release như một project đang hoạt động.

### 3.2. Cấu trúc sau khi cài

```text
~/.claude/
├── skills/agent-team/        # Adapter tùy chọn
└── agent-team/
    ├── manager/             # Chương trình quản lý
    ├── registry/            # Danh sách và quyền sở hữu
    ├── config/              # Cấu hình Manager
    ├── locks/               # Khóa và nhật ký giao dịch
    ├── logs/                # Nhật ký
    └── teams/dev-factory/
        ├── active.json      # Release đang dùng
        ├── releases/1.0.0/  # Toàn bộ mã nguồn đã cài
        ├── runtime/         # Môi trường chạy
        ├── profiles/        # Cấu hình theo release
        ├── models/          # Model bổ trợ
        ├── data/            # Dữ liệu cần giữ
        └── backups/         # Dữ liệu phục hồi
```

*Sơ đồ thư mục 2 — Vùng cài đặt riêng trong HOME.*

**Giải thích:** `~` là HOME của tài khoản hiện tại. Manager giữ Team trong `agent-team/`, không trộn Agent và Skill vào cấu hình cá nhân Claude. Adapter trong `skills/agent-team/` là tùy chọn và không ghi đè file cá nhân không thuộc bộ cài.

| Thành phần | Ý nghĩa |
|---|---|
| `manager/` | Chương trình cài, cập nhật, sửa, gỡ và mở Team. |
| `registry/` | Ghi Team đã cài và danh sách file thuộc bộ cài để quản lý an toàn. |
| `config/`, `locks/`, `logs/` | Cấu hình, chống thao tác đồng thời và nhật ký. |
| `active.json`, `releases/` | Chọn phiên bản đang chạy và giữ các phiên bản. |
| `runtime/`, `profiles/`, `models/` | Môi trường, danh mục Skill/quyền và model bổ trợ. |
| `data/`, `backups/` | Dữ liệu phiên và dữ liệu khôi phục. |

Các đường dẫn trong bảng thuộc vùng Manager hoặc thư mục Team như cây trên; đây là layout do source định nghĩa, không phải xác nhận đã cài trên máy. Release được lưu theo version; runtime và profile được phân biệt bằng key `<version>-<12 ký tự đầu digest>` để nhận diện bản khác nội dung dù cùng version.

Ngoài cây trên, Desktop có `RunTeam.command` trên macOS hoặc `RunTeam.cmd` trên Windows — shortcut gọi Manager `run dev-factory`. Nếu shortcut hoặc adapter trùng tên với file không thuộc bộ cài, Manager giữ nguyên và báo xung đột. Chỉ có một shortcut RunTeam, không có shortcut quản lý riêng.

## 4. Cách mở Team sau khi cài

```mermaid
flowchart TD
 A[RunTeam] --> B[Manager đọc active release]
 B --> C[Kiểm tra trạng thái và workspace]
 C --> D[Sao chép Team vào workspace]
 D --> E[run-team.sh]
 E --> F[Claude Main Session]
 E --> G[Web App local]
 G <-->|Chat MCP và hooks| F
```

*Hình 3 — Luồng khởi động và nạp Team vào Claude Code.*

**Chú thích:** Mũi tên một chiều là bước xử lý; mũi tên hai chiều là trao đổi dữ liệu; các ô là chương trình hoặc thành phần.

**Giải thích:** Manager tìm release đang hoạt động, kiểm tra trạng thái và workspace, tạo bản sao tại workspace rồi chạy script của Team. Script mở Claude Code và Web App. Claude chạy từ thư mục Team nên cấu trúc project cung cấp Agent, Skill và CLAUDE.md; team settings được truyền qua `--settings`. Main Session chính là Leader. Việc nạp và phối hợp thực tế vẫn cần nghiệm thu.

Workspace phải là thư mục con hợp lệ trong HOME, không phải HOME hoặc `.claude` toàn cục; mặc định được gợi ý là `~/DevFactory` (thư mục làm việc). Team được tạo tại `<workspace>/dev-factory/` (bản project chứa Agent, Skill, Hook). Nếu thư mục đã tồn tại, Manager đối chiếu tất cả file thuộc release theo hash. File thiếu hoặc khác được phục hồi từ release đã xác minh; file cũ được sao lưu trước vào `<workspace>/.dev-factory-backup-<time>/` (thư mục giữ bản trước khi thay). Các file ngoài manifest như kết quả, chat và ghi chú được giữ nguyên. Nếu gặp symlink hoặc release bị sửa, Manager từ chối.

Có ba cách mở: shortcut RunTeam, menu [2], hoặc lệnh `agent-team start dev-factory --workspace ~/DevFactory` (Manager mở Team trong workspace đã chọn). Shortcut có thể làm mới từ bộ cài local đã lưu khi có gói khác nội dung; không phải tự tải Git. Normal start yêu cầu READY; trial chỉ chấp nhận trạng thái CONFIG_REQUIRED hoặc BLOCKED, không biến trạng thái thành READY. Khi mở thử, người dùng chấp nhận cảnh báo cách ly chưa kiểm chứng và xác nhận quyền truy cập máy ở mỗi lần mở. Claude chạy với permission mode default; các hộp thoại quyền có thể xuất hiện trong terminal, không phải Web App.

Yêu cầu môi trường: Python 3.10+, Bash, Git và Claude Code CLI đã đăng nhập. macOS là mục tiêu chính; Windows hỗ trợ cài và quản lý qua PowerShell/Git Bash nhưng chưa xác minh mở theo đường chuẩn. README ghi Claude Code đã thử 2.1.345; đây là thông tin của repo, không phải lần chạy kiểm thử mới. Native Agent Teams được bật bằng `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`.

## 5. Bên trong DEV Factory có gì?

```text
team/dev-factory/
├── CLAUDE.md                # Luật chung
├── manifest.json            # Thông tin Team
├── version.json             # Phiên bản
├── run-team.sh              # Khởi động
├── .chat/                  # Dữ liệu phiên local, không đóng gói
├── .claude/
│   ├── agents/              # Nhân sự AI
│   ├── skills/              # Cách làm việc
│   ├── hooks/               # Kiểm soát hành vi
│   ├── languages/           # Ngôn ngữ
│   └── team.settings.json   # Cấu hình
├── config/                  # Chính sách
├── context/                 # Quy định
├── workflows/               # Luồng công việc
├── scripts/                 # Công cụ Python
├── mcp/                     # Kết nối công cụ
├── runtime/                 # Phụ thuộc
├── setup/                   # Chuẩn bị môi trường
├── web/                     # Giao diện
├── voice/                   # Giọng nói
├── standards/claude/        # Tiêu chuẩn
├── templates/team/          # Khung Team mới
├── tests/                   # Kiểm thử
├── docs/                    # Tài liệu
└── .github/                 # CI
```

*Sơ đồ thư mục 3 — Cấu trúc nội bộ DEV Factory.*

**Giải thích từng nhóm:**

| Thành phần | Chứa gì? |
|---|---|
| `CLAUDE.md`, `manifest.json`, `version.json`, `run-team.sh` | Luật, danh sách thành viên, phiên bản và điểm khởi chạy. |
| `.chat/` | Trạng thái phiên local có trong ZIP mới; không thuộc bundle phân phối. |
| `.claude/agents/` | File định nghĩa 9 teammate. |
| `.claude/skills/` | 15 Skill, mô tả phương pháp làm việc. |
| `.claude/hooks/` | Script kiểm tra đường dẫn, lệnh, quyền, MCP, kết quả và audit. |
| `.claude/languages/`, `.claude/team.settings.json` | Chỉ dẫn VI/EN/JA và cấu hình quyền/hook. |
| `config/` | Mặc định, model policy và danh mục MCP. |
| `context/` | Quy tắc bảo mật, xóa file, báo cáo, memory. |
| `workflows/` | Quy trình tạo Team, Agent, Skill, nghiên cứu, QA và release. |
| `scripts/` | Tạo Team, sơ đồ, validate, dispatch, memory và MCP broker. |
| `mcp/` | Danh sách server và quyền truy cập. |
| `runtime/`, `setup/` | Phụ thuộc và chuẩn bị môi trường. |
| `web/`, `voice/` | Web Server, Chat MCP, giao diện và voice bổ trợ. |
| `standards/claude/` | Tài liệu tiêu chuẩn xây dựng Team. |
| `templates/team/` | Bộ khung để sinh Team mới, có script khởi động dành riêng cho Team đầu ra. |
| `tests/`, `docs/`, `.github/` | Kiểm thử, tài liệu và CI riêng của Factory. |

Mọi đường dẫn trong bảng tính từ thư mục DEV Factory. Agent trả lời **ai làm**, Skill trả lời **làm thế nào**, Workflow trả lời **phối hợp ra sao**, Hook kiểm soát **thao tác nào được phép**.

## 6. Các thành viên và cách phối hợp

Leader là Claude Main Session, không có Agent definition riêng. Có 9 teammate và 15 Skill.

| Thành viên | Công việc | Skill |
|---|---|---|
| Leader | Nhận yêu cầu, duyệt, phân công, bàn giao | `run-team`, `team-brief`, `team-orchestration` |
| Dispatcher | Chia việc, đề xuất model và quyền | `work-dispatch`, `cost-and-access` |
| Team Architect | Thiết kế cơ cấu, luồng và quyền | `team-architecture` |
| Research Agent | Nghiên cứu role và viết Agent | `role-research`, `agent-authoring` |
| Skill Engineer | Thiết kế, viết và test Skill | `role-skill-design`, `skill-authoring` |
| Backend Engineer | Xây runtime/backend | `runtime-integration` |
| Frontend Engineer | Xây giao diện | `team-ui-development` |
| MCP Curator | Nghiên cứu, đề xuất MCP | `mcp-curation` |
| QA Validator | Kiểm định độc lập | `agent-skill-validation` |
| Release Engineer | Đóng gói source và tài liệu | `team-packaging` |

```mermaid
flowchart TD
 A[Người dùng và Leader: chốt yêu cầu] --> B[Architect: thiết kế]
 B --> C[Người dùng duyệt cơ cấu và quyền]
 C --> D[Leader và Dispatcher]
 D --> E[Research Agent]
 E --> F[Skill Engineer]
 D --> G[MCP Curator]
 F --> H[Backend và Frontend nếu cần]
 G --> H
 H --> I[QA Validator]
 I -->|Không đạt| J[Role phụ trách sửa]
 J --> I
 I -->|Đạt| K[Release Engineer]
 K --> L[Leader bàn giao mã nguồn]
```

*Hình 4 — Quy trình tạo Team mới.*

**Chú thích:** Ô chữ nhật là công việc hoặc vai trò; mũi tên là hướng bàn giao; nhánh Không đạt là vòng sửa lỗi, nhánh Đạt chuyển sang đóng gói.

**Giải thích:** User và Leader chốt brief; Architect thiết kế; user duyệt cơ cấu/quyền; Dispatcher hỗ trợ phân công. Research tạo đặc tả role và Agent; sau review của Leader, Skill Engineer viết Skill. MCP Curator đề xuất công cụ; Backend/Frontend tích hợp nếu brief yêu cầu. QA kiểm tra độc lập và trả lỗi cho đúng role. Release Engineer đóng gói, Leader review và bàn giao. Leader còn duyệt role spec, skill brief và danh mục Skill; cần static validation và test có log trước bàn giao. Đây là luồng chức năng, không bắt buộc tất cả task chạy tuần tự. Teammate không tự spawn teammate hoặc tự duyệt sản phẩm của mình.

Đầu ra lưu trong `results/` — vùng chứa source và evidence của Team mới. Trạng thái `SOURCE_READY` chỉ có nghĩa source sẵn sàng bàn giao, không có nghĩa đã chạy thành công hay phát hành.

## 7. Output và integration — Web App giao tiếp với Team thế nào?

```mermaid
sequenceDiagram
 participant U as Browser
 participant W as Web Server
 participant F as Chat files
 participant C as Claude Leader
 U->>W: Gửi yêu cầu
 W->>F: Lưu tin nhắn
 C->>F: Nhận qua Chat MCP
 F-->>C: Nội dung yêu cầu
 C->>C: Xử lý và phân công
 C->>F: Hook ghi phản hồi
 U->>W: Lấy lịch sử
 W->>F: Đọc dữ liệu
 W-->>U: Hiển thị kết quả
```

*Hình 5 — Luồng gửi và nhận tin nhắn.*

**Chú thích:** Cột dọc là thành phần tham gia; mũi tên liền là yêu cầu hoặc thao tác; mũi tên đứt là phản hồi; mũi tên quay lại Claude là xử lý nội bộ.

**Giải thích:** Browser gửi tin qua `POST /api/chat`; Web Server ghi vào `.chat/chat.jsonl` (file lịch sử chat). Leader nhận tin bằng MCP `wait_for_message`, làm việc và ghi phản hồi qua hook. Browser gọi `GET /api/chat` để hiển thị kết quả. Web Server chạy local tại `127.0.0.1`, có token phiên và kiểm tra host/origin. Web chỉ là giao diện, Claude Code mới là nơi xử lý AI.

Web mặc định dùng cổng 8787, nếu bận sẽ chọn cổng khác. Địa chỉ đầy đủ có token phiên được in ở terminal. Web còn có API sự kiện, phân công, memory, cấu hình quyền, MCP và đổi ngôn ngữ. Nếu web im lặng, kiểm tra hộp thoại quyền trong terminal.

### 7.1. Giao diện văn phòng mới

| Thành phần | Cách sử dụng |
|---|---|
| Phòng Sếp | Phòng kính riêng ở góc sau bên phải |
| Bàn điều hành | Leader và Dispatcher ngồi gần phòng Sếp nhất |
| Các bàn chuyên môn | Các teammate ở hai hàng còn lại |
| 2D / 3D | Hai chế độ cùng dữ liệu; 3D xoay/phóng to, bấm nhân vật xem thông tin |
| Vòng xanh, chấm xanh | Dấu hiệu hoạt động theo sự kiện được ghi nhận, không phải bằng chứng agent luôn đang chạy |
| Sự kiện và thanh thời gian | Xem log hoạt động, tua lại hoặc trở về trực tiếp |
| Chat | Enter gửi, Shift+Enter xuống dòng, tin dài có Xem thêm; có thể ẩn chat |
| Cài đặt | Chọn ngôn ngữ, voice, xem MCP, bật/tắt quyền trong phạm vi có sẵn |

### 7.2. Luồng mới: hiển thị Agent gửi tin cho nhau

```mermaid
flowchart LR
 A[Agent gửi tin hoặc giao việc] --> B[PostToolUse audit hook]
 B --> C[tool-audit.jsonl có peer]
 C --> D[GET /api/events]
 D --> E[Web xác định người gửi và nhận]
 E --> F[Vẽ đường nét đứt và phong thư 2D/3D]
```

*Hình 6 — Đường truyền tin giữa các Agent trên văn phòng.*

**Chú thích:** Mỗi ô là một thành phần xử lý; mũi tên chỉ hướng truyền dữ liệu. `peer` là tên người nhận hoặc loại Agent được giao việc, không phải nội dung tin nhắn. Phong thư chạy theo chiều gửi, màu theo người gửi; hai chiều giao tiếp có thể tạo hai đường.

**Giải thích từng bước:**

| Đường nối | Ý nghĩa |
|---|---|
| A → B | Hook nhận sự kiện sau tool SendMessage, Agent hoặc Task. |
| B → C | Hook lấy `to`/`recipient` hoặc `subagent_type`, chỉ chấp nhận tên hợp lệ 1–64 ký tự; ghi trường peer cùng thông tin audit. |
| C → D | Web Server đọc log từ thư mục AGENT_TEAM_LOG_DIR và trả sự kiện qua API. |
| D → E | Browser ánh xạ agent_type và peer sang vị trí nhân vật; bỏ qua sự kiện không nhận diện được, tự gửi hoặc ngoài thời gian. |
| E → F | Vẽ đường nét đứt và phong thư trong cửa sổ 15 giây tính theo thời gian live hoặc playback; mờ dần khi cũ. |

Đường truyền là hình ảnh minh họa từ log tool thực tế, không phải kênh gửi tin giữa Agent. Kênh giao tiếp vẫn là Claude Code. Không có peer hợp lệ thì không vẽ. Hook không ghi nội dung tin, đối số lệnh hay output tool; logging là lớp quan sát, không phải cưỡng chế bảo mật.

**Nguồn:** `.claude/hooks/audit_log.py` (ghi peer), `web/server.py` (API sự kiện), `web/static/index.html` (văn phòng và hoạt ảnh), `tests/security/test_hooks.py` (test tên người nhận); các đường dẫn tính từ thư mục Factory.


### 7.3. Trang quản lý MCP: kết nối, bật/tắt và ngắt kết nối

```mermaid
flowchart TD
 A[Người dùng mở trang MCP] --> B[Web đọc danh mục và quyền]
 B --> C{Chọn thao tác}
 C -->|Kết nối| D[Kiểm tra vai trò phù hợp]
 D --> E[Ghi quyền và cấu hình phiên]
 E --> F[Khởi động lại Lead]
 C -->|Bật hoặc tắt| G[Cập nhật công tắc quyền]
 C -->|Ngắt kết nối| H[Thu hồi quyền và bỏ cấu hình]
 F --> I[Claude nạp cấu hình MCP]
 G --> J[Hook kiểm tra lần gọi tiếp theo]
 H --> J
```

*Hình 7 — Luồng quản lý kết nối MCP trên Web App.*

**Chú thích:** Ô là công đoạn, hình thoi là lựa chọn của người dùng; mũi tên có nhãn là ba thao tác độc lập. Kết nối trong giao diện là trạng thái cấp quyền/cấu hình, không phải chứng nhận server đang chạy.

**Giải thích:** `GET /api/mcp` trả danh sách server phù hợp ít nhất một vai trò. Khi người dùng chọn Connect, `POST /api/mcp` với action `connect` gọi Broker, cấp quyền cho mọi role phù hợp, lưu `.chat/mcp-grants.json` (danh sách quyền) và cập nhật `.chat/mcp.json` (cấu hình Claude). Bấm nút là sự phê duyệt của người dùng; ứng dụng không hỏi thông tin đăng nhập tại đây. Nếu server chưa được nạp, cần khởi động lại Claude; với HTTP có thể phải đăng nhập riêng. Toggle cập nhật công tắc `mcp_off`; Disconnect thu hồi quyền ngay và loại server khỏi cấu hình cho lần khởi động tiếp theo. MCP nội bộ `chat` không được ngắt.

| Đường nối | Ý nghĩa |
|---|---|
| A → B → C | Đọc catalog, trạng thái cấp quyền, đã nạp và bật/tắt để hiển thị. |
| C → D → E | Chỉ cấp quyền nếu miền chức năng server phù hợp vai trò; ghi quyền và cấu hình. |
| E → F → I | Khởi động lại để Claude đọc cấu hình mới; không xác nhận đăng nhập thành công. |
| C → G → J | Bật/tắt quyền của server đã kết nối, hook kiểm tra lần dùng tiếp theo. |
| C → H → J | Thu hồi quyền và bỏ cấu hình; lần gọi tiếp theo bị chặn. |

**Nguồn:** `web/server.py` (API), `scripts/mcp_broker.py` (quyền và cấu hình), `web/config.py` (công tắc), `.claude/hooks/guard_mcp.py` (kiểm tra). Tất cả tính từ thư mục Factory. Cờ `loaded` được lấy từ tập server lúc Web Server khởi tạo; chưa thấy cập nhật tập này khi chỉ restart Claude, nên giao diện có thể vẫn báo cần restart. Danh mục ứng viên chưa đồng nghĩa đã được kiểm định hoặc xác thực.

### 7.4. Theo dõi hạn mức Claude

```mermaid
flowchart LR
 A[Claude Code status line] --> B[Đọc phần trăm và giờ hồi hạn mức]
 B --> C[usage.json]
 B --> D[usage-state.json]
 D --> E{Vượt ngưỡng mới?}
 E -->|Có| F[Ghi thông báo dưới tên Lead]
 E -->|Không| G[Không gửi lại]
 C --> H[GET /api/usage]
 H --> I[Hiển thị hạn mức trên web]
 F --> J[Khung chat]
```

*Hình 8 — Luồng theo dõi và thông báo hạn mức Claude.*

**Chú thích:** Ô chữ nhật là nguồn, xử lý hoặc nơi hiển thị; hình thoi quyết định có gửi thông báo mới. Hai nhánh dữ liệu đi đến thanh hạn mức và chat.

**Giải thích:** `.claude/team.settings.json` khai báo `statusLine` làm mới mỗi 30 giây và chạy `.claude/hooks/usage_watch.py`. Script nhận JSON từ Claude qua stdin, chỉ đọc `rate_limits.five_hour` và `rate_limits.seven_day`, các trường `used_percentage`, `resets_at`. Kết quả lưu trong `.chat/usage.json` (phần trăm, thời điểm hồi); `.chat/usage-state.json` ghi ngưỡng đã thông báo theo từng cửa sổ để tránh lặp. API đọc dữ liệu và browser hiển thị. Các ngưỡng là 80%, 95%, 100%; khi cửa sổ đã hết hạn và script được gọi lại, có thể ghi thông báo hồi hạn mức. Nếu Claude không cung cấp số liệu, thanh hạn mức không có dữ liệu; lỗi script được bỏ qua để không phá phiên.

**Lưu ý:** Thông báo dưới tên Lead là do script tạo, không phải Lead suy luận. Không có cơ chế tự mua thêm hạn mức hoặc tự bảo đảm tiếp tục công việc đúng giờ hồi. Nguồn kiểm thử: `tests/integration/test_usage_watch.py` trong Factory.

### 7.5. Khởi động lại Team mà vẫn giữ trang chat

```mermaid
flowchart TD
 A[Người dùng xác nhận khởi động lại] --> B[POST /api/restart]
 B --> C{Tìm được phiên Claude hợp lệ?}
 C -->|Không| D[Trả lỗi 409 hoặc 501]
 C -->|Có| E[Ghi cờ restart và dừng phiên Claude]
 E --> F[run-team.sh thấy cờ]
 F --> G[Khởi tạo Claude Main Session mới]
 G --> H[Giữ Web Server và lịch sử chat]
```

*Hình 9 — Luồng khởi động lại Lead từ giao diện.*

**Chú thích:** Hình thoi là kiểm tra tiến trình; nhánh Không dừng yêu cầu, nhánh Có khởi tạo phiên mới. Mũi tên không biểu thị phục hồi tự động trạng thái suy luận.

**Giải thích:** `web/server.py` đọc `.chat/shell.pid` (PID shell khởi động), kiểm tra shell và tiến trình Claude con. Nếu đúng, ghi `.chat/restart` (cờ yêu cầu chạy lại), gửi SIGTERM và có cơ chế SIGKILL sau 8 giây nếu cần. `run-team.sh` nhận cờ sau khi Claude thoát, xóa cờ rồi mở phiên mới bằng cấu hình MCP hiện tại. Web Server và chat không bị khởi tạo lại trong vòng lặp này. Đây là phiên mới, không bảo đảm giữ context hoặc task đang chạy. Windows hoặc máy thiếu `pgrep`/`ps` trả 501; không tìm thấy tiến trình hợp lệ trả 409.

## 8. Bảo mật, Memory, MCP và Voice

| Chức năng | Cách hoạt động |
|---|---|
| Bảo mật | Hook kiểm tra tool trước khi chạy, ghi audit sau khi chạy. Quy định cấm secrets, sudo, bypass quyền và sửa Factory; sản phẩm ghi vào vùng results. |
| Xóa file | P0: cấm; P1: người dùng duyệt; P2: Leader duyệt qua Broker trong phạm vi cho phép. |
| MCP | Curator nghiên cứu công cụ; quyền và kết nối cần được duyệt. Có trong catalog không có nghĩa đã kết nối. |
| Memory | Teammate ghi bài học, Leader kiểm tra rồi đưa vào index để dùng cho job sau. Không phải huấn luyện lại model. |
| Ngôn ngữ | VI, EN, JA; Web gửi lựa chọn để Leader cập nhật giao tiếp. |
| Voice | Web dùng speechSynthesis của browser. VieNeu-TTS được hỗ trợ riêng, chưa nối trực tiếp với nút voice. VOICEVOX tiếng Nhật đã có adapter riêng, chưa nối với nút Voice và chưa thử engine thật. |

**Giải thích Memory:** `results/memory/inbox/` nhận bài học mới; `notes/` chứa bài học hợp lệ; `rejected/` chứa bài học bị loại; `MEMORY.md` là index dùng lại. Các đường dẫn ngắn nằm trong vùng memory của kết quả.

**Giới hạn bảo mật:** Hook và quyền Claude không phải sandbox cấp hệ điều hành. Strict isolation chưa xác minh; chưa thể đảm bảo chống mọi truy cập file nhạy cảm hoặc vượt workspace. Không dùng dữ liệu thật nhạy cảm trước khi nghiệm thu cách ly.


### 8.1. Luồng thiết lập giọng nói khi cài

```mermaid
flowchart TD
 A[Cài Team xong] --> B{Ngôn ngữ đã chọn}
 B -->|VI hoặc EN| C[Hỏi xác nhận tải VieNeu-TTS]
 C -->|Đồng ý| D[Cài thư viện và model local]
 C -->|Không| E[Bỏ qua giọng nói]
 B -->|JA| F[Kiểm tra VOICEVOX local]
 F -->|Có engine| G[Ghi dấu đã thiết lập]
 F -->|Chưa có| E
 D --> G
 G --> H[Đánh giá lại kiểm tra voice]
 E --> I[Team vẫn được cài]
 H --> I
```

*Hình 10 — Thiết lập giọng nói bổ trợ cuối quá trình cài.*

**Chú thích:** Hình thoi phân nhánh ngôn ngữ, các nhãn trên mũi tên biểu thị kết quả lựa chọn hoặc kiểm tra.

**Giải thích:** VI/EN chạy `voice-vi`, hỏi trước khi tải thư viện `vieneu==3.8.7`, `onnxruntime==1.23.2` và model từ Hugging Face vào `models/voice-vi/` (môi trường và model local của Team). JA chạy `voice-ja`, kiểm tra VOICEVOX tại `127.0.0.1:50021`, không tự tải engine, ghi `models/voice-ja/installed.txt` khi kiểm tra thành công. Bỏ qua hoặc lỗi không làm hỏng bộ cài Team; `AGENT_TEAM_SKIP_VOICE=1` bỏ qua bước này. Manager đánh giá lại trạng thái voice sau thiết lập. Hai adapter nhận JSON và trả WAV; nút Voice trên web vẫn dùng `speechSynthesis` của trình duyệt, chưa nối adapter. Chất lượng tiếng Anh và VOICEVOX thật chưa nghiệm thu.

## 9. Quản lý Team sau khi cài

| Thao tác | Manager làm gì? |
|---|---|
| Install | Kiểm tra bundle, cài release và đăng ký ownership. |
| Update | Xác minh bundle mới, so sánh nội dung/digest, dựng bản cạnh bản cũ; chỉ chuyển khi kiểm tra không tệ hơn. Giữ data, sao lưu config, từ chối hạ cấp hoặc phiên đang chạy. |
| Repair | Khôi phục file thiếu từ bundle đã ghim, dựng lại runtime/profile; giữ và báo file sửa khác bản gốc. |
| Rollback | Chọn lại release trước. |
| Uninstall | Gỡ Team theo ownership/hash, giữ file sửa tay; mặc định giữ data/backups, purge cần xác nhận riêng. Gỡ bộ cài qua [5] → [2] chỉ xóa thư mục setup sau khi người dùng xác nhận, không xóa Manager hay Team. |
| Start | Kiểm tra trạng thái, release và workspace trước khi mở. |

Các trạng thái cài đặt chính: `READY` (mọi required check đạt), `CONFIG_REQUIRED` (cần bổ sung cấu hình) và `ERROR` (required check thất bại). Release bị sửa hoặc đường dẫn liên kết không an toàn khiến start bị từ chối; file workspace thuộc release bị lệch được sao lưu rồi phục hồi.

## 10. Acceptance criteria — Checklist nghiệm thu

- [ ] Xác nhận bộ cài chỉ cung cấp DEV Factory, không có danh sách chọn Team; Team đầu ra không bị tự động đăng ký cài đặt.
- [ ] Cài qua menu, chọn đúng .claude, kiểm tra ánh xạ file và không ghi đè cấu hình cá nhân.
- [ ] Bundle sai digest hoặc đường dẫn không hợp lệ bị từ chối; kiểm tra rollback và file xung đột.
- [ ] Mở Team bằng shortcut, kiểm tra workspace và một xác nhận quyền truy cập máy mỗi lần mở; xác nhận 9 teammate và 15 Skill được nạp đúng.
- [ ] Gửi tin từ web và nhận phản hồi; thử 2D/3D, timeline và đường peer 15 giây với sự kiện thật.
- [ ] Kiểm tra Connect/Toggle/Disconnect MCP, xác thực riêng, restart và trạng thái loaded trên giao diện.
- [ ] Kiểm tra hạn mức 80/95/100%, thông báo không lặp và khi thiếu dữ liệu.
- [ ] Kiểm tra restart giữ chat nhưng tạo phiên Claude mới; kiểm tra voice tùy chọn theo ngôn ngữ.
- [ ] Tạo Team mới từ brief đến QA và SOURCE_READY; xác minh các gate duyệt của người dùng.
- [ ] Update cùng version khác digest, repair, rollback và uninstall giữ đúng dữ liệu.
- [ ] Kiểm chứng cách ly hệ điều hành, bảo vệ secret và cơ chế phê duyệt xóa trước khi dùng dữ liệu thật.

## 11. Những việc còn cần hoàn thiện

| Ưu tiên | Việc cần làm / kiểm chứng |
|---|---|
| P0 | Kiểm chứng sandbox/ACL cho Leader, teammate và subprocess; kiểm tra bảo vệ secrets và xóa file. |
| P1 | Chạy thử lifecycle, Native Agent Teams, Web Chat và một Team đầu ra từ brief đến bàn giao. |
| P1 | Đồng bộ tài liệu với số lượng thực tế: 9 teammate, 15 Skill. |
| P1 | Kiểm tra tích hợp VieNeu-TTS và engine local cho JA. |
| P2 | Xem xét ký bundle DEV Factory để xác thực nguồn phát hành. Version 1.0.0 được giữ nguyên có chủ đích; digest phân biệt nội dung. |

Đây là danh sách đề xuất/kiểm chứng, không phải chức năng đã nghiệm thu hay kế hoạch triển khai đã được duyệt.

## 12. Technical references — Nguồn và phạm vi tài liệu

R09 kế thừa kết quả đối chiếu ZIP của R08 và điều chỉnh phạm vi theo xác nhận của người dùng: chỉ cài DEV Factory có sẵn; các Team mới là sản phẩm đầu ra. SHA-256 của ZIP: `9c344f45a0ac77f476330a844094c9bb6d6de9c1ce1eaf8cc406519095357f93`. Đối chiếu cho thấy bundle và source Factory giống nhau về file phân phối; thư mục `.chat/` là dữ liệu phiên local không thuộc bundle. Không trích nội dung dữ liệu phiên, thông tin Git hoặc dữ liệu nhạy cảm. Các mục mới mô tả MCP trên web, theo dõi hạn mức, khởi động lại Lead, phục hồi workspace và thiết lập voice khi cài.

| Nguồn trong repo | Dùng để đối chiếu |
|---|---|
| `README.md`, `docs/INSTALLATION.md`, `docs/USAGE.md` | Cài đặt, giao diện và cách sử dụng mới |
| `setup/main.py`, `setup/install_menu.py`, `setup/update_menu.py` | Menu, xác nhận thư mục và thao tác quản lý |
| `manager/install.py`, `manager/utils.py`, `manager/launch.py`, `manager/cli.py` | Vị trí cài, ownership, shortcut và workspace |
| `manager/update.py`, `manager/repair.py`, `manager/rollback.py`, `manager/uninstall.py` | Vòng đời Team |
| `packaging/build_installer.py`, `bundle.lock.json` | Tạo bundle và digest |
| `team/dev-factory/manifest.json`, `team/dev-factory/CLAUDE.md` | Cơ cấu và luật Team |
| `team/dev-factory/run-team.sh`, `team/dev-factory/web/server.py` | Runtime và API |
| `team/dev-factory/web/static/index.html`, `team/dev-factory/.claude/hooks/audit_log.py` | Giao diện và đường truyền peer |
| `team/dev-factory/tests/security/test_hooks.py` | Test audit hook mới |
| `docs/SECURITY.md`, `docs/UPDATE.md`, `docs/UNINSTALL.md` | Giới hạn bảo mật và lifecycle |

**Phạm vi:** phân tích tĩnh; chưa chạy installer, test suite, Claude Code hoặc UI thực tế. Manifest vẫn ghi static/runtime NOT_RUN, release UNPUBLISHED. Không sửa source. Cách ly nghiêm ngặt chưa được coi là tính năng đã hoàn thiện. Cơ chế tải nhiều Team từ Git không thuộc phạm vi dự án.

## 13. Phụ lục — Cây thư mục đầy đủ để tra cứu

Cây dưới đây lấy từ ZIP mới. Các thư mục Git, cache Python và metadata macOS được bỏ qua vì không tham gia trực tiếp vào kiến trúc; dữ liệu phiên chỉ liệt kê tên, không sao chép nội dung. Bundle được trình bày bằng cây source tương ứng để tránh lặp hàng trăm dòng.

### Bộ cài và Manager

```text
CPP-TeamAgent/
├── .github/  # Cấu hình GitHub Actions
│   └── workflows/  # Quy trình phối hợp hoặc CI
│       ├── ci.yml  # Quy trình CI: ci
│       └── windows.yml  # Quy trình CI: windows
├── catalog/  # Danh mục còn rỗng, không tham gia luồng cài đặt
│   └── teams.json  # Tệp danh mục hiện rỗng
├── docs/  # Tài liệu và hướng dẫn
│   ├── evidence/  # Bằng chứng kiểm thử lưu trong repo
│   │   ├── agent-tests.txt  # Bằng chứng kiểm thử: agent-tests
│   │   ├── agents-tests.txt  # Bằng chứng kiểm thử: agents-tests
│   │   ├── broker-tests.txt  # Bằng chứng kiểm thử: broker-tests
│   │   ├── chat-tests.txt  # Bằng chứng kiểm thử: chat-tests
│   │   ├── hook-security-tests.txt  # Bằng chứng kiểm thử: hook-security-tests
│   │   ├── hooks-tests.txt  # Bằng chứng kiểm thử: hooks-tests
│   │   ├── installer-tests.txt  # Bằng chứng kiểm thử: installer-tests
│   │   ├── team-tools-tests.txt  # Bằng chứng kiểm thử: team-tools-tests
│   │   └── web-tests.txt  # Bằng chứng kiểm thử: web-tests
│   ├── ARCHITECTURE.md  # Tài liệu: ARCHITECTURE
│   ├── INSTALLATION.md  # Tài liệu: INSTALLATION
│   ├── R06_REQUIREMENTS_MATRIX.md  # Tài liệu: R06_REQUIREMENTS_MATRIX
│   ├── SECURITY.md  # Tài liệu: SECURITY
│   ├── TROUBLESHOOTING.md  # Tài liệu: TROUBLESHOOTING
│   ├── UNINSTALL.md  # Tài liệu: UNINSTALL
│   ├── UPDATE.md  # Tài liệu: UPDATE
│   └── USAGE.md  # Tài liệu: USAGE
├── locales/  # Bản dịch menu VI/EN/JA
│   ├── en.json  # Dữ liệu JSON: en
│   ├── ja.json  # Dữ liệu JSON: ja
│   └── vi.json  # Dữ liệu JSON: vi
├── manager/  # Quản lý cài đặt, release và vòng đời
│   ├── __init__.py  # Đánh dấu package Python
│   ├── broker.py  # Logic Python: broker
│   ├── bundle.py  # Logic Python: bundle
│   ├── cli.py  # Logic Python: cli
│   ├── install.py  # Logic Python: install
│   ├── launch.py  # Logic Python: launch
│   ├── registry.py  # Logic Python: registry
│   ├── repair.py  # Logic Python: repair
│   ├── requirements.lock  # Danh sách phụ thuộc đã ghim
│   ├── rollback.py  # Logic Python: rollback
│   ├── schema.py  # Logic Python: schema
│   ├── security.py  # Logic Python: security
│   ├── uninstall.py  # Logic Python: uninstall
│   ├── update.py  # Logic Python: update
│   └── utils.py  # Logic Python: utils
├── packaging/  # Công cụ tạo và xác minh bundle
│   ├── build_installer.py  # Logic Python: build_installer
│   ├── sign_release.py  # Logic Python: sign_release
│   └── verify_bundle.py  # Logic Python: verify_bundle
├── schemas/  # Schema JSON dùng để xác minh
│   ├── bundle.schema.json  # Dữ liệu JSON: bundle.schema
│   ├── manifest.schema.json  # Dữ liệu JSON: manifest.schema
│   └── registry.schema.json  # Dữ liệu JSON: registry.schema
├── setup/  # Menu và bước chuẩn bị cài đặt
│   ├── __init__.py  # Đánh dấu package Python
│   ├── install_menu.py  # Logic Python: install_menu
│   ├── language.py  # Logic Python: language
│   ├── main.py  # Logic Python: main
│   ├── requirements.lock  # Danh sách phụ thuộc đã ghim
│   ├── uninstall_menu.py  # Logic Python: uninstall_menu
│   └── update_menu.py  # Logic Python: update_menu
├── tests/  # Kiểm thử và dữ liệu test
│   ├── test_broker.py  # Kiểm thử broker
│   └── test_installer.py  # Kiểm thử installer
├── .gitattributes  # Tệp hỗ trợ: .gitattributes
├── .gitignore  # Tệp hỗ trợ: .gitignore
├── AGENT_TEAM_SETUP_PROJECT_R06.md  # Tài liệu yêu cầu thiết kế gốc
├── bundle.lock.json  # Danh sách hash và digest bundle
├── install.ps1  # Điểm vào PowerShell
├── install.sh  # Điểm vào Bash
└── README.md  # Hướng dẫn và phạm vi sử dụng
```

*Sơ đồ thư mục — Bộ cài và Manager.*

**Chú thích:** Nhánh cây biểu thị quan hệ chứa; phần sau dấu # giải thích vai trò của thư mục hoặc file.

**Giải thích:** Đây là phần người dùng chạy trước khi Team hoạt động. Menu gọi Manager; packaging xây bundle; schema và test hỗ trợ xác minh. Các tài liệu trong docs mô tả cách dùng và giới hạn.

### Source DEV Factory

```text
dev-factory/
├── .chat/  # Dữ liệu phiên local, không phân phối
│   ├── dispatch.json  # Trạng thái điều phối phiên
│   └── lock  # Khóa dữ liệu phiên
├── .claude/  # Cấu hình project Claude
│   ├── agents/  # Định nghĩa Agent hoặc kiểm thử Agent
│   │   ├── backend-engineer.md  # Định nghĩa vai trò backend-engineer
│   │   ├── dispatcher.md  # Định nghĩa vai trò dispatcher
│   │   ├── frontend-engineer.md  # Định nghĩa vai trò frontend-engineer
│   │   ├── mcp-curator.md  # Định nghĩa vai trò mcp-curator
│   │   ├── qa-validator.md  # Định nghĩa vai trò qa-validator
│   │   ├── release-engineer.md  # Định nghĩa vai trò release-engineer
│   │   ├── research-agent.md  # Định nghĩa vai trò research-agent
│   │   ├── skill-engineer.md  # Định nghĩa vai trò skill-engineer
│   │   └── team-architect.md  # Định nghĩa vai trò team-architect
│   ├── hooks/  # Script kiểm tra và ghi sự kiện Claude
│   │   ├── _common.py  # Hàm dùng chung cho hook
│   │   ├── audit_log.py  # Ghi sự kiện tool và người nhận
│   │   ├── check_deliverable.py  # Kiểm tra đầu ra và đóng quyền
│   │   ├── guard_bash.py  # Kiểm tra lệnh shell
│   │   ├── guard_config.py  # Kiểm tra công tắc Skill/MCP
│   │   ├── guard_grants.py  # Kiểm tra quyền theo job
│   │   ├── guard_mcp.py  # Kiểm tra quyền MCP
│   │   ├── guard_paths.py  # Kiểm tra đường dẫn
│   │   └── usage_watch.py  # Theo dõi hạn mức Claude
│   ├── languages/  # Luật giao tiếp theo ngôn ngữ
│   │   ├── en.md  # Tài liệu: en
│   │   ├── ja.md  # Tài liệu: ja
│   │   └── vi.md  # Tài liệu: vi
│   ├── skills/  # Skill hoặc bộ ca kiểm thử Skill
│   │   ├── agent-authoring/  # Nhóm nội dung của agent-authoring
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── agent-skill-validation/  # Nhóm nội dung của agent-skill-validation
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── cost-and-access/  # Nhóm nội dung của cost-and-access
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── mcp-curation/  # Nhóm nội dung của mcp-curation
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── role-research/  # Nhóm nội dung của role-research
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── role-skill-design/  # Nhóm nội dung của role-skill-design
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── run-team/  # Nhóm nội dung của run-team
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── runtime-integration/  # Nhóm nội dung của runtime-integration
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── skill-authoring/  # Nhóm nội dung của skill-authoring
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── team-architecture/  # Nhóm nội dung của team-architecture
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── team-brief/  # Nhóm nội dung của team-brief
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── team-orchestration/  # Nhóm nội dung của team-orchestration
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── team-packaging/  # Nhóm nội dung của team-packaging
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   ├── team-ui-development/  # Nhóm nội dung của team-ui-development
│   │   │   └── SKILL.md  # Hướng dẫn thực hiện Skill
│   │   └── work-dispatch/  # Nhóm nội dung của work-dispatch
│   │       └── SKILL.md  # Hướng dẫn thực hiện Skill
│   └── team.settings.json  # Cấu hình quyền, hook và status line
├── .github/  # Cấu hình GitHub Actions
│   └── workflows/  # Quy trình phối hợp hoặc CI
│       └── team-ci.yml  # Quy trình CI: team-ci
├── config/  # Cấu hình và chính sách
│   ├── defaults.json  # Dữ liệu JSON: defaults
│   ├── mcp-catalog.json  # Dữ liệu JSON: mcp-catalog
│   └── model-policy.json  # Dữ liệu JSON: model-policy
├── context/  # Luật bảo mật, xóa, báo cáo, memory
│   ├── deletion.md  # Tài liệu: deletion
│   ├── memory.md  # Tài liệu: memory
│   ├── reporting.md  # Tài liệu: reporting
│   └── security.md  # Tài liệu: security
├── docs/  # Tài liệu và hướng dẫn
│   ├── diagrams/  # Sơ đồ tổ chức và quyền
│   │   ├── organization.mmd  # Tệp hỗ trợ: organization.mmd
│   │   └── permissions.mmd  # Tệp hỗ trợ: permissions.mmd
│   ├── ARCHITECTURE.md  # Tài liệu: ARCHITECTURE
│   ├── TEAM_STRUCTURE.md  # Tài liệu: TEAM_STRUCTURE
│   └── WORKFLOW.md  # Tài liệu: WORKFLOW
├── mcp/  # Khai báo kết nối và quyền MCP
│   ├── permissions.json  # Dữ liệu JSON: permissions
│   └── servers.json  # Dữ liệu JSON: servers
├── runtime/  # Danh sách phụ thuộc chạy Team
│   └── requirements.lock  # Danh sách phụ thuộc đã ghim
├── scripts/  # Công cụ tạo, điều phối, kiểm định và memory
│   ├── generate_diagrams.py  # Logic Python: generate_diagrams
│   ├── generate_team.py  # Logic Python: generate_team
│   ├── mcp_broker.py  # Quản lý quyền và cấu hình MCP
│   ├── team_dispatch.py  # Phân công, model và quyền theo job
│   ├── team_memory.py  # Tiếp nhận và lập chỉ mục bài học
│   └── validate_team.py  # Logic Python: validate_team
├── setup/  # Menu và bước chuẩn bị cài đặt
│   ├── configure.py  # Logic Python: configure
│   ├── dependencies.py  # Logic Python: dependencies
│   ├── setup.py  # Logic Python: setup
│   └── validate.py  # Logic Python: validate
├── standards/  # Tài liệu chuẩn kỹ thuật
│   └── claude/  # Chuẩn xây dựng Claude
│       └── README.md  # Hướng dẫn và phạm vi sử dụng
├── templates/  # Mẫu tạo Team mới
│   └── team/  # Mã nguồn phát triển
│       ├── CLAUDE.md.tmpl  # Tệp hỗ trợ: CLAUDE.md.tmpl
│       ├── gitignore.tmpl  # Tệp hỗ trợ: gitignore.tmpl
│       ├── README.md.tmpl  # Tệp hỗ trợ: README.md.tmpl
│       ├── run-team.sh  # Khởi động Team hoặc mẫu khởi động
│       └── team-lead.md.tmpl  # Tệp hỗ trợ: team-lead.md.tmpl
├── tests/  # Kiểm thử và dữ liệu test
│   ├── agents/  # Định nghĩa Agent hoặc kiểm thử Agent
│   │   ├── test_agents.py  # Kiểm thử agents
│   │   └── test_mcp_curator.py  # Kiểm thử mcp curator
│   ├── integration/  # Kiểm thử tích hợp
│   │   ├── test_chat.py  # Kiểm thử chat
│   │   ├── test_dispatch.py  # Kiểm thử dispatch
│   │   ├── test_mcp_broker.py  # Kiểm thử mcp broker
│   │   ├── test_mcp_page.py  # Kiểm thử mcp page
│   │   ├── test_memory.py  # Kiểm thử memory
│   │   ├── test_team_tools.py  # Kiểm thử team tools
│   │   ├── test_usage_watch.py  # Kiểm thử usage watch
│   │   ├── test_voice_ja.py  # Kiểm thử voice ja
│   │   └── test_web_server.py  # Kiểm thử web server
│   ├── security/  # Kiểm thử bảo mật
│   │   └── test_hooks.py  # Kiểm thử hooks
│   └── skills/  # Skill hoặc bộ ca kiểm thử Skill
│       ├── _lead/  # Ca kiểm thử kỹ năng của Leader
│       │   ├── team-brief/  # Nhóm nội dung của team-brief
│       │   │   ├── cases.json  # Dữ liệu ca kiểm thử
│       │   │   └── expected-results.md  # Kết quả mong đợi của Skill
│       │   └── team-orchestration/  # Nhóm nội dung của team-orchestration
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── backend-engineer/  # Nhóm nội dung của backend-engineer
│       │   └── runtime-integration/  # Nhóm nội dung của runtime-integration
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── dispatcher/  # Nhóm nội dung của dispatcher
│       │   ├── cost-and-access/  # Nhóm nội dung của cost-and-access
│       │   │   ├── cases.json  # Dữ liệu ca kiểm thử
│       │   │   └── expected-results.md  # Kết quả mong đợi của Skill
│       │   └── work-dispatch/  # Nhóm nội dung của work-dispatch
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── frontend-engineer/  # Nhóm nội dung của frontend-engineer
│       │   └── team-ui-development/  # Nhóm nội dung của team-ui-development
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── mcp-curator/  # Nhóm nội dung của mcp-curator
│       │   └── mcp-curation/  # Nhóm nội dung của mcp-curation
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── qa-validator/  # Nhóm nội dung của qa-validator
│       │   └── agent-skill-validation/  # Nhóm nội dung của agent-skill-validation
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── release-engineer/  # Nhóm nội dung của release-engineer
│       │   └── team-packaging/  # Nhóm nội dung của team-packaging
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── research-agent/  # Nhóm nội dung của research-agent
│       │   ├── agent-authoring/  # Nhóm nội dung của agent-authoring
│       │   │   ├── cases.json  # Dữ liệu ca kiểm thử
│       │   │   └── expected-results.md  # Kết quả mong đợi của Skill
│       │   └── role-research/  # Nhóm nội dung của role-research
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       ├── skill-engineer/  # Nhóm nội dung của skill-engineer
│       │   ├── role-skill-design/  # Nhóm nội dung của role-skill-design
│       │   │   ├── cases.json  # Dữ liệu ca kiểm thử
│       │   │   └── expected-results.md  # Kết quả mong đợi của Skill
│       │   └── skill-authoring/  # Nhóm nội dung của skill-authoring
│       │       ├── cases.json  # Dữ liệu ca kiểm thử
│       │       └── expected-results.md  # Kết quả mong đợi của Skill
│       └── team-architect/  # Nhóm nội dung của team-architect
│           └── team-architecture/  # Nhóm nội dung của team-architecture
│               ├── cases.json  # Dữ liệu ca kiểm thử
│               └── expected-results.md  # Kết quả mong đợi của Skill
├── voice/  # Adapter giọng nói local
│   ├── README.md  # Hướng dẫn và phạm vi sử dụng
│   ├── voice_ja.py  # Adapter VOICEVOX
│   └── voice_vi.py  # Adapter VieNeu-TTS
├── web/  # HTTP server, cầu nối chat và cấu hình giao diện
│   ├── static/  # HTML, CSS và JavaScript của giao diện
│   │   └── index.html  # Giao diện chat và văn phòng 2D/3D
│   ├── chat.py  # Cầu nối MCP và lịch sử chat
│   ├── config.py  # Danh mục và công tắc quyền
│   └── server.py  # HTTP API, giao diện, MCP và restart
├── workflows/  # Quy trình phối hợp hoặc CI
│   ├── create-agent.md  # Tài liệu: create-agent
│   ├── create-skill.md  # Tài liệu: create-skill
│   ├── create-team.md  # Tài liệu: create-team
│   ├── release-team.md  # Tài liệu: release-team
│   ├── research-role.md  # Tài liệu: research-role
│   └── validate-team.md  # Tài liệu: validate-team
├── .gitignore  # Tệp hỗ trợ: .gitignore
├── CHANGELOG.md  # Lịch sử thay đổi
├── CLAUDE.md  # Chỉ dẫn chung cho Main Session
├── manifest.json  # Định danh, phiên bản, Leader và Agent
├── README.md  # Hướng dẫn và phạm vi sử dụng
├── run-team.sh  # Khởi động Team hoặc mẫu khởi động
└── version.json  # Thông tin phiên bản
```

*Sơ đồ thư mục — Source DEV Factory.*

**Chú thích:** Nhánh cây biểu thị quan hệ chứa; phần sau dấu # giải thích vai trò của thư mục hoặc file.

**Giải thích:** Đây là project Claude được đưa vào workspace. Các Agent và Skill nằm dưới .claude; script, workflow, template và web bổ trợ cho Leader. Test được phân theo vai trò và loại kiểm thử.

### Bundle phân phối

```text
bundles/
└── dev-factory/  # Bản sao phân phối của source DEV Factory
    └── ...       # Cấu trúc file tương ứng cây source phía trên, không có .chat/
```

*Sơ đồ thư mục — Bundle để cài.*

**Giải thích:** So sánh nội dung file cho thấy source và bundle khớp ngoài dữ liệu phiên `.chat/` (không được phân phối). Khi phát triển, sửa source rồi chạy công cụ build, không chỉnh tay bundle.
