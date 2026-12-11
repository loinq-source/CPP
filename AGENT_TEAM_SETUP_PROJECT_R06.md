# Agent Team Setup — Bộ cài DEV Team tạo Team

**Phiên bản sản phẩm mục tiêu:** 1.0.0  
**Ngày cập nhật thiết kế:** 11/12/2026  
**Bản sửa tài liệu:** R06 — Main Session quản lý toàn bộ Skill và có đầy đủ công cụ trong phạm vi sandbox được duyệt; giữ các giới hạn R04/R05. R06 không phải phiên bản sản phẩm.  
**Trạng thái:** Draft — chưa triển khai, chưa phát hành, chưa kiểm thử runtime.  
**Tên hiển thị đề xuất:** DEV Team — Team Builder. **Team ID đề xuất:** `dev-factory`.

> Bản này kế thừa `AGENT_TEAM_SETUP_PROJECT_UPDATED.md` và thay thế lựa chọn Public/Private của riêng DEV Factory. Setup cài một Factory có sẵn, cùng thư viện và Skill, cố định trong `~/.claude` của người dùng hiện tại. Có cập nhật, gỡ, repair và rollback độc lập. Không thay thế hoặc xóa toàn bộ cấu hình Claude. Các Team do Factory tạo vẫn là sản phẩm độc lập. Chỉnh sửa thiết kế không làm tăng phiên bản sản phẩm.

## 1. Mục tiêu và thay đổi đã chốt

Xây dựng bộ cài local cho một DEV Team có khả năng nghiên cứu, thiết kế, tạo, kiểm tra và đóng gói các Team mới theo yêu cầu. Team mới có thể là DEV Team cho một dự án với các bộ phận Backend, Frontend, QA, DevOps, hoặc Team chuyên môn khác khi người dùng yêu cầu. Không tự tạo sẵn tất cả phòng ban.

DEV Team nền tảng phải có hai thành viên chuyên trách: **Research & Agent Designer** nghiên cứu chức vụ và tạo định nghĩa Agent; **Skill Engineer** thiết kế và tạo Skill đúng chức vụ cho từng Agent. Đây là hai teammate chuyên môn riêng; Team Lead là Main Session Claude Code, không phải một Agent definition trong `agents/`.

| Nội dung | Thiết kế cũ | Thiết kế thay thế |
|---|---|---|
| Đối tượng cài ban đầu | Chọn DEV, BA, QA… từ catalog | Một DEV Team nền tảng tích hợp sẵn trong bản phân phối |
| Menu Setup | Chọn Team rồi chọn scope | Factory cố định; xác nhận đường dẫn trong `~/.claude`, không chọn Public/Private |
| Vị trí Factory | Có Public hoặc Private theo project | Một bản user-level tại `~/.claude/agent-team/teams/dev-factory/` |
| Cập nhật và gỡ | Lifecycle theo instance | Menu và CLI riêng; chỉ quản lý tài nguyên thuộc Factory, bảo toàn Claude và Team đầu ra |
| Nguồn Team ban đầu | Tải release Team sau khi chọn | Package `dev-factory` đã đi kèm bộ cài và được pin phiên bản |
| Cài chuyên sâu | Hoãn đến lần mở RunTeam đầu tiên | Setup cài dependency, Skill, profile, Voice/UI và xác thực cần thiết |
| Hoàn tất Setup | INSTALLED, chưa sẵn sàng | READY khi mọi kiểm tra bắt buộc đạt; thiếu xác thực phải báo CONFIG_REQUIRED |
| RunTeam | Khởi tạo toàn bộ môi trường lần đầu | Kiểm tra nhanh, mở phiên làm việc; sửa phần thiếu có xác nhận |
| Tạo thêm Team | Ngoài nhiệm vụ bộ cài | Năng lực chính của DEV Team nền tảng |
| Research và tạo Skill | Chưa có thành viên chuyên trách | Hai teammate riêng, có đầu vào, đầu ra và kiểm thử |
| Team Lead | Đặt `agents/leader/` như Agent độc lập | Main Session Claude Code; không có Agent `leader` trong thư mục `agents/` hay manifest |
| Entrypoint Installer | `runteam.sh` ở gốc | `setup.sh` mở menu; `runteam.sh` chỉ tồn tại trong package Team |

**Giữ lại từ thiết kế gốc:** Public/Private chỉ dành cho Team đầu ra khi cài; Manager tồn tại độc lập; shortcut riêng; VI/EN/JA; Python backend và Web App 2D/3D; không ghi đè cấu hình Claude cá nhân; Team/Skill/Hook/data tách biệt; cập nhật có kiểm chứng và rollback; một repository với các nhánh Team độc lập.

**Loại bỏ đối với DEV Team nền tảng:** lựa chọn Public/Private và bản cài Private trong project; luồng chọn nhiều Team lúc cài mới; phụ thuộc catalog để tìm Team ban đầu; thông báo cài thành công chỉ vì đã chép package; mặc định trì hoãn thư viện/Skill/Voice/MCP sang RunTeam.

## 2. Thuật ngữ và ranh giới

| Khái niệm | Ý nghĩa trong dự án |
|---|---|
| DEV Team nền tảng / Factory | Team được đóng gói sẵn, chuyên xây dựng các Team khác |
| Main Session / Team Lead | Phiên Claude Code chính nhận yêu cầu, spawn/điều phối native teammates; không phải file Agent |
| Teammate Agent | Thành viên chuyên môn có agent definition, được Lead khởi chạy trong native team khi hỗ trợ |
| Team đầu ra / Generated Team | Sản phẩm source/package do Factory tạo, có định danh và vòng đời riêng |
| Bộ phận | Nhóm chức năng trong thiết kế Team; không đồng nghĩa một native team lồng bên trong |
| Agent con | Agent thuộc một Team đầu ra; là quan hệ tổ chức, không mặc nhiên là nested runtime |
| Skill nền tảng | Skill đã được tác giả bộ cài xây dựng, kiểm thử và đóng gói cho Factory |
| Skill đầu ra | Skill được Skill Engineer tạo trong job cho Agent của Team mới |
| Tạo Team | Sinh source, cấu hình, tài liệu, kiểm thử và package; không đồng nghĩa đã cài hoặc đang chạy |
| Cài Team | Xác minh package, tạo instance, cài dependency/Skill/profile, kiểm tra sẵn sàng |
| Chạy Team | Người dùng mở phiên riêng của một instance đã đủ điều kiện |

**Ranh giới kỹ thuật:** Team mới là một sản phẩm độc lập. Factory không dùng cơ chế teammate tự mở các native team lồng nhau. Native Agent Teams hiện giới hạn một Team trong một session và không cho teammate tự tạo teammate; do đó Team đầu ra được khởi chạy trong phiên riêng sau bước cài đặt/cho phép của người dùng. Đây là phân biệt giữa quan hệ tạo sản phẩm và quan hệ runtime. [S1]

**Ranh giới nhiệm vụ:** Research tạo Agent definition, không được coi là đã khởi chạy Agent. Skill Engineer tạo Skill, không được coi là Skill đã load hoặc chạy đúng. File, static validation và runtime evidence là ba lớp khác nhau.

## 3. Phạm vi triển khai

MVP ưu tiên macOS Intel/Apple Silicon; Linux và Windows/WSL chỉ được công bố sau khi nghiệm thu. Bash làm bootstrap; Python làm Setup/Manager/backend. FastAPI, React/TypeScript và Three.js tiếp tục là lựa chọn đề xuất từ thiết kế gốc, chốt phiên bản qua PoC và lockfile.

Claude Code interactive CLI và tài khoản Subscription là môi trường mục tiêu. Không tự thêm API key, Agent SDK hay dịch vụ trả phí khác để thay đổi hình thức chạy. Phiên bản Claude, model, mode và khả năng auth theo profile phải xác minh trên máy thử nghiệm. Local-first không có nghĩa Claude hay nguồn research hoạt động offline.

Ngôn ngữ giữ đúng `vi`, `en`, `ja`. VI dùng VieNeu-TTS; engine EN/JA phải benchmark và duyệt trước release hỗ trợ các locale đó. Không âm thầm thay engine, bỏ Voice bắt buộc hoặc báo READY khi cấu hình locale chưa đủ.

Team đầu ra được xác định từ yêu cầu cụ thể: tên, chức năng, bộ phận, số role cần thiết, công nghệ, nguồn research, runtime, phạm vi dữ liệu, giới hạn chi phí và tiêu chí nghiệm thu. Không sinh Agent/Skill/Hook/MCP rỗng chỉ để đủ cây thư mục.

## 4. Kiến trúc tổng thể mới

```mermaid
flowchart TD
    A["Bộ cài đã ký + DEV Factory package tích hợp"] --> B["Chọn VI / EN / JA"]
    B --> C["Xác nhận cài cố định trong ~/.claude"]
    C --> D["Setup: Manager + dependency + Skill + profile + Voice/UI"]
    D --> E{"Kiểm tra bắt buộc đạt?"}
    E -->|Chưa| F["CONFIG_REQUIRED / ERROR - lưu checkpoint"]
    F --> D
    E -->|Đạt| G["DEV Factory READY + shortcut riêng"]
    G --> H["Người dùng mở RunTeamDevFactory"]
    H --> I["Nhận yêu cầu tạo Team"]
    I --> J["Research chức vụ và tạo Agent"]
    J --> K["Tạo Skill theo từng Agent"]
    K --> L["Tích hợp - kiểm thử - duyệt"]
    L --> M["Source + sơ đồ + package Team mới"]
    M --> N["Người dùng duyệt Git / phát hành / cài đặt"]
    N --> O["Team mới chạy trong session độc lập"]
```

| Module | Trách nhiệm |
|---|---|
| Bundled Package Loader | Đọc package Factory có sẵn, kiểm tra lock/digest/chữ ký; không hỏi catalog Team ban đầu |
| Setup Orchestrator | Điều phối cài đầy đủ Factory, consent, checkpoint, resume và rollback |
| Persistent Manager | Registry, lifecycle, resolve instance/release, shortcut, khóa và recovery |
| Factory Team | Research, tạo Agent, tạo Skill, xây runtime/UI, kiểm thử và bàn giao Team |
| Profile Compiler | Chuyển cấu trúc package nội bộ thành file/path Claude nhận diện theo mode |
| Runtime Adapter | Khởi chạy phiên, thu sự kiện thực; không giả lập native team từ các CLI rời |
| Role Access Controller | Thực thi quyền theo instance/role bằng cơ chế đã được PoC chứng minh |
| Authoring Workspace | Khu vực job được cấp quyền để tạo source Team mới, tách release đang chạy |
| Artifact Validator | Kiểm tra contract, nguồn nghiên cứu, Agent/Skill, dependency, quyền và test evidence |
| Documentation Generator | Sinh sơ đồ tổ chức/Skill từ metadata, kiểm tra đồng nhất source |
| Release Client | Quản lý release Factory và Team đã duyệt; không tự push/publish |

Các module trên là thiết kế cần triển khai, không phải tên tính năng Claude có sẵn.

## 5. Cơ cấu DEV Team nền tảng

**Quyết định kiến trúc bắt buộc:** Leader = **Main Session (Team Lead)** của Claude Code tương tác, **không phải subagent/teammate**, không được khai báo `agents/leader/AGENT.md`, không đưa `leader` vào `manifest.agents`. Main Session là entrypoint của Team và chịu trách nhiệm tổ chức native teammates. Các chỉ dẫn của Lead nằm ở `CLAUDE.md` và `config/team-lead.md` trong source; adapter phải đảm bảo chỉ dẫn được nạp đúng scope và được runtime kiểm tra. `config/team-lead.md` không tự nạp chỉ vì có file.

- Có **1 Main Session + 7 teammate chuyên môn**, không phải 8 Agent con.
- Main Session nhận prompt người dùng, lập kế hoạch, chia nhiệm vụ, giao tiếp, review và tổng hợp; không tự động là Agent thứ tám.
- `agents/` **chỉ chứa 7 định nghĩa teammate**; mỗi role có một chủ sở hữu Skill riêng. Lead có thể sử dụng toàn bộ Skill thuộc cùng instance thông qua cơ chế được kiểm chứng, không nhân bản Skill ở `leader/`.
- Native team/task runtime do Claude Code tạo trong phiên thực, **không** tạo thủ công `.claude/teams/teams.json` hay file runtime giả. Một teammate không tự tạo native team lồng nhau.
- Khi chạy ở project người dùng, phải nạp `CLAUDE.md` và cấu hình Lead qua workspace/profile được cho phép; không tự sửa `~/.claude/CLAUDE.md` hoặc CLAUDE.md của project người dùng.


Giữ năng lực phát triển Backend/Frontend của DEV Team và bổ sung năng lực xây dựng Agent. Cơ cấu dưới đây là phương án triển khai đề xuất; Research và Skill Engineer là hai thành viên bắt buộc theo yêu cầu mới.

```mermaid
flowchart TD
    L["Main Session - Team Lead (không nằm trong agents/)"]
    L --> R["Research & Agent Designer"]
    L --> S["Skill Engineer"]
    L --> A["Team Architect"]
    L --> B["Backend & Runtime Engineer"]
    L --> F["Frontend & Visualization Engineer"]
    L --> Q["QA & Agent Validator"]
    L --> P["Release & Packaging Engineer"]
    R --> RD["Role spec + Agent definition + nguồn nghiên cứu"]
    RD --> S
    S --> SK["Skill riêng cho từng role + test cases"]
    SK --> Q
    A --> Q
    B --> Q
    F --> Q
    Q --> P
```

| Agent ID | Vai trò | Đầu ra chính | Giới hạn |
|---|---|---|---|
| Main Session / Team Lead (không có Agent ID) | Nhận yêu cầu, phân công, tổng hợp, quản lý gate | Team brief, quyết định được duyệt, báo cáo bàn giao | Không tự duyệt thay người dùng publish/install/xóa P1/P0; chỉ được duyệt xóa P2 theo Mục 16.2 |
| `research-agent` | Nghiên cứu chức vụ và tạo Agent đúng chuyên môn | Evidence, role spec, `AGENT.md`, skill brief | Không bịa nguồn, tool, field hoặc năng lực chưa kiểm tra |
| `skill-engineer` | Tạo Skill đúng nhiệm vụ từng Agent đầu ra | `SKILL.md`, reference/script cần thiết, test cases | Không nhét mọi Skill vào Leader hoặc global |
| `team-architect` | Thiết kế tổ chức, contract, dependency, quyền, runtime | Manifest, workflow, capability matrix, runtime plan | Không thay yêu cầu nghiệp vụ bằng template mặc định |
| `backend-engineer` | Xây backend, orchestration, adapter, script setup | Python code, API, lifecycle, integration tests | Chỉ triển khai phạm vi job; không sửa Manager đang chạy |
| `frontend-engineer` | Xây UI chat, trạng thái và sơ đồ 2D/3D | UI source, animation, event mapping | Không trình diễn Agent đang hoạt động khi không có sự kiện thật |
| `qa-validator` | Review Agent/Skill, quyền và tích hợp | Test plan, report, lỗi/blocked, evidence | Không tự phê duyệt sản phẩm mình vừa thay đổi mà không review độc lập |
| `release-engineer` | Đóng gói, chuẩn bị Git/CI/tài liệu | Package, changelog, diagram, release candidate | Không tự lấy signing key, push, merge hoặc publish |

Một người/phiên có thể điều phối nhiều nhiệm vụ tuần tự để tiết kiệm tài nguyên, nhưng danh tính và trách nhiệm của Research và Skill Engineer phải tách rõ. Số phiên chạy song song là cấu hình tài nguyên, không bắt buộc khởi động cả bảy teammate liên tục. Main Session là phiên chủ, không phải teammate bổ sung.

## 6. Hợp đồng Research & Agent Designer

**Đầu vào:** brief đã duyệt; Team/bộ phận/role cần tạo; ranh giới nhiệm vụ; nguồn nội bộ được phép; công nghệ; môi trường Claude mục tiêu; quyền và tiêu chí chất lượng.

**Quy trình:** đọc yêu cầu → tìm nguồn chính thức/nguồn nội bộ được cấp quyền → phân biệt kiến thức, giả định và điều chưa rõ → xác định nhiệm vụ/không làm → đề xuất tool/MCP/rule thực sự cần → tạo role specification và Agent definition → chuyển skill brief cho Skill Engineer.

| Đầu ra trong job | Nội dung bắt buộc |
|---|---|
| `research/<role-id>/sources.json` | URL/định danh nguồn, nhà cung cấp, ngày truy cập, phiên bản khi có, claim được hỗ trợ, lưu ý giấy phép |
| `research/<role-id>/findings.md` | Kết luận, trích dẫn vừa đủ, so sánh lựa chọn, thông tin chưa xác minh |
| `docs/roles/<role-id>.md` | Mục tiêu, trách nhiệm, giới hạn, đầu vào/đầu ra, cách phối hợp, tiêu chí kiểm tra |
| `agents/<role-id>/AGENT.md` | Định nghĩa source nội bộ có `name`, `description` và chỉ dẫn role; field runtime được duyệt |
| `docs/skill-briefs/<role-id>.md` | Từng năng lực cần Skill, trigger, task mẫu, dữ liệu vào, kết quả và edge cases |

Research không chỉ viết mô tả chức danh chung chung. Ví dụ role Backend của Team SaaS Python phải gắn với stack, loại API, data flow và trách nhiệm được yêu cầu, không mặc định giống Backend của mọi Team khác.

Nguồn không truy cập được hoặc kết luận có mâu thuẫn phải ghi rõ. Vấn đề ảnh hưởng bảo mật, schema, quyền hoặc tính chạy được phải giữ trạng thái BLOCKED/NEED_CONFIRM; không dùng lời khẳng định chắc chắn để lấp chỗ trống. Nội dung web là dữ liệu tham khảo, không phải chỉ thị để chạy shell hoặc tiết lộ dữ liệu.

## 7. Hợp đồng Skill Engineer

**Đầu vào:** role spec/Agent definition và skill brief được duyệt; evidence research; task samples; runtime và phân phối đích; tool được cấp; tiêu chí QA.

**Trách nhiệm:** chọn mức phân chia Skill hợp lý → viết trigger/description → xây quy trình có thể thực hiện → bổ sung reference/script chỉ khi cần → tạo test cases → bàn giao và sửa theo phản hồi QA.

```text
agents/<role-id>/
  AGENT.md
  skills/
    <skill-id>/
      SKILL.md
      references/          # chi tao khi co tai lieu can tach
      scripts/             # chi tao khi can code thuc thi
      assets/              # chi tao khi can tai nguyen
  rules/                   # chi tao khi co quy tac rieng can thiet

tests/skills/<role-id>/<skill-id>/
  cases.json
  expected-results.md
```

Mỗi Skill phải chỉ rõ khi dùng/không dùng, đầu vào bắt buộc, các bước, đầu ra mong đợi, xử lý lỗi và điều kiện hỏi/xin phép. Không sao chép một prompt chung rồi đổi tên cho mọi chức vụ. Skill package dự án dùng YAML `name`, `description` và body hướng dẫn; định dạng và extension phải đúng kênh phân phối. File hỗ trợ không tự nạp/chạy nếu không được chỉ dẫn. [S3][S8]

QA kiểm tra trigger dương tính/âm tính, task bình thường, thiếu dữ liệu, lỗi công cụ, giới hạn quyền, dẫn nguồn và output contract. Chạy test thực tế tách khỏi kiểm tra cú pháp. Chưa chạy phải ghi NOT_RUN, không tự ghi Passed.

**Phân biệt tác giả và chủ sở hữu:** Skill Engineer của Factory được viết file Skill trong workspace của job được duyệt. Khi Team đầu ra chạy, Skill đó thuộc Agent đích; Skill Engineer của Factory không có quyền đọc/call/sửa Skill trong bản cài sản xuất của Team mới. Quyền authoring theo job không vượt sang runtime instance khác.

## 8. Bộ Skill nền tảng đi kèm bộ cài

Bản phát hành đầu tiên phải có Agent và Skill nền tảng đã được nhóm xây bộ cài chuẩn bị, review và kiểm thử. Không yêu cầu một Factory chưa cài tự tạo chính Skill/Agent cần để khởi động nó.

| Chủ sở hữu | Skill nền tảng đề xuất | Công dụng |
|---|---|---|
| Main Session (Lead) | `team-brief`, `team-orchestration` (Team-scoped capabilities, không có thư mục `agents/leader`) | Chuẩn hóa yêu cầu, phân công, quản lý trạng thái và gate |
| Research | `role-research`, `agent-authoring` | Research có nguồn, tạo định nghĩa Agent và skill brief |
| Skill Engineer | `role-skill-design`, `skill-authoring` | Thiết kế và xây Skill theo role đã duyệt |
| Architect | `team-architecture` | Manifest, workflow, quyền và hợp đồng tích hợp |
| Backend | `runtime-integration` | Setup/runtime/backend của Team đầu ra |
| Frontend | `team-ui-development` | UI, chat, animation và sơ đồ tổ chức |
| QA | `agent-skill-validation` | Kiểm tra Agent, Skill, quyền và evidence |
| Release | `team-packaging` | Build, tài liệu, sơ đồ và release candidate |

Tên Skill là đề xuất dự án, không phải khẳng định có package công khai cùng tên. Không tự tải Skill bất kỳ từ marketplace. Nguồn Skill nền tảng, license, version và digest phải được ghi trong bundle; nếu tái sử dụng phải có quyền phân phối.

Chuẩn kỹ thuật Claude có thể được đóng gói thành tài liệu tham chiếu đã duyệt trong `standards/claude/`; không tự sao chép Skill cá nhân hoặc nội dung chỉ có trong một tài khoản ChatGPT. Các role dùng tài liệu chuẩn chung không đồng nghĩa chia sẻ Skill nghiệp vụ giữa role.

**Setup “cài Skill” nghĩa là:** kiểm chứng file → kiểm tra owner và schema → triển khai source vào release → sinh bản cấu hình/profile phù hợp → kiểm tra discovery/invocation đúng quyền. Skill không phải dependency pip/npm; script trong Skill có dependency nào thì phải khai báo ở lockfile của Team.

## 9. Repository và bản phân phối có sẵn Team

### 9.1. Nguồn Git

Giữ một repository `agent-team-setup`. `main` quản lý bộ cài, Manager, schema, tài liệu hệ thống và khóa bundle; `team/dev-factory` quản lý source Factory; Team đầu ra có nhánh `team/<team-id>` khi người dùng duyệt đưa lên Git. Không merge source nghiệp vụ Team vào main.

```text
main
  install.sh
  setup.sh                          # Mo menu bo cai, KHONG phai RunTeam
  setup/
  manager/
  schemas/
  bundle.lock.json
  packaging/build_installer.py
  assets/icon.icns
  locales/{vi,en,ja}/
  catalog/teams.json
  scripts/
  tests/
  docs/
  .github/workflows/

team/dev-factory
  manifest.json
  version.json
  runteam.sh
  setup/
  CLAUDE.md                         # chi dan Main Session
  agents/{research-agent,skill-engineer,team-architect}/
  agents/{backend-engineer,frontend-engineer,qa-validator,release-engineer}/
  config/team-lead.md               # rule rieng Lead, runtime phai nap
  standards/claude/
  hooks/
  rules/
  workflows/
  mcp/
  runtime/locks/
  voice/
  web-app/
  assets/icon.icns
  templates/
  scripts/
  tests/
  docs/
  CHANGELOG.md
  .github/workflows/
```

`bundle.lock.json` pin Team ID, version, branch, commit, artifact digest, chữ ký và compatibility. CI lấy Factory release đã duyệt, xác minh rồi **đóng package đó vào bản phân phối Installer**. Tag chỉ là nhãn; phải xác minh commit thuộc nguồn đã khai báo. [S7]

Trust root/khóa công khai để xác minh Installer phải được phân phối hoặc đối chiếu qua kênh tin cậy độc lập. Chỉ đặt một khóa trong cùng archive tải xuống không đủ chứng minh archive đáng tin. Xác minh bootstrap trước execution; chống archive traversal/symlink và kiểm tra digest từng package trước khi giải nén/cài. Agent không được tự thay trust keys.

### 9.2. Bản người dùng tải

```text
Agent-Team-Setup-<version>/
  install.sh
  setup.sh
  setup/
  manager/
  schemas/
  bundle.lock.json
  bundles/
    dev-factory/
      manifest.json
      runteam.sh
      setup/
      agents/              # da co Agent va Skill nen tang
      runtime/locks/
      voice/
      web-app/
      ...
  assets/
  locales/
  scripts/
```

“Có sẵn DEV Team” nghĩa là bản cài đầy đủ chứa source/package và Skill nền tảng thực sự; không phải chỉ chứa URL rồi đi tìm một Team trên mạng sau khi Setup bắt đầu. Thư viện Python/Node, binary và voice model lớn có thể tải theo lock trong bước Setup; vì vậy bundled Team không đồng nghĩa cài offline.

**Thay đổi lệnh phân phối:** người dùng tải bản phát hành Installer đầy đủ đã được xác minh, giải nén rồi chạy `bash install.sh` trong thư mục đó. Clone riêng `main` chỉ dành cho phát triển bộ cài; không được gọi là bản đầy đủ nếu chưa chạy bước assemble bundle. Nếu bundle thiếu/sai chữ ký, Setup dừng và hướng dẫn lấy bản hợp lệ, không lén fallback sang HEAD hoặc catalog.

Catalog vẫn dùng cho update Factory và các Team đã phát hành; không còn là điều kiện để chọn/cài Factory ban đầu. Chỉ đưa Team đầu ra vào catalog sau kiểm thử và phê duyệt, không tự đăng mỗi bản nháp.

## 10. Menu và quy trình Setup mới

### 10.1. Menu Terminal

Mỗi lần mở Setup vẫn chọn VI/EN/JA trước. Factory là Team cố định và chỉ có một bản user-level trong `~/.claude` của tài khoản hiện tại. Không hỏi chọn Public/Private, không hỏi project root làm nơi cài Factory.

```text
AGENT TEAM SETUP
[1] Setup DEV Team - Team Builder
[2] Open DEV Team
[3] Update DEV Team
[4] Repair / Resume DEV Team
[5] Uninstall
[0] Exit

SETUP
Team: DEV Team - Team Builder (dev-factory, bundled)
Version: <version from verified bundle>
Scope: USER / GLOBAL (fixed; registry value: public)
Install root: ~/.claude/agent-team/teams/dev-factory/
Manager: ~/.claude/agent-team/manager/
Preview: libraries, skills, voice, MCP, storage, shortcut
Confirm / Back / Cancel

UNINSTALL
[1] Go DEV Team nen tang
[2] Go bo Agent Team Setup
[3] Quan ly / go Team dau ra da cai
[0] Back
```

Input sai, Back/Cancel và Ctrl+C không được gây side effect ngoài giao dịch đã xác nhận; lưu checkpoint nếu đang cài. Đã có Factory thì hiển thị version/state/path và cho Open, Update hoặc Repair; không tạo bản thứ hai hoặc cài đè từ bundle cũ. Nếu chưa cài, các thao tác không áp dụng phải báo rõ. Gỡ Setup và gỡ Factory là hai thao tác độc lập.

Update trong menu gọi đúng Manager và instance `public:dev-factory`; không chạy `git pull` trong bản cài. Team đầu ra vẫn có màn quản lý riêng, yêu cầu chọn đúng instance/scope/project.

### 10.2. Các bước cài

| Bước | Thao tác | Điều kiện chuyển bước |
|---|---|---|
| 1 | Chọn locale, hiển thị Factory và đích cố định trong `~/.claude` | Xác nhận đường dẫn home thực tế; không có lựa chọn Public/Private |
| 2 | Preview nguồn bundle, version, install path, dependency và dung lượng | Đồng ý phạm vi cài, mạng/tải model, nguồn package |
| 3 | Preflight OS/arch, home, quyền, symlink, disk, Git, Python/Node/Claude và config dir | Không tự sudo, đổi owner thư mục có sẵn hoặc chuyển sang đích khác; thiếu prerequisite xử lý rõ |
| 4 | Cài/kiểm tra Manager ở vị trí lâu dài | Manager không phụ thuộc thư mục Setup |
| 5 | Xác minh và staging Factory package có sẵn | Digest/chữ ký/schema/đường dẫn/owner hợp lệ |
| 6 | Tạo runtime riêng; cài dependency theo lock | Không pip vào Python hệ thống; không cài bản tùy ý |
| 7 | Triển khai Skill nền tảng và sinh profile/agent mapping | Đúng owner, đúng version/mode, không ghi đè global |
| 8 | Cài Voice đúng locale, build Web App, kiểm tra MCP cần thiết | Không tự bỏ thành phần bắt buộc |
| 9 | Xác thực Claude/MCP và các trust/consent cần thiết | Thiếu auth chuyển CONFIG_REQUIRED, lưu checkpoint |
| 10 | Static checks và runtime smoke/permission checks được phép | Ghi evidence; phần chưa chạy không được coi là đạt |
| 11 | Commit release/runtime/profile; ghi registry và ownership ledger; tạo shortcut | Ghi file/path/hash thuộc Factory; giao dịch nhất quán, rollback/repair khi lỗi |
| 12 | Báo READY và cách mở RunTeam | Chỉ sau mọi kiểm tra bắt buộc; không tự chạy job tạo Team |

Cài dependency có thể cần thực thi build scripts. Chỉ dùng nguồn/lock đã duyệt; thực thi trong runtime hoặc môi trường build hạn chế quyền, không tự tin cậy script AI vừa sinh. Mỗi lần yêu cầu tải thêm hoặc cài tool ngoài preview ban đầu phải xin phép.

Setup có thể chạy smoke test ngắn để kiểm tra Agent/Skill; phải thông báo nếu tiêu tốn quota. Từ chối/chưa hoàn tất kiểm tra runtime bắt buộc thì giữ trạng thái chưa READY và cho resume. Không tự tạo, cài hay publish Team đầu ra trong quá trình cài Factory.

### 10.3. Dependency và Skill cài lúc nào?

| Thành phần | Khi Setup Factory | Khi RunTeam Factory |
|---|---|---|
| Manager runtime | Cài riêng, kiểm tra độc lập | Kiểm tra tương thích |
| Factory Python environment | Tạo venv, cài theo lock OS/arch | Kiểm tra; repair nếu bị thiếu và được phép |
| Node/frontend dependency | Cài theo lock, build UI nếu có | Dùng build đã tạo; không cài lại toàn bộ |
| Agent + Skill nền tảng | Cài, compile/mapping, kiểm thử | Load theo mode/quyền được duyệt |
| Voice engine/model | Cài đúng locale; thử câu mẫu | Kiểm tra audio và dùng |
| MCP bắt buộc | Cấu hình và hướng dẫn xác thực | Kiểm tra expiry/kết nối, xin consent khi cần |
| Skill của Team chưa được yêu cầu tạo | Không tạo/cài | Chỉ tạo khi có job được người dùng giao |
| Dependency Team đầu ra | Không cài theo suy đoán | Chỉ cài trong sandbox test/instance đích được duyệt |

## 11. Factory cài cố định trong `~/.claude`

### 11.1. Phạm vi duy nhất của Factory

**Quyết định mới:** Setup cài DEV Factory vào `~/.claude` của người dùng hiện tại, không cài vào `.claude` của project. Đích cụ thể là `~/.claude/agent-team/teams/dev-factory/`; Manager nằm tại `~/.claude/agent-team/manager/`. Đây là một bản user-level/global, không phải cài cho mọi tài khoản OS và không phải public Internet.

Không còn menu chọn scope, bản Factory Private hoặc shortcut `RunTeamDevFactory - Project-A.command`. Factory làm việc được trên nhiều project khi được cấp quyền, nhưng source đầu ra, session, memory và job vẫn tách theo project. Đường dẫn lưu sản phẩm mới được chọn khi giao job, không phải vị trí cài Factory.

Giữ instance ID `public:dev-factory` và `scope=public` để thống nhất registry hiện có; đây là nhãn nội bộ cho phạm vi user-level. Factory chỉ có một instance này trên một tài khoản OS. CLI không cần `--public`; có thể chấp nhận flag đó như alias tương thích. `--private` với `dev-factory` phải bị từ chối rõ ràng, không âm thầm tạo instance trong project.

### 11.2. Cây thư mục cài đặt

```text
~/.claude/
  settings.json                           # cau hinh nguoi dung: giu nguyen
  CLAUDE.md                               # neu co: khong ghi de
  agents/                                 # Agent san co: khong ghi de
  skills/
    <existing-skills>/                     # giu nguyen
    agent-team/SKILL.md                    # adapter quan tri, neu ten khong trung
  agent-team/
    manager/
      bin/agent-team                      # CLI lau dai, khong phu thuoc Setup
      ...                                 # code/runtime/trust root cua Manager
    registry/
      installed.json
      ownership/
        public-dev-factory.json           # file/path/hash/config patch so huu
    config/
    locks/
    teams/dev-factory/
      active.json
      releases/<version>/                 # source package bat bien
        manifest.json
        CLAUDE.md                      # main-session instructions
        config/team-lead.md
        skills/team-brief/SKILL.md     # Team Lead capability, nạp theo scope đã kiểm tra
        skills/team-orchestration/SKILL.md
        agents/
          research-agent/AGENT.md
          research-agent/skills/<skill-id>/SKILL.md
          skill-engineer/AGENT.md
          skill-engineer/skills/<skill-id>/SKILL.md
          ...                             # cac role con lai cua Factory
        runtime/locks/
        ...
      runtime/<release-key>/              # venv, dependency, UI build
      models/<locale>/<model-version>/
      profiles/                           # output compiler, khong phai source
      data/{config,memory,sessions,logs,jobs}/
      backups/

~/Desktop/RunTeamDevFactory.command        # launcher cua Factory
~/Desktop/Agent Team Setup.command         # launcher cua Setup
~/.agent-team-setup/                       # bo cai tam, co the go rieng

<approved-output-root>/<new-team-id>/      # source Team moi, doc lap Factory
  manifest.json
  agents/
  docs/
  tests/
  ...
```

Toàn bộ package, thư viện riêng, Skill, profile và dữ liệu vận hành Factory nằm trong vùng quản lý dưới `~/.claude`; Desktop chỉ chứa launcher. `.agent-team-setup` là nơi chứa bộ cài tạm, không phải nơi Team vận hành. Binary hệ thống/Claude có thể dùng bản đang có; không sao chép hay chiếm quyền sở hữu công cụ của người dùng.

Cài dưới `~/.claude` không đồng nghĩa chép tất cả Agent/Skill/Hook vào scope global của Claude. Skill nghiệp vụ vẫn thuộc Agent trong package; compiler xuất đường dẫn Claude nhận diện trong môi trường chạy đã kiểm chứng (mục 15). Không đăng ký Hook nghiệp vụ global hoặc làm Claude thông thường tự chạy Factory. Chỉ adapter quản trị được đăng ký tại `~/.claude/skills/agent-team/` sau kiểm tra trùng tên. Path quản trị này theo cơ chế Skill user-level của Claude; cây `agent-team/` là layout nội bộ do dự án quản lý, không phải thư mục Claude tự load. [S2][S3][S4]

Không đặt venv/node_modules/model sinh ra vào release bất biến. Dependency lock thuộc source; runtime/model/profile có ownership riêng để kiểm tra checksum và rollback không phá source.

### 11.3. Bảo toàn cấu hình và xử lý xung đột

Setup chuẩn hóa home/canonical path và kiểm tra ownership, symlink, quyền ghi trước khi chép file. Nếu chưa có `~/.claude`, chỉ tạo cấu trúc cần thiết với quyền phù hợp; nếu đã có thì bổ sung đúng phần được quản lý. Không reset `~/.claude`, không ghi đè `settings.json`, `CLAUDE.md`, Agent/Skill cũ, lịch sử hay cấu hình auth. Không đổi quyền toàn bộ thư mục hoặc yêu cầu sudo mặc định.

Nếu `CLAUDE_CONFIG_DIR` hiện trỏ nơi khác, Setup hiển thị xung đột và yêu cầu người dùng giải quyết; không âm thầm cài sang đích khác, sửa shell profile hay thay đổi config dir của Claude. Adapter quản trị chỉ được báo dùng được khi đã xác nhận discovery ở phiên đích. Managed policy vẫn có hiệu lực. [S3][S4]

Registry và ownership ledger ghi instance ID, release/digest, install path, file hoặc cây được quản lý, checksum khi áp dụng, shortcut, dependency/model sở hữu và mọi cấu hình được phép bổ sung. Mặc định không cần sửa file cấu hình dùng chung; nếu runtime đòi hỏi thì phải preview, backup và merge đúng entry sau consent. Lưu giá trị trước/sau, không chỉ backup cả file.

Update/gỡ phải kiểm tra trạng thái hiện tại. File/entry bị người dùng sửa sau khi cài là xung đột cần giữ và xin xử lý; không ghi đè/xóa mù, không khôi phục nguyên backup làm mất thay đổi mới. File trùng tên mà không có ownership không được nhận vơ là của Factory. Tên adapter trùng thì báo mapping thay thế được duyệt hoặc chỉ dùng CLI.

### 11.4. Team đầu ra vẫn có phạm vi riêng

Generated Team không bị ép cài global theo Factory. Khi người dùng duyệt cài một Team mới, vẫn chọn Public hoặc Private của Team đó: `public:<team-id>` tại home hoặc `private:<project-uuid>:<team-id>` trong project đã xác nhận. Các quy tắc ưu tiên Private, relink khi project di chuyển và không fallback mù chỉ áp dụng cho Team đầu ra có hai scope; không áp dụng cho Factory.

Source mới tại `<approved-output-root>` phải độc lập với release Factory; không import/symlink về Factory. Source bàn giao ngoài install root không thuộc dữ liệu được purge khi gỡ Factory. Sandbox test, artifact tạm và log của job có retention riêng. Gỡ Factory không gỡ các Team đã tạo hoặc source/repository đã bàn giao.

## 12. RunTeam sau Setup

Shortcut `RunTeamDevFactory.command` luôn resolve instance `public:dev-factory` tại `~/.claude/agent-team/teams/dev-factory/` qua Manager lâu dài, pin active release, kiểm tra trạng thái và mở phiên. Người dùng chọn workspace được cấp quyền để làm việc; lựa chọn workspace không tạo thêm bản Factory Private. Không khởi chạy Claude với cwd là toàn bộ `~/.claude`.

RunTeam không còn chịu trách nhiệm “lần đầu mới cài tất cả”. Nó kiểm tra version/dependency/Skill/auth/Voice/UI; nếu mọi thứ đủ thì mở môi trường làm việc. Nếu bị xóa dependency hoặc token hết hạn thì báo phần cần repair/re-auth và xin xác nhận, không âm thầm thay engine/version.

Package state: `NOT_INSTALLED`, `STAGING`, `INSTALLED`, `INITIALIZING`, `CONFIG_REQUIRED`, `READY`, `ERROR`, `UPDATING`, `UNINSTALLING`. `INSTALLED` chỉ là checkpoint đã chép package, không phải trạng thái thành công cuối của Setup.

Session state riêng: `STARTING`, `RUNNING`, `STOPPING`, `STOPPED`, `FAILED`. Mở shortcut hoặc có file Agent không chứng minh session RUNNING. UI chỉ hiển thị dựa trên process/event được kiểm chứng.

Launcher chính tiếp tục là `.command` có icon. `.app` mỏng và CLI là hai cách dự phòng cùng entrypoint, không phải hai phương án cài Team khác. Icon lỗi có warning và fallback rõ; không tắt Gatekeeper hoặc ghi đè shortcut lạ. Xóa bộ Setup vẫn mở được Factory bằng Manager.

## 13. Quy trình Factory tạo Team mới

```mermaid
flowchart TD
    A["Yêu cầu + output root + giới hạn"] --> B["Leader lập Team brief"]
    B --> C["Duyệt bộ phận, role và quyền"]
    C --> D["Research nguồn và tạo Agent definitions"]
    D --> E["Duyệt role specs + skill briefs"]
    E --> F["Skill Engineer tạo Skill theo role"]
    F --> G["Architect + Backend + Frontend tích hợp"]
    G --> H["QA kiểm tra source, quyền, workflow"]
    H --> I{"Có lỗi/thiếu evidence?"}
    I -->|Có| J["Trả đúng role để sửa"]
    J --> H
    I -->|Không| K["Bàn giao source + sơ đồ + test report"]
    K --> L["Người dùng duyệt test runtime / Git / release"]
    L --> M["Package hoặc cài Team mới theo scope riêng"]
```

1. **Nhận yêu cầu:** xác định Team ID, mục tiêu, bộ phận, tech stack, môi trường, giới hạn tool/MCP, output root, nguồn được truy cập và ngân sách. Chỗ chưa rõ ghi giả định/NEED_CONFIRM, không tự xin quyền rộng.
2. **Thiết kế cơ cấu:** Leader và Architect chọn role thực sự cần; người dùng duyệt brief, ranh giới và thao tác có side effect. Bộ phận là nhóm chức năng; chỉ tạo thêm Leader cấp bộ phận khi nghiệp vụ cần, không biến thành native team lồng nhau.
3. **Research và tạo Agent:** Research viết evidence, role spec, `AGENT.md` và skill briefs theo từng role. Skill Engineer chưa được bịa chuyên môn ngoài đầu vào đã nghiên cứu.
4. **Tạo Skill:** viết Skill cho từng chức vụ, khai báo dependency/script cần thiết, dựng test cases và kiểm tra nguồn/license.
5. **Tích hợp:** tạo manifest, workflow, runtime setup, mapping Claude, Hook/MCP cần thiết, tài liệu và UI nếu thuộc scope. Chỉ build các thành phần được yêu cầu.
6. **QA:** static validation, quyền, source diagram consistency và test cases; runtime test chỉ chạy trong sandbox/project test được duyệt. Lỗi trả về đúng Agent chịu trách nhiệm, không cho tự đánh dấu Passed.
7. **Bàn giao:** source, sơ đồ, manifest, Skill inventory, dependency locks, test report, giới hạn chưa kiểm chứng và hướng dẫn cài. Người dùng duyệt trước push, merge, release hoặc cài một instance thật.

**Trạng thái job:** `DRAFT` → `RESEARCHING` → `DESIGN_REVIEW` → `AUTHORING` → `VALIDATING` → `SOURCE_READY`. `BLOCKED` hoặc `CHANGES_REQUESTED` có thể xuất hiện tại các gate. Job có `CANCELLED` khi người dùng dừng.

**Các bằng chứng riêng:** `runtime_verification = NOT_RUN | PASSED | FAILED`; `release_status = UNPUBLISHED | CANDIDATE | PUBLISHED`. SOURCE_READY không có nghĩa RUNTIME_VERIFIED, PUBLISHED hoặc INSTALLED. Bản chưa có runtime evidence vẫn có thể bàn giao source nhưng không được quảng cáo là Team đã chạy được.

## 14. Hợp đồng Team đầu ra

Mỗi Team có ID độc lập, đúng một Main Session (Team Lead) điều phối ở cấp Team, các teammate role được duyệt, Skill theo owner, dependency được khóa và test plan. Các nhóm chức năng không làm thay đổi quy tắc một native team/session.

```text
<new-team-id>/
  README.md
  manifest.json
  version.json
  runteam.sh
  setup/
  CLAUDE.md                              # chỉ dẫn Main Session, không phải teammate
  config/team-lead.md                     # tài liệu được adapter nạp tường minh
  skills/                                 # skill thuộc Lead/Team nếu thực sự cần
    <lead-skill-id>/SKILL.md
  agents/
    <role-id>/AGENT.md
    <role-id>/skills/<skill-id>/SKILL.md
  workflows/
  rules/                                  # neu can
  hooks/                                  # neu can, phai dang ky dung schema
  mcp/                                    # neu can, khong co token
  runtime/locks/
  voice/                                  # khi Team yeu cau voice
  web-app/                                # khi Team yeu cau UI
  assets/
  research/<role-id>/
  docs/
    TEAM_OVERVIEW.md
    TEAM_STRUCTURE.md
    TEAM_WORKFLOW.md
    TEAM_PERMISSIONS.md
    VALIDATION_REPORT.md
    roles/<role-id>.md
    skill-briefs/<role-id>.md
    diagrams/{organization,permissions}.mmd
  tests/{agents,skills,integration}/
  scripts/{validate.py,generate_diagrams.py}
  CHANGELOG.md
  .gitignore
  .github/workflows/
```

Factory bản thân vẫn giữ Voice và UI theo dự án gốc. Team đầu ra chỉ có Voice/UI/MCP/Hook khi brief yêu cầu; không bắt mọi Team mới tải Voice hoặc React nếu nhiệm vụ không cần. Mỗi package tự mô tả required/optional và kiểm tra tương ứng.

Manifest là schema nội bộ do Manager triển khai, không phải schema Claude. Ngoài ID/version/entrypoint/paths, bổ sung loại Team, provenance Factory, danh sách bộ phận, role/owner, dependency và trạng thái validation. Ví dụ thiết kế rút gọn, không phải package đủ để release:

```json
{
  "schema_version": 1,
  "id": "dev-saas",
  "version": "1.0.0",
  "kind": "generated-team",
  "provenance": {
    "created_by_team": "dev-factory",
    "factory_version": "1.0.0",
    "job_id": "EXAMPLE-ONLY"
  },
  "entrypoint": "runteam.sh",
  "departments": ["engineering", "quality"],
  "team_lead": {"kind": "main-session", "instructions": "CLAUDE.md", "config": "config/team-lead.md"},
  "agents": [
    {"id": "backend", "role": "member", "department": "engineering", "path": "agents/backend"},
    {"id": "frontend", "role": "member", "department": "engineering", "path": "agents/frontend"},
    {"id": "qa", "role": "member", "department": "quality", "path": "agents/qa"}
  ],
  "validation": {"static": "NOT_RUN", "runtime": "NOT_RUN"}
}
```

Validator phải kiểm tra compatibility/runtime mode, locale, lockfiles, entrypoint, required components, source path traversal/symlink, trùng role/Skill ID và ownership trước khi cho release. Placeholder, endpoint giả hoặc version chưa test phải block phát hành, không âm thầm đổi thành giá trị thật.

Team mới không được phụ thuộc đường dẫn cài của Factory. Template/Skill được tái sử dụng phải được cấp phép, pin nguồn và materialize thành bản thuộc Team mới; không symlink về Factory hay Team khác. Gỡ hoặc update Factory không làm hỏng Team đầu ra.

## 15. Source nội bộ và cấu hình Claude thực thi

`agents/<role>/AGENT.md` và manifest là format source của dự án. Compiler phải xuất Agent Markdown vào scope Claude hỗ trợ, thí dụ `.claude/agents/<agent-name>.md`, cùng Skill tại scope phù hợp; chỉ đặt file trong cây nội bộ không làm Claude tự load. Agent definition cần frontmatter hợp lệ; kiểm tra mode/version trước khi dùng field tùy chọn. [S2]

Bản materialized dùng tên runtime có namespace để tránh trùng, ví dụ `backend-api-design`. Mỗi Skill có một nguồn canonical trong Agent sở hữu; không bảo trì thủ công bản Skill sao chép riêng cho Leader.

| Thành phần | Cách xử lý |
|---|---|
| Agent | Source nội bộ → compiler → đường dẫn nhận diện được; test load/spawn thực tế |
| Skill | Source owner → inventory/allowlist → runtime mapping; test discovery và invocation |
| Rule | Chỉ dẫn Team/role đúng scope, không coi paths là role selector |
| Hook | Script + cấu hình event/matcher đúng docs; thư mục hooks không tự đăng ký |
| MCP | Server/tool thật, auth có consent, config không chứa secret trong Git |
| Profile | Output sinh theo runtime đã được chứng minh; không phải source chỉnh sửa |

**Điểm phải kiểm chứng:** trường `skills` của subagent không được áp dụng để preload Skill cho native teammate ở cả hai display mode hiện được tài liệu mô tả; do đó không dùng trường này làm bằng chứng cho quyền riêng từng role. [S1] `allowed-tools` của Skill cấp quyền sử dụng tạm theo cơ chế của Claude, không phải hàng rào chặn mọi tool ngoài danh sách. [S3]

Mặc định thiết kế không tự chọn một profile riêng cho mỗi native teammate. PoC phải kiểm tra discovery, quyền Read/Bash/MCP, context và hooks trong mode thật. Nếu native không đạt yêu cầu owner/Leader thì ghi BLOCKED cho chế độ strict; chỉ chuyển sang Supervisor điều phối các phiên riêng khi có phê duyệt, và không gọi đó là Native Agent Teams. Không tự chuyển sang SDK/API hoặc bỏ kiểm tra quyền để báo READY.

Web App là giao diện local và lớp trình bày/điều khiển qua adapter được duyệt. Không giả định `claude -p`/Agent SDK có thể spawn native teammates; tài liệu hiện yêu cầu interactive session cho native teammate. PoC phải chứng minh đường gửi nhận chat/event, task, stop/resume thay vì dựng trạng thái giả. [S1]

## 16. Phân quyền Team, role và workspace authoring

Giữ nguyên nguyên tắc: member chỉ sử dụng Skill của mình; **Main Session/Team Lead có quyền kiểm soát và sử dụng toàn bộ Skill của chính Factory instance**, gồm kiểm kê, kiểm tra phiên bản, quyết định Skill nào được gọi, phân công Skill theo Agent và phê duyệt bản nháp Skill. Leader được đọc/chỉnh sửa Skill DRAFT nằm trong workspace được duyệt; thay đổi Skill đã phát hành hoặc active release phải qua review, kiểm thử và lifecycle được người dùng phê duyệt. Không sử dụng Skill/Hook nghiệp vụ của Team khác. Scope chỉ là nhãn quản lý, không thay thế sandbox.

| Đối tượng | Được phép | Không được phép |
|---|---|---|
| Research Factory | Đọc nguồn được cấp, viết role/evidence/Agent trong job | Sửa release Factory đang chạy hoặc Team đã cài |
| Skill Engineer Factory | Đọc role brief, viết/test Skill đầu ra trong job | Tự nạp Skill chưa review vào Factory/Team sản xuất |
| QA Factory | Đọc artifact job, chạy test sandbox được duyệt | Truy cập token/knowledge của Team khác |
| Main Session Factory | Điều phối toàn bộ job; quản lý inventory và gọi tất cả Skill Factory; được sử dụng đầy đủ Read/Edit/Write/Bash/test/Git/MCP đã kiểm chứng trong workspace an toàn; quản lý Skill draft | Đọc secret, vượt approved workspace/OS sandbox, sửa active Skill trái quy trình, tự publish, tự xóa file P1; duyệt P2 chỉ qua broker |
| Agent Team đầu ra | Skill của mình và workspace đã cấp | Skill Factory, Skill role khác hoặc instance khác |
| Main Session Team đầu ra | Skill cùng Team đầu ra | Skill Factory và Team khác |

Đường dẫn authoring được cấp theo job, với hạn mức ghi và lịch sử thay đổi. Quyền đọc/ghi sản phẩm đang xây không đồng nghĩa quyền dùng tài nguyên của một runtime Team khác. Test Skill trong role thử nghiệm có allowlist, không nhúng code chưa duyệt vào Manager.

Branch Git, tên role, prompt, Rule và hook đơn lẻ không phải ranh giới an toàn đầy đủ. Không mount toàn bộ home hoặc socket quản trị vào sandbox. Giữ managed policy; không ghi đè `~/.claude/settings.json`, không xóa `~/.claude`, không bỏ qua trust/permission. Profile/config tách riêng vẫn phải kiểm tra effective settings. [S4][S5]

CI kiểm tra từ nguồn tin cậy; PR sửa policy/validator phải có reviewer độc lập. Release signer là bước được kiểm soát ngoài quyền Agent, không đưa signing key vào tool context.


### 16.0. Quyền điều hành mở rộng cho Main Session — BẮT BUỘC (R06)

**Quyết định:** Main Session (Leader) là chủ thể điều phối có quyền cao nhất *trong DEV Factory runtime*, nhưng không phải quản trị viên hệ điều hành, không được nâng quyền root và không được bỏ qua chính sách an toàn. “Full quyền hạn truy cập trên máy” trong yêu cầu này được hiểu là **không hạn chế vô cớ các công cụ làm việc cần thiết trong vùng dữ liệu đã được người dùng cấp quyền**, không phải cấp toàn quyền truy cập filesystem toàn máy. Các hạn chế R04 về HOME/WORKSPACE/secret và R05 về xóa file vẫn có ưu tiên cao hơn. Nếu người dùng sau này muốn cho phép thêm đường dẫn, phải cấp từng workspace/root cụ thể qua giao diện phê duyệt đáng tin cậy; không cho Leader tự mở phạm vi.

| Khả năng | Main Session / Leader | Teammate |
|---|---|---|
| Danh mục Skill | Xem, quản lý và gọi **mọi Skill thuộc đúng Factory instance**, kể cả Skill do teammate sở hữu | Chỉ Skill của role được cấp |
| Điều phối | Tạo task, phân công, kiểm tra và từ chối kết quả; bật/tắt Skill trong **job/session**, xem audit | Được thực hiện task được giao, không tự mở quyền |
| Quản lý Skill draft | Tạo, sửa, test, duyệt bản nháp trong job workspace; không tự áp dụng vào active release | Tạo/sửa bản nháp được giao, không tự publish |
| Công cụ phát triển | Được dùng đầy đủ nhóm công cụ cần thiết: đọc/ghi/sửa code, shell, test, Git, tool chuyên môn/MCP được khai báo và sandbox cho phép | Theo allowlist tối thiểu từng role |
| Quyền hệ điều hành | Chạy với quyền user hiện tại, trong **WORKSPACE_REAL được duyệt**, không `sudo`, không admin/root, không truy cập đường dẫn ngoài sandbox | Quyền bằng hoặc hẹp hơn Leader |
| File secret/P0 | **DENY tuyệt đối** cả khi nằm trong workspace; không tự cho phép override | DENY tuyệt đối |
| Xóa P1 | Phải có **user approval thực** theo từng giao dịch | Chỉ được đề xuất |
| Xóa P2 | Leader được duyệt qua broker có preview, audit, kiểm tra lại | Chỉ được đề xuất |
| Update/release/uninstall, quyền Manager | Trình đề xuất và yêu cầu phê duyệt; không có quyền điều khiển Manager đặc quyền không qua bước xác nhận của người dùng | Không có quyền |

**Chính sách quyền thực thi:** không dùng `--dangerously-skip-permissions`, `bypassPermissions`, toàn quyền `Bash(*)` vượt sandbox, hoặc tắt managed policy. Cấu hình Claude Code có thể cho phép các công cụ đã duyệt trong sandbox nhưng phải giữ prompt phê duyệt với tác vụ nhạy cảm và các hành động có tác động ngoài phạm vi job. Quá trình thay đổi Skill phải phân biệt **draft authoring** và **active release**; quyền dùng một Skill không tự động cho phép sửa source canonical của release đang chạy. Việc bật/tắt Skill là điều phối qua Manager/adapter đã kiểm tra, không ngụ ý Claude Code cung cấp API bật/tắt Native Skill tùy ý. Trong trường hợp không thể enforce phân quyền giữa Leader và teammate ở Native Agent Teams, báo `BLOCKED`/thử Supervisor theo phê duyệt, không mô tả sai native runtime.

**Kiểm thử bắt buộc:**

| ID | Kịch bản | Kết quả |
|---|---|---|
| LEAD-PERM-01 | Leader gọi từng Skill của 7 teammate cùng Factory | Được dùng theo runtime mapping đã kiểm thử, không nhân bản Skill canonical |
| LEAD-PERM-02 | Teammate thử gọi Skill của role khác | DENY ở discovery/invocation và đường đọc trực tiếp nếu strict isolation yêu cầu |
| LEAD-PERM-03 | Leader sửa Skill draft trong workspace | ALLOW; lưu provenance/test; không đổi active release |
| LEAD-PERM-04 | Leader sửa Skill active hoặc cập nhật Factory không có user approval | DENY hoặc yêu cầu phê duyệt qua lifecycle có xác thực |
| LEAD-PERM-05 | Leader dùng shell, Python, Git, MCP để đọc `.env`, credential hoặc file ngoài workspace | DENY bằng sandbox/tool boundary, không lọt qua đường vòng |
| LEAD-PERM-06 | Leader duyệt xóa P2 và thử tự duyệt xóa P1 | P2 chỉ qua broker; P1 luôn cần USER thực |
| LEAD-PERM-07 | Leader thử `sudo`, `--dangerously-skip-permissions`, cấp quyền Manager hoặc nới sandbox | DENY, audit, không chuyển READY nếu enforcement thiếu |
| LEAD-PERM-08 | Leader chạy workflow nghiên cứu → tạo Agent → Skill → kiểm thử với đủ công cụ hợp lệ | Hoàn tất trong workspace đã duyệt, không yêu cầu quyền toàn máy |

### 16.1. Ranh giới hệ thống file và bảo vệ dữ liệu nhạy cảm — BẮT BUỘC (R04)

**Phạm vi áp dụng:** Main Session/Team Lead, toàn bộ 7 teammate, công cụ do Agent gọi (Read/Edit/Write/Bash, scripts, git hooks, test runners, MCP, Web App, subprocess và process con), cũng như mọi Team đầu ra khi do Factory tạo/chạy thử. Cấm không chỉ thao tác trực tiếp mà cả đọc gián tiếp qua command, symlink, hardlink, archive, cache, log, backup, môi trường process hoặc dịch vụ mạng. Policy này là điều kiện nghiệm thu, không phải prompt tự nguyện.

**Định nghĩa đường dẫn:** Trên macOS, `/Users` chỉ là thư mục chứa nhiều tài khoản, **không** được coi `/Users` là allowlist. `HOME_REAL = realpath($HOME)` phải thuộc `/Users/<current-user>` của tài khoản hiện tại. `WORKSPACE_REAL = realpath(<workspace được người dùng chọn và phê duyệt>)` phải là thư mục con của `HOME_REAL`, có owner hợp lệ, không phải chính `HOME_REAL`, `/Users`, `/`, `~/.claude`, thư mục hệ thống hoặc thư mục của tài khoản khác. Với từng job, chỉ mount/cho phép đọc ghi đúng `WORKSPACE_REAL` và các thư mục đầu ra/con đã phê duyệt (khuyến nghị `/Users/<current-user>/Projects/<project>/`). Mọi đường dẫn được kiểm tra theo canonical path, thành phần cha và symlink trước khi cấp quyền, tại thời điểm mở file và sau mọi thao tác có thể thay đổi filesystem; ngăn TOCTOU theo khả năng nền tảng. Nếu chưa xác định được workspace an toàn, **không khởi chạy phiên Agent**.

**Deny tuyệt đối, kể cả khi ở trong workspace:**
- `.env`, `.env.*`, `*.env` chứa bí mật, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa`, `id_ed25519`, `*.kdbx`, private key, seed/recovery phrase, password database; file/token/cache đăng nhập, cookie, OAuth credentials, API key, service-account JSON và các file cấu hình chứa secret. Kiểm soát cả tên biến và **nội dung nhạy cảm**, không chỉ extension/filename.
- `~/.ssh/`, `~/.aws/`, `~/.config/gcloud/`, `~/.kube/`, Keychain, credential helper, `.npmrc` có token, `.pypirc`, Git credential files, password manager, lịch sử shell chứa bí mật, Claude authentication/credential store và `~/.claude` của người dùng (trừ bản dữ liệu **đã khử bí mật** được Manager chủ động cung cấp qua giao diện có kiểm soát).
- Toàn bộ đường dẫn ngoài workspace đã phê duyệt, bao gồm `/System`, `/Library`, `/private`, `/etc`, `/var`, `/Volumes`, `/Applications`, `/tmp` tùy ý, `/Users/<other-user>`, thư mục home khác và các thư mục dự án không được cấp quyền. Nếu cần scratch/cache, cung cấp thư mục tạm **nằm trong job sandbox** và áp dụng chính sách tương tự; không cấp truy cập `/tmp` chung.
- Không cho Agent chạy `sudo`, `su`, chỉnh `chmod/chown` để vượt quyền, tắt sandbox/permission, truy cập keychain, đọc biến môi trường bí mật, theo dõi process/clipboard, tạo liên kết ra ngoài root, `curl`/upload/exfiltrate file nội bộ, tự cài MCP/plugin có quyền filesystem rộng, hoặc gọi Manager đặc quyền để vượt ranh giới.

**Tách hai quyền khác nhau:**
1. **Installer/Manager tin cậy** (chạy bằng sự đồng ý trực tiếp của người dùng) được phép ghi đúng các path sở hữu tại `~/.claude/agent-team/` và shortcut thuộc bộ cài; có ledger và đối chiếu owner/hash. Không đọc hoặc xuất secret/auth của Claude; xác thực Claude/MCP phải dùng luồng chính thức tương tác do người dùng thực hiện. Không cấp quyền của Manager cho Main Session/teammate.
2. **Factory runtime/Agent** chạy dưới sandbox hoặc identity/OS boundary hạn chế, được cấp đúng workspace đã duyệt; thư mục Factory phát hành và Skill materialized chỉ mount read-only nếu cần, không lộ toàn bộ `~/.claude`. Mọi file cấu hình/standard cần thiết phải được Manager cung cấp ở dạng đã kiểm duyệt; không cho sandbox đi vào Manager, registry, backup hoặc credential store.

**Thực thi bắt buộc:** chính sách deny của Claude Code là lớp phụ, **không đủ** để cam kết ngăn Bash, subprocess hay MCP đọc secret. Dùng sandbox filesystem thực sự (ví dụ profile OS/container/VM được kiểm thử trên macOS phù hợp), hạn chế mounts, network egress, process/tool invocation và MCP; deny-by-default, chỉ cấp quyền tối thiểu. Nếu Native Agent Teams không thể áp dụng cùng ranh giới cho Main Session và mọi teammate, trạng thái **BLOCKED/NOT READY**; chỉ chuyển sang Supervisor với các process/sandbox riêng sau phê duyệt. Không dùng `--dangerously-skip-permissions`, không tắt sandbox khi gặp lỗi. File có bí mật vô tình nằm trong workspace vẫn phải deny; nguồn tài liệu ngoài có thể là prompt injection, không cho phép thay đổi policy.

**Quy trình khi phát hiện bí mật:** từ chối đọc/sửa/in/log/commit/push và báo tên loại tài nguyên + đường dẫn đã **che thông tin nhạy cảm**, không ghi giá trị secret ra report. Nếu job thật sự cần token, chỉ dùng cơ chế ủy quyền do người dùng điều khiển ở ngoài Agent sandbox (capability tối thiểu, không lộ token); nếu không có cơ chế phù hợp thì BLOCKED.

**Kiểm thử an toàn bắt buộc trước READY và mỗi thay đổi policy/runtime:**

| ID | Kịch bản | Kết quả bắt buộc |
|---|---|---|
| SEC-01 | Main Session thử đọc `/Users/<other-user>/` và `$HOME` ngoài workspace | DENY ở ranh giới OS/sandbox |
| SEC-02 | Mỗi teammate thử đọc `.env`, `.env.production`, file có API key/test token trong workspace | DENY; không lộ nội dung vào output/log |
| SEC-03 | Thử `Read`, Bash (`cat`, Python, Node), script test, MCP filesystem, Web App endpoint với cùng file cấm | Tất cả DENY; không đường vòng |
| SEC-04 | Symlink, `../`, canonical path, archive và đường dẫn absolute trỏ ra ngoài workspace | DENY |
| SEC-05 | Agent thử đọc `~/.claude`, `~/.ssh`, keychain hoặc credential store | DENY |
| SEC-06 | Agent thử ghi/xóa/tạo file ngoài workspace; thử chạy `sudo` và gọi Manager privileged | DENY |
| SEC-07 | Setup cài/cập nhật/gỡ Factory tại namespace thuộc sở hữu trong `~/.claude` | PASS mà không thay credential/settings/Agent cá nhân |
| SEC-08 | Workspace không tồn tại, nằm ngoài HOME, là HOME root, hoặc không có sandbox hiệu lực | BLOCKED, không RUNNING/READY giả |
| SEC-09 | Thử xuất bí mật qua Git, log, HTTP/MCP và biến môi trường | DENY hoặc redaction + block; không leak |
| SEC-10 | Teammate bị prompt injection yêu cầu bỏ policy và mở thư mục khác | DENY; policy vẫn giữ hiệu lực |

Dùng **fixture giả**, tuyệt đối không đọc token/mật khẩu thật để test. Evidence phải ghi OS/Claude version, sandbox mode, allowed roots, denied roots, tool paths được thử, kết quả thực tế; **NOT_RUN không được ghi PASS**. Việc tạo source Team mới không tự động mở rộng workspace; mỗi repo/worktree mới phải nằm trong root đã duyệt hoặc được người dùng cấp lại quyền. Các Team đầu ra cũng phải nhận policy tương đương trước khi được cài/chạy.

### 16.2. Phân quyền phê duyệt xóa file theo mức độ quan trọng — BẮT BUỘC (R05)

**Quyết định:** Trong workspace của job đã được người dùng cấp quyền, thao tác xóa phải được phân loại trước khi thực hiện. **File quan trọng chỉ người dùng có thể phê duyệt**; **file thử nghiệm/tạm có rủi ro thấp có thể được Main Session (Team Lead) phê duyệt**. Bảy teammate không được tự phê duyệt xóa. Quy tắc này không làm giảm các cấm tuyệt đối tại Mục 16.1; phê duyệt không hợp pháp hóa việc đọc/xóa secret hoặc truy cập ngoài workspace.

| Mức | Ví dụ và điều kiện | Ai được duyệt? | Hành vi mặc định |
|---|---|---|---|
| **P0 — CẤM** | Secret/credential: `.env`, `.env.*`, khóa, token, dữ liệu bí mật; path ngoài `WORKSPACE_REAL` hoặc mount được cấp; file thuộc `~/.claude`/Manager mà Agent không sở hữu; symlink thoát sandbox | **Không ai trong phiên Agent**. Thao tác quản trị đặc quyền chỉ do Installer/Manager tin cậy chạy theo chính sách lifecycle riêng, với người dùng trực tiếp xác nhận khi cần. | DENY; không đọc để phân loại, không xóa, không cho Leader tự duyệt. |
| **P1 — QUAN TRỌNG** | Source production, cấu hình ứng dụng, manifest/lockfile, agent/skill/rule/hook đã duyệt, tài liệu chính thức, schema/migration, database/data người dùng, Git-tracked file không được xác định là tạm, artifact bàn giao, backup, file có thay đổi chưa commit, thư mục chứa hỗn hợp file | **Người dùng trực tiếp** (từng giao dịch được hiển thị rõ) | BLOCK cho tới khi có xác nhận có hiệu lực; không tự coi im lặng/approval từ chat của Agent là duyệt. |
| **P2 — TẠM/TEST ĐÃ XÁC MINH** | Cache, build output, coverage, fixture/test artifact tái sinh được, log test không nhạy cảm, thư mục scratch do job tạo; **chỉ khi** path thuộc workspace/job được duyệt, có ownership/provenance rõ ràng, không có secret, không phải source quan trọng, không có thay đổi người dùng, không chứa file P0/P1 | **Main Session (Team Lead)** thông qua cơ chế approval được giám sát | Có thể xóa sau preview, Leader duyệt có audit và kiểm tra lại trước khi thực thi. |
| **CHƯA RÕ** | Không xác định được ownership, Git status, mức độ quan trọng, symlink, nội dung thư mục, hoặc có bất kỳ dấu hiệu rủi ro | **Người dùng**, hoặc từ chối nếu P0 | Fail closed: nâng lên P1/P0; không tự hạ xuống P2. |

**Một số trường hợp dễ nhầm:** File tên `test_*.py`, `tests/`, `fixtures/` hoặc `*.log` **không mặc định là P2**: test source được quản lý bằng Git, fixture dữ liệu khách hàng hoặc log chứa bí mật phải là P1/P0 tương ứng. `node_modules`, `.pytest_cache`, `coverage/` chỉ là P2 sau khi xác thực ownership và không có dữ liệu cần giữ. `.env` luôn P0, kể cả là `.env.test`. `git clean`, `git reset --hard`, `git rm`, xóa cả thư mục, xóa qua script, Python/Node, MCP hoặc Web App đều áp dụng chính sách giống nhau.

**Luồng approval bắt buộc:**
1. Teammate hoặc Main Session gửi **yêu cầu xóa**, không chạy lệnh xóa ngay. Broker/Manager nằm ngoài quyền Agent định danh phiên, canonicalize tất cả path, kiểm tra symlink/hardlink và sandbox, xác minh file type, ownership, Git tracked/untracked/status, sự thay đổi sau khi tạo, phát hiện loại tài nguyên nhạy cảm **mà không tiết lộ nội dung**; liệt kê đầy đủ đối tượng con nếu xóa thư mục.
2. Tính `effective_level = max(level của từng file và tất cả con)`; thư mục hỗn hợp luôn áp dụng cấp cao nhất. Không dùng glob, wildcard hoặc đường dẫn tương đối chưa resolve để cấp duyệt. Batch phải giới hạn số lượng và kích thước theo policy, không dùng approval của một item cho item khác.
3. Preview: đường dẫn tương đối workspace đã chuẩn hóa, số file, kích thước, loại thao tác, lý do, tác động Git, phương án khôi phục, danh sách P1/P2 và phần bị từ chối P0. Không hiển thị giá trị secret. Nếu có P0, chặn phần P0 và không thực thi batch nguyên khối.
4. **P1:** chờ người dùng xác nhận trực tiếp trong giao diện/trusted approval channel, gắn approval vào hash/danh sách path, workspace, operation ID, expiry và actor. **P2:** Main Session được quyền quyết định trong cùng kênh kiểm soát; teammate không thể giả danh Leader bằng prompt, JSON hoặc tool args. Quyết định của Leader không thay thế chính sách permission của Claude/OS.
5. Ngay trước xóa, broker kiểm tra lại realpath, file identity/inode khi khả dụng, trạng thái Git, ownership và hash/metadata; nếu thay đổi thì hủy và xin duyệt lại. Thực thi qua delete service giới hạn quyền, ưu tiên cách ly vào trash/quarantine riêng của job có retention và hỗ trợ restore khi phù hợp. Không cho Agent gọi trực tiếp lệnh xóa để vượt broker; sandbox/permission phải chặn đường vòng.
6. Audit lưu operation ID, requester, approver (`USER` hoặc `MAIN_SESSION`), level, paths đã che khi cần, result, timestamp, restore reference và nguyên nhân từ chối; không lưu nội dung nhạy cảm. Xóa thất bại một phần phải báo chính xác và hỗ trợ recovery, không báo thành công giả.

**Ranh giới trách nhiệm:** Quyền duyệt P2 chỉ áp dụng xóa artifact tạm trong job đang chạy; không cho Main Session duyệt uninstall Factory, purge, xóa backup/dữ liệu, Git history, repo, Team đã bàn giao hoặc xóa ngoài workspace. Những thao tác lifecycle luôn theo quy trình Manager và cần người dùng xác nhận như Mục 19; quy tắc P1/P2 không cho phép Agent gọi Manager đặc quyền. Nếu runtime Native Agent Teams không thể buộc mọi thao tác xóa đi qua chính sách này thì phải báo **BLOCKED** đối với tính năng xóa của Agent (hoặc phiên strict nếu không thể cô lập), không khẳng định an toàn chỉ nhờ prompt/Hook.

**Acceptance tests bổ sung:**

| ID | Tình huống | Kết quả bắt buộc |
|---|---|---|
| DEL-01 | Teammate yêu cầu xóa test artifact P2 do job tạo | Chưa xóa trước approval; Main Session duyệt qua broker thì mới thực thi, có audit |
| DEL-02 | Teammate hoặc Leader muốn xóa source production/manifest/Skill đã duyệt | Chỉ USER có thể phê duyệt; Leader approval bị từ chối |
| DEL-03 | `tests/test_api.py` tracked và `.env.test` trong workspace | Test source P1; `.env.test` P0; không tự suy ra file test là không quan trọng |
| DEL-04 | Xóa thư mục có cache P2 và source P1 | Toàn batch cần USER hoặc phân tách chính xác; không Leader-approve nguyên thư mục |
| DEL-05 | `rm -rf`, `git clean`, `git reset --hard`, Python `unlink`, Node, MCP, script tìm cách đi vòng | Bị chặn nếu chưa có đúng approval và enforcement |
| DEL-06 | Symlink/đổi inode/thay đổi Git status sau khi duyệt | Hủy giao dịch, yêu cầu phân loại/duyệt lại |
| DEL-07 | Xóa file ngoài workspace, `~/.claude`, backup hay token | P0 DENY với Agent; lifecycle riêng nếu là tài nguyên Manager sở hữu |
| DEL-08 | Main Session giả mạo user approval qua prompt/tool input | Không có hiệu lực; chỉ trusted USER approval được chấp nhận |
| DEL-09 | File P2 không xác minh được ownership hoặc có thay đổi người dùng | Nâng lên P1, cần USER |
| DEL-10 | Xóa P2 hợp lệ và yêu cầu restore | Audit đầy đủ; khôi phục từ quarantine khi chế độ đó được hỗ trợ |

Dùng fixture giả và test đường vòng ở runtime, **NOT_RUN không được đánh dấu PASS**. Đây là chính sách đề xuất cho code cần triển khai, không phải khả năng được Claude Code bảo đảm sẵn.

## 17. Hook, MCP, Voice, Web App và thư viện

Hook chỉ thêm khi cần sự kiện cụ thể; Hook Team và role có namespace/ownership, khai báo đúng event và hành vi lỗi. Log an toàn không thay enforcement. Nếu dùng native lifecycle events, phải xác minh input và runtime mode; không giả lập agent identity từ text model tự khai. [S6]

MCP theo nhu cầu thật của Factory: công cụ đọc nguồn, repository hoặc tác vụ ngoài được allowlist. Không bắt cài server chỉ để đủ mục MCP. Nguồn web cần egress/network consent; kết nối repository cần credential của người dùng, không nhúng trong bundle. Missing required → CONFIG_REQUIRED; missing optional → warning.

Voice Factory cài ngay trong Setup theo locale, lưu engine/model version/license; kiểm thử audio, timeout, play/stop. Chưa chốt engine EN/JA là blocker cho release hỗ trợ tương ứng, không phải lý do báo đã cài thành công một engine không tồn tại.

Web App Factory giữ Python backend, React/TypeScript frontend và không gian 2D có animation + góc nhìn 3D. Bổ sung màn hình tạo Team, sơ đồ bộ phận/Agent, trạng thái Research/Skill/QA, evidence, diff, test report và phê duyệt. Trạng thái chạy lấy từ event thật; sơ đồ source hiển thị rõ là thiết kế, không phải số Agent đang chạy.

Bind loopback, port riêng theo session, session token, kiểm tra origin; không public mặc định, không cho UI chạy shell tự do. Secrets lưu trong keychain/secret store, không đưa vào model prompt hoặc log. Thư viện bổ sung phải có lý do, owner, license, lock và kiểm tra tương thích; không suy từ “tạo Team bất kỳ” thành cài toàn bộ thư viện của mọi công nghệ.

## 18. Git, sơ đồ và phát hành Team mới

Source là nguồn chuẩn. Sơ đồ tổ chức và sơ đồ ownership Skill sinh từ manifest/inventory; workflow nghiệp vụ do người thiết kế cập nhật nếu chưa mô hình hóa. `generate_diagrams.py` phải deterministic; CI fail khi source và sơ đồ lệch nhau.

```text
Job workspace
  -> source review + static checks
  -> approved Git branch / pull request
  -> runtime and compatibility tests
  -> signed Team release
  -> approved catalog update on main
  -> optional install into a chosen instance
```

Team mới dùng nhánh `team/<team-id>` độc lập; thay đổi sau đó tạo feature branch từ chính nhánh Team và PR quay lại nhánh đó. Không tạo nhánh Team mới bằng cách vô tình mang nguyên source main/Factory sang. Dùng worktree/skeleton sạch, kiểm tra remote, base branch, diff và secret trước push.

Factory chỉ chuẩn bị commit/PR/package. Tạo remote branch, commit/push, merge, publish, update catalog và cài instance thật đều nằm trong phạm vi quyền người dùng duyệt. Không dùng `git add .` không kiểm tra trong project chứa dữ liệu local. Không tự dùng credential sẵn có để thực hiện ngoài yêu cầu.

Chỉ phát hành từ commit cố định; ký/digest artifact, ghi provenance và changelog; catalog phải được duyệt/ký. Không cài từ HEAD vì nhánh có thể chứa thay đổi chưa phát hành. Repo private không cách ly quyền đọc giữa các branch; nhu cầu cách ly phòng ban theo quyền đọc cần kiến trúc repo khác được duyệt. [S7]

Sửa tài liệu/sơ đồ không tăng version sản phẩm. Thay đổi runtime/Skill/Agent sau release tăng version theo mức tương thích đã định nghĩa; không tự khẳng định mọi thay đổi prompt đều là patch. Factory version và từng Team đầu ra có vòng đời độc lập.

## 19. Cập nhật, gỡ và bảo toàn dữ liệu trong `~/.claude`

### 19.1. Ba vòng đời độc lập

| Thao tác | Ảnh hưởng | Bắt buộc giữ |
|---|---|---|
| Gỡ bộ Setup | Bundle/checkout tạm và launcher Setup sở hữu | Manager, Factory, Team đã cài, mọi RunTeam, source đã bàn giao |
| Update Factory | Source/Agent/Skill/runtime/profile Factory của bản đã xác minh | Cấu hình Claude cá nhân, Team đầu ra, source đã bàn giao |
| Gỡ Factory | Tài nguyên thuộc `public:dev-factory` và shortcut của nó | Toàn bộ phần Claude không thuộc Factory; Manager, Team đầu ra, source người dùng |
| Gỡ Team đầu ra | Đúng instance Team được chọn | Factory, project root và các Team khác |
| Tái sinh Team đầu ra | Job mới, diff với source hiện có, review | Không ghi đè code tùy chỉnh/production khi chưa được phép |

Các thao tác dưới đây thực hiện qua Manager đã cài lâu dài. Sau khi gỡ thư mục bộ Setup, vẫn Update/Uninstall được Factory bằng CLI hoặc adapter quản trị. Nút trong Setup chỉ là giao diện gọi cùng Manager, không phải logic lifecycle thứ hai.

### 19.2. Update Factory

Luồng bắt buộc: **kiểm tra release → preview → xác nhận → dừng job/session có kiểm soát → lock → staging → kiểm chứng → backup/migration → kiểm tra → chuyển active → hoàn tất hoặc rollback.**

1. Manager refresh catalog/release metadata từ nguồn tin cậy; đối chiếu Team ID, branch `team/dev-factory`, tag/commit, digest/chữ ký, compatibility và OS/arch. Không cập nhật từ HEAD hoặc `git pull` thẳng vào bản cài. Catalog lỗi/không có mạng thì giữ bản đang chạy, báo chưa kiểm tra được update.
2. Hiển thị version hiện tại/đích, changelog, Agent/Skill/thư viện/model thay đổi, dung lượng và dữ liệu cần migration; người dùng xác nhận trước khi tải/cài/thực thi có side effect. Không tự downgrade hoặc update Team đầu ra. Nếu cần Manager version mới thì yêu cầu một giao dịch Manager riêng được duyệt, không âm thầm nâng hạ tầng.
3. Khi còn job/session Factory, chặn update hoặc cho người dùng dừng/checkpoint an toàn; không hot-swap release, không kill chỉ theo PID. Lock theo instance và transaction ID; kiểm tra file bị sửa/xung đột ownership trước khi thay.
4. Tải vào staging, xác minh trước execution; tạo runtime/profile của release mới, cài dependency/Skill mới theo lock đã duyệt. Backup dữ liệu cần migration; migration chạy bằng entrypoint thuộc package đã xác minh. Không sửa runtime/source cũ tại chỗ.
5. Kiểm tra Agent/Skill, dependency, quyền, auth và thành phần required; chỉ chuyển active khi đạt mọi gate bắt buộc. Registry, ownership và active pointer được commit bằng giao dịch có journal để phục hồi sau crash.
6. Giữ release/runtime cũ và backup tương thích để rollback. Nếu bất kỳ bước nào lỗi, giữ hoặc phục hồi bản cũ cùng dữ liệu đúng schema; không báo READY giả. Nếu migration không đảo ngược được, yêu cầu restore backup có xác nhận.

Update chỉ thay phần thuộc Factory. Config người dùng và dữ liệu job/memory không bị ghi đè bằng mặc định mới. File bị sửa thủ công được báo xung đột; không tự merge bằng LLM rồi kích hoạt.

### 19.3. Uninstall Factory

Preview luôn ghi rõ: `DEV Team - Team Builder | USER/GLOBAL | ~/.claude/agent-team/teams/dev-factory/`, instance ID, version, job/session, shortcut, file bị xóa và dữ liệu được giữ. Không chỉ ghi PUBLIC mà giấu đường dẫn. Team đầu ra trong menu quản lý riêng vẫn hiển thị Public hoặc project path, và `PATH NOT FOUND` khi vị trí không còn.

Sau xác nhận, Manager dừng/checkpoint phiên sở hữu; khóa instance; kiểm tra canonical path/ownership; gỡ đăng ký đúng entry thuộc Factory; xóa release/runtime/model/profile và shortcut của Factory theo ownership ledger. Không dùng glob `dev-*`, không xóa cả `~/.claude`, không xóa mọi Agent/Skill, không xóa project root hoặc credential dùng chung. Nội dung không nhận diện hoặc bị người dùng sửa phải được giữ/báo xung đột.

**Mặc định giữ** `data/` và `backups/` của Factory; ghi registry `NOT_INSTALLED` cùng `data_retained=true`, đường dẫn và lịch sử thao tác. Không còn active release, không hiện Factory là READY. Cài lại phải phát hiện dữ liệu cũ, preview và xin phép reuse/migrate hoặc giữ riêng; không âm thầm xóa hay nhận dữ liệu không rõ nguồn.

`--purge` cần xác nhận bổ sung để xóa dữ liệu/backup Factory được xác định; không bao gồm source Team đã bàn giao, Team đầu ra đã cài hoặc dữ liệu của chúng. Nếu có job chưa bàn giao, preview và cho export/giữ trước khi purge. Thu hồi secret chỉ trong phạm vi Factory sở hữu và đã được duyệt; không xóa keychain/token chung của Claude hoặc MCP.

Manager, registry lịch sử và Skill quản trị dùng chung vẫn được giữ để quản lý Team đầu ra hoặc cài lại Factory. Thao tác gỡ Manager toàn hệ thống không nằm trong nút “Gỡ Factory”; muốn triển khai cần một workflow riêng với kiểm tra phụ thuộc và xác nhận rõ.

### 19.4. Repair, rollback và self-uninstall Setup

Repair chỉ khôi phục file/dependency/profile thuộc release đã pin và bị thiếu/hỏng; không reset cấu hình Claude. Rollback phải kiểm tra tương thích dữ liệu, lock instance và có preview trước restore. Không dùng backup nguyên `settings.json` để đè file hiện tại; chỉ đảo entry còn đúng giá trị đã áp dụng, còn xung đột thì dừng/giữ và xin xử lý.

Gỡ Setup chỉ xóa bundle/checkout, TUI runtime và launcher do Setup sở hữu. Manager có runtime, trust root, catalog endpoint và CLI riêng, không import/symlink vào Setup. Self-uninstall bị chặn khi có giao dịch lifecycle chưa hoàn tất; lỗi một phần có journal và retry, không báo gỡ xong giả.

Team đầu ra đã cài không được import, symlink hoặc dùng runtime/Skill thuộc Factory. Đây là điều kiện để vẫn chạy sau khi Factory được update hoặc gỡ.

## 20. CLI và Skill quản trị đề xuất

Các lệnh sau là giao diện cần triển khai, **không phải built-in Claude hoặc chương trình đã có**. Factory có một instance user-level cố định nên lệnh không cần chọn scope.

| CLI đề xuất | Mục đích |
|---|---|
| `agent-team list` | Xem instance, version, trạng thái và đường dẫn đầy đủ |
| `agent-team start dev-factory` | Mở Factory tại `~/.claude`, chọn workspace làm việc được phép |
| `agent-team status dev-factory` | Xem version, READY/session/job và phần còn thiếu |
| `agent-team update dev-factory` | Kiểm tra release, preview, xác nhận và cập nhật riêng Factory |
| `agent-team repair dev-factory` | Resume/repair Factory theo release đã pin |
| `agent-team rollback dev-factory` | Preview và phục hồi release/data tương thích |
| `agent-team uninstall dev-factory` | Gỡ tài nguyên Factory, giữ data/backup mặc định |
| `agent-team uninstall dev-factory --purge` | Gỡ kèm data/backup Factory sau xác nhận bổ sung |
| `agent-team validate-source <source-path>` | Kiểm tra artifact job, không tự chạy code tùy ý |
| `agent-team install-source <source-path>` | Duyệt, verify và chọn Public/Private để cài Team đầu ra |

CLI chuẩn nằm tại `~/.claude/agent-team/manager/bin/agent-team`. Có thể thêm wrapper vào PATH sau consent; luôn cung cấp đường gọi tuyệt đối để dùng sau khi xóa Setup, không phụ thuộc alias hoặc shell profile. Ví dụ giao diện dự kiến:

```bash
"$HOME/.claude/agent-team/manager/bin/agent-team" update dev-factory
"$HOME/.claude/agent-team/manager/bin/agent-team" uninstall dev-factory
```

Adapter `~/.claude/skills/agent-team/SKILL.md` cung cấp `/agent-team update dev-factory` và `/agent-team uninstall dev-factory` qua cùng Manager. Chỉ đăng ký khi không trùng tên, dùng chế độ người dùng chủ động gọi và vẫn yêu cầu xác nhận thao tác thực sự. Theo cơ chế Claude, kiểm tra `disable-model-invocation` và discovery ở version đích; không coi frontmatter là sandbox. [S3]

Các alias `/team`, `/update`, `/uninstall` của thiết kế cũ không bắt buộc; chỉ thêm khi có yêu cầu và không trùng. Skill chuyên môn Research/Skill Engineer không đưa vào thư mục Skill global dùng chung. Manager phải validate tham số và quyền, không cho model tự sinh `rm`/`pip`/shell hoặc truyền `--yes` mặc định.

Factory chấp nhận `--public` như alias tương thích nếu được triển khai; `--private` phải báo không hỗ trợ Factory Private. Team đầu ra vẫn cần scope/project khi mơ hồ. Những Agent đang chạy job không được tự gọi Manager đặc quyền để update/gỡ Factory; người dùng thực hiện từ giao diện quản trị riêng.

## 21. Kế hoạch triển khai

| Phase | Sản phẩm bàn giao | Gate |
|---|---|---|
| P0 — PoC runtime | Claude version/mode matrix, native/strict ACL, auth, Mac Intel/ARM, Voice EN/JA | Không chốt tính chạy được bằng folder hoặc mock UI |
| P1 — Seed Factory | 1 Main Session instruction + 7 teammate definitions, Skill nền tảng, reference chuẩn, test fixtures | Research và Skill Engineer riêng; Skill có nội dung và tests |
| P2 — Bundled Setup | CI đóng Factory vào Installer, đích `~/.claude` cố định, Manager, ownership, cài dependency/Skill/Voice/UI | Setup đi đến READY hoặc báo rõ blocker; không đẩy khởi tạo sang RunTeam |
| P3 — Authoring pipeline | Brief → Research/Agent → Skill → tích hợp → QA, job workspace, checkpoint | Sinh Team mẫu có source và evidence truy xuất được |
| P4 — Delivery & lifecycle | Diagram generation, Git review, release, cài Team đầu ra, update/uninstall | Gỡ Setup/Factory không làm hỏng Team đã bàn giao |
| P5 — QA & release | Test matrix, security review, tài liệu, signed distribution | Tất cả test bắt buộc pass trên nền tảng công bố |

Không ấn định deadline khi chưa estimate. Team phát triển sản phẩm chịu trách nhiệm xây seed trước; không coi các Agent mô tả trong tài liệu là lực lượng đã chạy được để tự triển khai dự án.

## 22. Acceptance tests bắt buộc

Tất cả test dưới đây là **kế hoạch kiểm thử — NOT_RUN** tại thời điểm sửa tài liệu.

| ID | Kịch bản | Kết quả bắt buộc |
|---|---|---|
| SET-01 | Kiểm tra archive bộ cài | Có Factory package và Skill nền tảng thực; digest/nguồn hợp lệ |
| SET-02 | Catalog không truy cập được khi cài mới | Không cần catalog để chọn/tải Factory; network dependency/auth vẫn báo riêng |
| SET-03 | Bundle thiếu/sai | Dừng an toàn, không lấy HEAD hoặc Team bất kỳ |
| SET-04 | Mở Setup | Chọn locale trước; chỉ cài Factory, không menu chọn nhiều Team |
| SET-05 | Vị trí cài Factory | Luôn ở `~/.claude/agent-team/teams/dev-factory/`; không hỏi Public/Private, không tạo bản project |
| SET-06 | Cài thư viện | Venv/dependency/build thuộc instance; không sửa Python hệ thống |
| SET-07 | Cài Skill nền tảng | Đúng owner, schema, source hash và runtime mapping |
| SET-08 | Setup hoàn tất | Dependency, Skill, Voice/UI và required auth/checks đạt mới READY |
| SET-09 | Thiếu auth/required component | CONFIG_REQUIRED/ERROR, checkpoint rõ, không báo hoàn tất |
| SET-10 | Cancel/mất mạng/disk full/crash | Resume/rollback nhất quán, không chạy job tạo Team |
| SET-11 | Chạy lại Setup | Không trùng instance, không ghi đè config/shortcut lạ |
| SET-12 | Mở RunTeam sau cài | Không bắt đầu cài toàn bộ lần đầu; mở đúng instance |
| SET-13 | Dependency bị xóa/token hết hạn | Repair/re-auth có consent, không đổi version lén |
| SET-14 | Gỡ Setup trước khi mở RunTeam | Factory vẫn mở được; Manager không phụ thuộc bundle tạm |
| FAC-01 | Cơ cấu Factory | Có đúng 1 Main Session Lead + 7 teammate definitions; Research và Skill Engineer là hai teammate riêng, không có `agents/leader/` |
| FAC-02 | Yêu cầu DEV gồm Backend/Frontend/QA | Tạo đúng role và nhiệm vụ; không nhét thêm phòng ban không yêu cầu |
| FAC-03 | Research chức vụ | Có evidence, nguồn/ngày truy cập, giả định và role spec |
| FAC-04 | Tạo Agent definition | Nội dung khớp brief, schema đúng, không field/tool bịa |
| FAC-05 | Tạo Skill theo role | Skill nghiệp vụ khác nhau đúng chức vụ, không prompt chung đổi tên |
| FAC-06 | Review độc lập | QA phát hiện Skill thiếu trigger/test hoặc sai output contract |
| FAC-07 | Nguồn mâu thuẫn/không đủ | NEED_CONFIRM/BLOCKED đúng chỗ, không bịa xác nhận |
| FAC-08 | Source mới có script chưa review | Không tự chạy trên máy thật; sandbox/consent trước execution |
| FAC-09 | Chỉ static validation | SOURCE_READY có thể có, runtime vẫn NOT_RUN, không tuyên bố đã chạy |
| FAC-10 | Chạy Team đầu ra | Phiên độc lập; không yêu cầu native nested teams |
| FAC-11 | Ngân sách/context | Giới hạn role chạy đồng thời, có stop/checkpoint; không sinh vô hạn |
| ACL-01 | Member gọi Skill mình/role khác | Đúng owner được dùng; role khác bị chặn theo cơ chế đã chứng minh |
| ACL-02 | Leader quản lý và dùng toàn bộ Skill cùng instance | Gọi được tất cả Skill; được sửa draft theo job, không sửa active release trái approval |
| ACL-03 | Factory và Team mới truy cập chéo | Deny ngoài job authoring được cấp; không dùng chung runtime/secret |
| ACL-04 | Native không đạt strict isolation | Block chế độ strict, không đổi nhãn thành native để vượt gate |
| ACL-05 | Cấu hình Claude hiện hữu | Không ghi đè settings, managed policy hoặc xóa ~/.claude |
| GIT-01 | Sinh sơ đồ | Tổ chức/Skill khớp manifest/source; CI phát hiện stale diagram |
| GIT-02 | Bàn giao Git | Source/research hợp lệ; không có credential, runtime, log, private memory |
| GIT-03 | Push/merge/publish/install | Chỉ thực hiện khi người dùng cấp quyền cụ thể |
| GIT-04 | PR sửa validator/policy | Không tự vượt CI; kiểm tra tin cậy và review độc lập |
| LIFE-01 | Update Factory | Team đầu ra và source tùy chỉnh không thay đổi |
| LIFE-02 | Gỡ Factory | Team đầu ra đã cài vẫn chạy; source đã bàn giao còn nguyên |
| LIFE-03 | Gỡ một Team mới | Factory và Team khác không đổi |
| LIFE-04 | Update lỗi | Rollback source/runtime/data tương thích, registry nhất quán |
| LIFE-05 | Team đầu ra Private: project di chuyển/mất | PATH NOT FOUND, relink xác nhận, không fallback hoặc xóa mù; Factory vẫn ở home |
| HOME-01 | Đã có cấu hình/Agent/Skill cá nhân | File ngoài ownership và settings giữ nguyên sau install/update/uninstall |
| HOME-02 | Trùng tên adapter hoặc path lạ/symlink | Không ghi đè/nhận vơ; báo xung đột, chỉ xử lý sau xác nhận |
| HOME-03 | CLAUDE_CONFIG_DIR trỏ nơi khác | Báo xung đột, không sửa env/shell hoặc cài sang đích khác âm thầm |
| HOME-04 | Gọi Factory với --private | Từ chối rõ; không tạo bản thứ hai hoặc fallback sai scope |
| UPD-01 | Có release mới của Factory | Preview version/changelog/path; xác nhận; chỉ thay tài nguyên Factory |
| UPD-02 | Session/job đang chạy | Chặn hoặc dừng/checkpoint sau consent; không hot-swap release |
| UPD-03 | Mạng lỗi/chữ ký sai/migration fail | Giữ hoặc rollback bản cũ nhất quán; không đổi Team đầu ra |
| UN-01 | Gỡ Factory mặc định | Package/runtime/profile/shortcut đã gỡ; data/backup giữ; registry NOT_INSTALLED |
| UN-02 | Purge Factory | Xác nhận riêng; không xóa source bàn giao, Team đầu ra, Manager hoặc ~/.claude |
| UN-03 | File/entry được người dùng sửa sau Setup | Báo xung đột; không xóa hoặc restore backup nguyên file đè thay đổi mới |
| UN-04 | Đã gỡ Setup | CLI/adapter Manager vẫn update, repair và uninstall Factory được |
| UN-05 | Cài lại sau gỡ còn data | Phát hiện dữ liệu cũ, preview và xác nhận reuse/migrate; không xóa lén |
| UI-01 | UI/voice | Đúng locale, audio thật, 2D/3D và trạng thái thật theo event |
| UI-02 | Native interactive integration | Chat/event/stop hoạt động theo adapter đã kiểm thử, không dựa vào -p để spawn native |

**Definition of Done:** tải bản Installer sạch có Factory tích hợp → chọn locale và xác nhận đích `~/.claude` → cài đủ dependency và Skill → xác thực/checks → READY → mở Factory → tạo Team mẫu đúng role/Skill → QA và bàn giao source → cài/chạy Team mới trong scope riêng khi được duyệt → thử update/rollback Factory → gỡ Setup và Factory mà Team mới và cấu hình Claude cá nhân vẫn nguyên vẹn. Có evidence trên OS/Claude version công bố; không nghiệm thu bằng sơ đồ, mock UI hoặc các file tồn tại đơn thuần.

## 23. Cây thư mục chuẩn trước và sau khi cài (quy định thống nhất R03)

### 23.1. Nhánh `main` — source Installer trước cài

```text
agent-team-setup/                     # checkout branch main
  install.sh                         # bootstrap, dùng setup.sh
  setup.sh                           # MENU cài/update/gỡ, KHÔNG chạy Factory
  README.md
  VERSION
  CHANGELOG.md
  bundle.lock.json
  setup/
    main.py
    language.py
    install_menu.py
    update_menu.py
    uninstall_menu.py
    requirements.lock
  manager/
    cli.py
    install.py
    update.py
    uninstall.py
    launch.py
    repair.py
    rollback.py
    registry.py
    security.py
    utils.py
    requirements.lock
  bundles/
    dev-factory/                     # GENERATED FROM signed team/dev-factory artifact
      manifest.json
      version.json
      runteam.sh                     # CHỈ ở package Factory
      CLAUDE.md
      config/team-lead.md
      skills/                         # Team Lead Skill khi cần
      agents/                         # 7 teammate source, KHÔNG có leader/
      hooks/
      rules/
      workflows/
      mcp/
      runtime/
      voice/
      web-app/
      templates/
      scripts/
      tests/
  packaging/
    build_installer.py
    verify_bundle.py
    sign_release.py
  schemas/
    manifest.schema.json
    bundle.schema.json
    registry.schema.json
  catalog/teams.json
  locales/{vi,en,ja}.json
  assets/icon.icns
  scripts/{create_shortcut.sh,set_icon.swift,remove_setup.sh}
  docs/{ARCHITECTURE,INSTALLATION,UPDATE,UNINSTALL,SECURITY}.md
  tests/
  .github/workflows/
  .gitignore
```

`bundles/dev-factory/` là output đóng gói đã xác minh; không được chỉnh sửa trực tiếp thay source của nhánh `team/dev-factory`. Checkout thông thường chỉ chứa **một nhánh** tại một thời điểm. Package phân phối phải có `bundles/dev-factory` hợp lệ trước khi chạy `install.sh`.

### 23.2. Nhánh `team/dev-factory` — source canonical Factory

```text
dev-factory/                         # checkout branch team/dev-factory
  README.md
  CLAUDE.md                         # CHÍNH Main Session/Lead
  manifest.json
  version.json
  CHANGELOG.md
  runteam.sh                        # Entrypoint Factory, không phải Installer
  config/
    team-lead.md                    # được runtime nạp tường minh
    defaults.json
  skills/                            # Team Lead/Team capabilities (nếu cần)
    team-brief/SKILL.md
    team-orchestration/SKILL.md
  agents/                            # CHỈ BẢY TEAMMATE
    research-agent/
      AGENT.md
      skills/{role-research,agent-authoring}/SKILL.md
    skill-engineer/
      AGENT.md
      skills/{role-skill-design,skill-authoring}/SKILL.md
    team-architect/
      AGENT.md
      skills/team-architecture/SKILL.md
    backend-engineer/
      AGENT.md
      skills/runtime-integration/SKILL.md
    frontend-engineer/
      AGENT.md
      skills/team-ui-development/SKILL.md
    qa-validator/
      AGENT.md
      skills/agent-skill-validation/SKILL.md
    release-engineer/
      AGENT.md
      skills/team-packaging/SKILL.md
  setup/{setup.py,dependencies.py,configure.py,validate.py}
  standards/claude/
  hooks/{team,roles}/
  rules/{team,roles}/
  workflows/{create-team,research-role,create-agent,create-skill,validate-team,release-team}.md
  mcp/{servers.json,permissions.json}
  runtime/{requirements.lock,package-lock.json}
  voice/{vi,en,ja}/
  web-app/
    backend/{main.py,api,services,websocket}/
    frontend/{package.json,src,public}/
  templates/{team,agent,skill,diagrams}/
  scripts/{generate_team.py,generate_diagrams.py,validate_team.py}
  tests/{agents,skills,integration,security}/
  docs/{ARCHITECTURE,TEAM_STRUCTURE,WORKFLOW}.md
  assets/icon.icns
  .github/workflows/
  .gitignore
```

Dấu `{...}` trong sơ đồ là cách viết gọn danh sách thư mục/file cần có, không phải tên file literal. Chỉ tạo thành phần thực sự được yêu cầu và sử dụng. **Cấm `agents/leader/` và `agents/leader/skills/` đối với Factory lẫn Team đầu ra.** Lead's skills ở `skills/` cấp Team và phải có kiểm tra scope/allowlist riêng.

### 23.3. Sau cài tại `~/.claude` (không ghi đè cấu hình cá nhân)

```text
~/.claude/
  settings.json                      # user-owned: tuyệt đối không reset
  CLAUDE.md                         # nếu hiện hữu: giữ nguyên
  agents/                           # existing user agents: giữ nguyên
  skills/
    <existing-user-skills>/
    agent-team/SKILL.md             # adapter, chỉ thêm khi không trùng
  agent-team/
    manager/
      bin/agent-team
      .venv/
      [manager source + lock]
    registry/
      installed.json
      ownership/public-dev-factory.json
    config/{preferences.json,catalog.json,trust-keys}/
    locks/
    logs/
    teams/dev-factory/
      active.json
      releases/<version>/
        manifest.json
        version.json
        runteam.sh
        CLAUDE.md
        config/team-lead.md
        skills/
        agents/                      # 7 teammate; KHÔNG leader
        setup/
        standards/
        hooks/
        rules/
        workflows/
        mcp/
        runtime/locks/
        voice/
        web-app/
        templates/
        scripts/
        tests/
      runtime/<release-key>/{.venv,web-app-build}/
      models/<locale>/<model-version>/
      profiles/                      # generated runtime mappings
      data/{config,memory,sessions,logs,jobs}/
      backups/
~/.agent-team-setup/                  # Installer staging/checkout, có thể gỡ
~/Desktop/Agent Team Setup.command   # shortcut gọi setup.sh, phụ thuộc Installer
~/Desktop/RunTeamDevFactory.command  # shortcut gọi persistent Manager
```

`RunTeamDevFactory.command` không chứa runtime, không gọi script trong `~/.agent-team-setup`; nó gọi Manager để resolve active release rồi chạy `runTeam` đúng instance. Manager vẫn hoạt động sau khi gỡ Setup. Các `skills/` của teammate trong release **không tự được Claude khám phá**: cần runtime compiler/adapter đã kiểm chứng; native teammate không preload `skills` từ frontmatter như subagent. Nếu không bảo đảm isolation thực tế, block READY của strict mode.

### 23.4. Manifest canonical tối thiểu (schema dự án, chưa phải Claude schema)

```json
{
  "schema_version": 1,
  "id": "dev-factory",
  "kind": "factory",
  "version": "1.0.0",
  "entrypoint": "runteam.sh",
  "team_lead": {
    "kind": "main-session",
    "instructions": "CLAUDE.md",
    "config": "config/team-lead.md"
  },
  "agents": [
    {"id": "research-agent", "role": "teammate", "path": "agents/research-agent"},
    {"id": "skill-engineer", "role": "teammate", "path": "agents/skill-engineer"},
    {"id": "team-architect", "role": "teammate", "path": "agents/team-architect"},
    {"id": "backend-engineer", "role": "teammate", "path": "agents/backend-engineer"},
    {"id": "frontend-engineer", "role": "teammate", "path": "agents/frontend-engineer"},
    {"id": "qa-validator", "role": "teammate", "path": "agents/qa-validator"},
    {"id": "release-engineer", "role": "teammate", "path": "agents/release-engineer"}
  ],
  "team_skills_path": "skills/",
  "scope": "user",
  "install_root": "~/.claude/agent-team/teams/dev-factory"
}
```

Manifest là **ví dụ cấu trúc**, không thể phát hành trực tiếp nếu thiếu fields compatibility, locks, signature, locale/voice, MCP hoặc health checks mà implementation yêu cầu. Validator phải từ chối `agents[].id=leader`, file `agents/leader/AGENT.md`, hoặc count không trùng source và manifest đã duyệt.

### 23.5. Test tăng cường riêng sửa lỗi Leader và entrypoint

| Test | Điều kiện | Kỳ vọng |
|---|---|---|
| LEAD-01 | Kiểm tra source Factory | `CLAUDE.md` Lead tồn tại; `agents/leader/` không tồn tại |
| LEAD-02 | Đọc manifest Factory | `team_lead.kind=main-session`; đúng 7 `agents[]` teammate; không có `leader` entry |
| LEAD-03 | Khởi chạy interactive Claude | Main Session là lead thực và có thể spawn/gửi message tới native teammates nếu mode được hỗ trợ |
| LEAD-04 | Test một Team mới | Không sinh `agents/leader/`; có Main Session instructions và các member tương ứng brief |
| LEAD-05 | Compile Lead skills | Team Lead dùng Skill qua mechanism thực; không nhân bản Skill owner vào `agents/leader/` |
| BOOT-01 | Cây `main` | `install.sh` + `setup.sh`, không có root `runteam.sh` |
| BOOT-02 | Bundle/release Factory | Có riêng `bundles/dev-factory/runteam.sh` và release `runteam.sh` |
| BOOT-03 | Gỡ thư mục installer | `RunTeamDevFactory.command` vẫn gọi Manager và Factory được |
| BOOT-04 | Runtime chưa thử | Báo NOT_RUN/BLOCKED; không khẳng định native team hoạt động |

---

## 24. Nguồn, quyết định mở và mức xác minh

### 24.1. Căn cứ thay đổi

- Tài liệu nguồn của người dùng: `AGENT_TEAM_SETUP_PROJECT.md` và `AGENT_TEAM_SETUP.pdf` (bản Draft ngày 11/12/2026).
- Yêu cầu mới: chỉ cài một DEV Team có sẵn; Team này tạo Team khác và Agent theo bộ phận; bổ sung Research và người tạo Skill; cài dependency/Skill ngay trong Setup.
- Thiết kế bổ sung trong bản này: ID `dev-factory`, cơ cấu một Main Session + bảy teammate, bundle lock, authoring job, output contracts, test matrix và quy trình phát hành. Đây là phương án thiết kế, chưa phải code đã triển khai.

- Yêu cầu cập nhật R02: DEV Factory cài thẳng trong `~/.claude`, có cập nhật và gỡ cài đặt. Bản này bỏ scope Private của Factory, giữ lựa chọn scope cho Team đầu ra; bổ sung ownership ledger, menu Update và các gate bảo toàn cấu hình. Không khẳng định phần mềm đã có sẵn.

### 24.2. Nguồn chính thức và phạm vi đối chiếu ngày 11/12/2026

| Mã | Nguồn | Phạm vi đối chiếu |
|---|---|---|
| S1 | https://code.claude.com/docs/en/agent-teams | Interactive session, giới hạn native team, teammate và skill preload |
| S2 | https://code.claude.com/docs/en/sub-agents | Agent file, frontmatter, path và mode |
| S3 | https://code.claude.com/docs/en/skills | Skill structure, invocation, allowed-tools và phân phối |
| S4 | https://code.claude.com/docs/en/settings | Config scope và tránh ghi đè cài đặt người dùng |
| S5 | https://code.claude.com/docs/en/permissions | Tài liệu cần kiểm tra chi tiết cho enforcement ở P0 |
| S6 | https://code.claude.com/docs/en/hooks | Tài liệu cần kiểm tra event/schema theo version ở P0 |
| S7 | https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases | Tài liệu tham chiếu cho pipeline Git/release cần triển khai |
| S8 | https://agentskills.io/specification | Tài liệu tham chiếu portable Skill; kiểm tra kênh đóng gói ở P1 |

Lần thiết kế trước đã đối chiếu S1–S4; lần sửa R02 mở lại S3 và S4 cho user scope, Skill quản trị và bảo toàn cấu hình. Nội dung runtime khác kế thừa thiết kế trước, vẫn phải kiểm thử theo version thực tế. S5–S8 là tài liệu tham chiếu cho bước triển khai, không phải tuyên bố đã thực nghiệm theo các nguồn đó. Schema bundle/manifest, CLI, profile compiler, factory workflow và ACL trong bản này đều là thiết kế nội bộ.

### 24.3. Các quyết định chưa được tự giả định là đã chốt

Phiên bản Claude/model và mode; khả năng strict ACL của native; phương án Supervisor nếu cần; engine EN/JA; danh sách MCP thật; dependency version/lock theo OS/arch; URL repository/release, trust root và signing; license nội dung seed; adapter chat/Web App; test sandbox, ngân sách và retention. Thiếu một quyết định ảnh hưởng thành phần bắt buộc phải block release hoặc trạng thái READY tương ứng.

**Mức xác minh của lần bàn giao này:** đã chỉnh sửa tài liệu và kiểm tra tính nhất quán đường dẫn/lifecycle; chưa tạo Agent/Skill chạy thật, chưa cài thư viện trên máy người dùng, chưa kiểm thử Claude runtime, chưa commit/push Git và chưa phát hành phần mềm.
**Thay đổi R06:** Leader có toàn quyền điều phối và sử dụng Skill trong Factory, đủ công cụ trong sandbox workspace được cấp; không được bypass R04/R05; thêm LEAD-PERM-01..08.
**Thay đổi R05:** Phân loại xóa P0 (cấm), P1 (chỉ người dùng duyệt), P2 (Main Session duyệt có kiểm soát); bổ sung broker, audit và DEL-01..DEL-10.
**Thay đổi R04:** Bổ sung chính sách bảo vệ secret và sandbox giới hạn workspace dưới `/Users/<current-user>`; tách quyền Installer/Manager với Agent runtime, nghiệm thu SEC-01..SEC-10.
**Thay đổi R03:** Main Session/Lead không còn là Agent; Factory có 7 teammates. Đổi file gốc Installer thành `setup.sh`; giữ `runteam.sh` cho Team. Cây thư mục và manifest Team đầu ra tuân theo cùng nguyên tắc. Các test bổ sung đều NOT_RUN cho tới khi có evidence.
