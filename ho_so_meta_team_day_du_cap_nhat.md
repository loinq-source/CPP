# HỒ SƠ ĐỀ XUẤT XÂY DỰNG META-TEAM

Cập nhật đối chiếu MetaTeam.zip ngày 22/12/2026. Mục 1–10 là yêu cầu đề xuất; mục 11–13 ghi nhận hiện trạng, sai lệch và kiểm thử cần thực hiện. Không xác nhận đã chạy thực tế.

## 1. Mục tiêu

Xây dựng Meta-Team chạy trực tiếp trên Claude Code, không cần website riêng, có khả năng đánh giá Agent, Team và cấu hình; xác định nguyên nhân, đề xuất cải thiện và tự bổ sung chuyên gia khi thiếu chuyên môn.

## 2. Các phương án đề xuất

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| PA1 – Chuyên gia cố định | Có sẵn chuyên môn, dễ quản lý | Khó mở rộng, có thể dư thừa |
| PA2 – Chuyên gia linh hoạt | Tự bổ sung theo nhu cầu, cập nhật và tái sử dụng | Tốn thời gian khi thiếu chuyên gia; quản lý phiên bản và lựa chọn phức tạp hơn; phụ thuộc năng lực Specialist Builder |
| PA3 – Một chuyên gia chấm tất cả | Ít thành viên chuyên môn, dễ quản lý | Khó bảo đảm chuyên môn sâu ở mọi lĩnh vực, dễ quá tải và thiếu chính xác |

**Ưu tiên PA2:** Kết hợp thành viên cốt lõi với chuyên gia linh hoạt để đánh giá nhiều lĩnh vực mà không phải xây dựng sẵn mọi chuyên gia.

Cả PA1 và PA2 đều cần kiểm soát chất lượng và có thể cập nhật chuyên gia. Điểm khác biệt của PA2 là tự mở rộng theo nhu cầu thực tế.

## 3. Cơ cấu tổ chức

```text
META-TEAM LEADER              # Điều hành và kiểm soát Team
├── Data Analyst              # Phân tích dữ liệu đầu vào
├── Specialist Builder        # Xây dựng, cập nhật chuyên gia
├── Agent Evaluator           # Chấm điểm từng Agent
├── Team Evaluator            # Chấm điểm toàn Team
├── Configuration Evaluator   # Đánh giá cấu hình
├── Optimization Planner      # Tìm nguyên nhân, đề xuất cải thiện
├── Evidence Reviewer         # Kiểm chứng kết quả
└── Report Writer             # Viết báo cáo

SPECIALIST AGENTS             # Chuyên gia độc lập, bổ sung theo nhu cầu
├── Backend Specialist        # Chuyên môn Backend
├── Frontend Specialist       # Chuyên môn Frontend
├── QA Specialist             # Chuyên môn kiểm thử
└── ...                       # Các chuyên môn khác
```

Gồm 9 vai trò cốt lõi: 1 Leader là phiên Claude Code chính và 8 Agent chuyên trách. Specialist không tính vào số lượng này.

## 4. Cơ chế quản lý chuyên gia

### 4.1. Tự nghiên cứu và tạo chuyên gia khi thiếu

```text
Data Analyst xác định từng lĩnh vực và phạm vi cần đánh giá
                         ↓
Specialist Builder kiểm tra danh mục chuyên gia
              ┌──────────┴──────────┐
          Có phù hợp             Chưa có / lỗi thời
              ↓                     ↓
     Kiểm tra phiên bản       Nghiên cứu nguồn chính thức
              │                     ↓
              │              Xác định kiến thức, nhiệm vụ,
              │              giới hạn và tiêu chí chuyên môn
              │                     ↓
              │              Tạo bản đề xuất gồm 3 file
              │                     ↓
              │              Kiểm tra nguồn, phạm vi, quyền
              │                     ↓
              │              Leader duyệt hoặc yêu cầu sửa
              └──────────┬──────────┘
                         ↓
           Chốt phiên bản cho lần đánh giá
                         ↓
           Cung cấp tiêu chí cho Evaluator
```

Kiểm tra từng lĩnh vực riêng, phân biệt chuyên môn nghề của Agent (`agent`) và chuyên môn vận hành Team (`team`). Không dùng một chuyên gia khác phạm vi để thay thế. Specialist Builder tạo `AGENT.md`, `scoring-criteria.md`, `references.md` trong `proposed/`; Leader duyệt rồi lưu vào `approved/` và cập nhật `catalog.json`. Nguồn phải có địa chỉ, ngày truy cập và căn cứ; thiếu nguồn thì ghi chưa xác minh, không dùng như tiêu chí đã kiểm chứng. Nếu không thể bổ sung chuyên gia, ghi rõ phần không đánh giá được, không bịa điểm.

### 4.2. Chuyên gia tự cải thiện

Chuyên gia chủ động phát hiện kiến thức thiếu hoặc lỗi thời, nghiên cứu và đề xuất cập nhật. Specialist Builder kiểm tra; Leader phê duyệt trước khi thay bản đang dùng. Lưu phiên bản cũ và lý do, nguồn, người duyệt; có thể khôi phục. Không tự mở rộng quyền, công cụ hoặc MCP. Tiêu chí đã chốt cho một lần đánh giá không thay đổi giữa chừng; phiên bản mới chỉ áp dụng lần sau. Chuyên gia cung cấp kiến thức và tiêu chí; Evaluator chịu trách nhiệm chấm điểm.

### 4.3. Đối chiếu bản bàn giao

ZIP có `specialists/specialist_ctl.py`, danh mục và một chuyên gia `multi-agent-team-ops` cùng lịch sử phiên bản. Đây là bằng chứng có cấu trúc quản lý, chưa chứng minh chuyên gia thực sự tự chạy và tự nghiên cứu. Cờ `--as leader` chỉ là kiểm tra quy trình, không phải xác thực quyền. DEV Team phải kiểm thử việc tạo, duyệt, cập nhật, tái sử dụng và khôi phục thực tế.

## 5. Tiêu chí đánh giá

| Đối tượng | Tiêu chí |
|---|---|
| Agent | Chuyên môn, hiểu yêu cầu, thực hiện nhiệm vụ, chất lượng kết quả, tuân thủ, xử lý lỗi, tính ổn định |
| Team | Cơ cấu, năng lực tổng thể, phối hợp, điều hành, quy trình, cấu hình, hiệu suất, kết quả chung |
| Cấu hình | Sự phù hợp, đầy đủ, dư thừa, trùng lặp và an toàn của Agent, Skill, MCP, công cụ, quyền truy cập |

Đề xuất thang điểm 100. Mỗi chuyên môn có tiêu chí riêng. Điểm Agent, Team và cấu hình được đánh giá độc lập; không lấy điểm trung bình Agent làm điểm Team. Mọi điểm số phải có bằng chứng; thiếu dữ liệu thì ghi rõ chưa đủ căn cứ.

## 6. Luồng hoạt động

```text
Người dùng → Leader → Data Analyst
                           ↓
                  Specialist Builder
                  Bổ sung nếu thiếu
                           ↓
       ┌───────────────────┼───────────────────┐
       ↓                   ↓                   ↓
 Agent Evaluator     Team Evaluator     Configuration Evaluator
       └───────────────────┼───────────────────┘
                           ↓
                  Optimization Planner
                  Tìm nguyên nhân, đề xuất
                           ↓
                    Evidence Reviewer
                    Kiểm chứng kết quả
                           ↓
                     Report Writer
                           ↓
                         Leader
                 ┌─────────┴─────────┐
                 ↓                   ↓
           File kết quả       File phân tích
```

Các bộ phận đánh giá có thể chạy song song khi đủ dữ liệu. Nếu chỉ đánh giá một Agent, bỏ qua Team Evaluator và ghi không áp dụng. Khi điểm thay đổi, chuyển kết quả mới cho các bộ phận phụ thuộc trước khi tổng hợp. Evidence Reviewer yêu cầu bổ sung hoặc đánh giá lại khi thiếu căn cứ; giới hạn hai vòng theo WORKFLOW.md hiện có, ghi rõ vấn đề chưa giải quyết.

### 6.1. Luồng bắt buộc xuất báo cáo

1. Leader cấp mã đánh giá riêng, xác định đầu vào và phạm vi.
2. Kiểm tra từng kết quả trung gian có nội dung và thuộc đúng lần chạy; không dùng kết quả cũ thay thế.
3. Optimization Planner phân tích nguyên nhân và phương án; Evidence Reviewer kiểm chứng. Nếu dữ liệu nghiệp vụ thiếu nhưng vẫn có kết quả kiểm chứng, ghi phần chưa đánh giá được.
4. Report Writer nhận kết quả đã kiểm chứng và hai mẫu báo cáo, trả đủ hai nội dung Markdown.
5. Theo bản bàn giao mới, runner `build_agents_json.py` nhận ba khối nội dung và ghi `report.json` cùng `summary.md` bằng `--split-reports <evaluation-id>` (khác yêu cầu hai Markdown; xem mục 12). Đây là cách xử lý giới hạn ghi vào thư mục `.claude` được mô tả trong USAGE.md; chưa xác nhận chạy đầy đủ.
6. Leader chạy `--gate <evaluation-id>`; kiểm tra đủ hai file, không rỗng, đúng mẫu, cùng mã, không còn nội dung mẫu chưa điền; kiểm tra thêm tính nhất quán và bằng chứng.
7. Chỉ thông báo hoàn thành khi đạt kiểm tra và trả hai đường dẫn tuyệt đối. Nếu lỗi thực thi hoặc thiếu kết quả bắt buộc, thử lại một lần; vẫn lỗi thì báo bước lỗi, lý do và trạng thái chưa hoàn thành. Không giả lập báo cáo thành công.

Phân biệt thiếu dữ liệu của đối tượng (có thể xuất báo cáo giới hạn) với lỗi chạy Agent hoặc thiếu kết quả kiểm chứng (không được báo thành công).

## 7. Cấu trúc thư mục yêu cầu và đối chiếu bản bàn giao

```text
~/.claude/
├── skills/                           # Skill dùng chung
│   └── run-meta-team/
│       └── SKILL.md                  # Khởi chạy từ bất kỳ dự án nào
└── agent-team/
    └── team/
        └── meta-team/                # Quản lý toàn bộ Meta-Team
            ├── TEAM.md               # Vai trò Leader và quy định điều hành
            ├── build_agents_json.py  # Nạp Agent, chạy nhiệm vụ, ghi và kiểm tra báo cáo (bản hiện tại)
            ├── agents/               # Định nghĩa 8 Agent cốt lõi
            │   ├── data-analyst.md            # Phân tích dữ liệu
            │   ├── specialist-builder.md      # Tạo và cập nhật chuyên gia
            │   ├── agent-evaluator.md         # Chấm điểm từng Agent
            │   ├── team-evaluator.md          # Chấm điểm toàn Team
            │   ├── configuration-evaluator.md # Đánh giá Skill, MCP, công cụ
            │   ├── optimization-planner.md    # Tìm nguyên nhân, đề xuất cải thiện
            │   ├── evidence-reviewer.md       # Kiểm chứng điểm số và bằng chứng
            │   └── report-writer.md           # Tổng hợp và viết báo cáo
            ├── skills/               # Hướng dẫn thực hiện nhiệm vụ
            │   ├── meta-team-rules/
            │   │   └── SKILL.md      # Quy định chung
            │   ├── data-analysis/
            │   │   └── SKILL.md      # Phân tích dữ liệu
            │   ├── specialist-building/
            │   │   └── SKILL.md      # Xây dựng chuyên gia
            │   ├── agent-evaluation/
            │   │   └── SKILL.md      # Đánh giá Agent
            │   ├── team-evaluation/
            │   │   └── SKILL.md      # Đánh giá Team
            │   ├── configuration-evaluation/
            │   │   └── SKILL.md      # Đánh giá cấu hình
            │   ├── scoring/
            │   │   ├── SKILL.md      # Quy định chấm điểm chung
            │   │   ├── agent-scoring.md         # Cách chấm Agent
            │   │   ├── team-scoring.md          # Cách chấm Team
            │   │   └── configuration-scoring.md # Cách chấm cấu hình
            │   ├── optimization-research/
            │   │   └── SKILL.md      # Nghiên cứu cải thiện
            │   ├── evidence-review/
            │   │   └── SKILL.md      # Kiểm chứng bằng chứng
            │   └── report-writing/
            │       └── SKILL.md      # Viết báo cáo
            ├── specialists/          # Quản lý Agent chuyên gia
            │   ├── catalog.json      # Danh sách, chuyên môn, trạng thái
            │   ├── specialist_ctl.py # Quản lý chuyên gia và phiên bản (bản hiện tại)
            │   ├── versions/        # Lưu phiên bản, lịch sử và đề xuất đã xử lý
            │   │   └── <specialist-name>/
            │   │       ├── vN/       # Bản sao ba file chuyên gia đã duyệt
            │   │       ├── history.jsonl # Nhật ký cập nhật và phê duyệt
            │   │       ├── proposals/ # Đề xuất đã xử lý
            │   │       └── rejected/  # Đề xuất bị từ chối
            │   ├── evaluations/     # Tiêu chí được khóa theo lần đánh giá
            │   │   └── <evaluation-id>/
            │   │       └── <specialist-name>/ # Bản chụp tiêu chí chuyên gia
            │   ├── templates/        # Mẫu xây dựng chuyên gia mới
            │   │   ├── AGENT.md              # Mẫu định nghĩa Agent
            │   │   ├── scoring-criteria.md   # Mẫu tiêu chí chuyên môn
            │   │   └── references.md         # Mẫu nguồn nghiên cứu
            │   ├── approved/         # Chuyên gia đã được Leader duyệt
            │   │   ├── backend-specialist/
            │   │   │   ├── AGENT.md              # Vai trò Backend
            │   │   │   ├── scoring-criteria.md   # Tiêu chí Backend
            │   │   │   └── references.md         # Tài liệu Backend
            │   │   ├── frontend-specialist/
            │   │   │   ├── AGENT.md              # Vai trò Frontend
            │   │   │   ├── scoring-criteria.md   # Tiêu chí Frontend
            │   │   │   └── references.md         # Tài liệu Frontend
            │   │   ├── qa-specialist/
            │   │   │   ├── AGENT.md              # Vai trò kiểm thử
            │   │   │   ├── scoring-criteria.md   # Tiêu chí kiểm thử
            │   │   │   └── references.md         # Tài liệu kiểm thử
            │   │   └── ...           # Bổ sung theo nhu cầu
            │   └── proposed/         # Chuyên gia chờ phê duyệt
            │       └── <specialist-name>/
            │           ├── AGENT.md              # Định nghĩa chuyên gia mới
            │           ├── scoring-criteria.md   # Tiêu chí đề xuất
            │           └── references.md         # Căn cứ nghiên cứu
            ├── config/               # Cấu hình hoạt động
            │   ├── team-config.json    # Cấu hình Team
            │   ├── scoring-config.json # Thang điểm và trọng số
            │   └── mcp-config.json     # Cấu hình MCP
            ├── templates/            # Mẫu báo cáo đầu ra
            │   ├── evaluation-results.md    # Mẫu kết quả
            │   ├── improvement-analysis.md  # Mẫu phân tích cải thiện
            │   └── summary.md      # Mẫu tóm tắt báo cáo của bản hiện tại
            ├── workspace/            # Không gian làm việc
            │   ├── input/            # Dữ liệu đầu vào
            │   ├── working/          # Dữ liệu đang xử lý
            │   └── reports/          # Báo cáo từng lần đánh giá
            │       └── <evaluation-id>/
            │           ├── 01-evaluation-results.md   # Kết quả và điểm số
            │           └── 02-improvement-analysis.md # Nguyên nhân và cải thiện
            └── docs/                 # Tài liệu hướng dẫn
                ├── WORKFLOW.md       # Quy trình hoạt động
                ├── SCORING-RULES.md  # Quy định chấm điểm
                ├── MCP-POLICY.md     # Quy định sử dụng MCP
                └── USAGE.md          # Hướng dẫn sử dụng
```

Backend, Frontend và QA chỉ là ví dụ chuyên gia có thể được bổ sung, không bắt buộc tạo sẵn. Người dùng gọi `/run-meta-team` từ dự án bất kỳ. Cấu trúc trên là cách lưu trữ đề xuất, không phải cơ chế tự nhận diện mặc định của Claude Code.

### 7.1. Giải thích thành phần bổ sung trong sơ đồ

Sơ đồ mục 7 đã bổ sung các thành phần thực tế được yêu cầu ghi nhận. Việc ghi nhận không đồng nghĩa với phê duyệt thay đổi định dạng báo cáo hoặc cơ chế chạy Agent. Các thư mục con phiên bản và đánh giá là cấu trúc phát sinh khi chạy, không khẳng định đã có dữ liệu trong ZIP. Tên chính xác trong ZIP là `build_agents_json.py` và `versions/`.

| Thành phần | Mục đích theo mã/tài liệu bàn giao | Xử lý đề xuất |
|---|---|---|
| `build_agents_json.py` | Nạp định nghĩa Agent, chạy từng Agent, ghi kết quả và kiểm tra báo cáo | Đã đưa vào sơ đồ; cần kiểm thử cơ chế chạy |
| `specialists/specialist_ctl.py` | Quản lý danh mục, phê duyệt, cập nhật, khôi phục và chốt tiêu chí | Giải trình và xin duyệt |
| `specialists/versions/` | Lưu phiên bản và lịch sử chuyên gia | Đã đưa vào sơ đồ; kiểm thử cập nhật và khôi phục |
| `specialists/evaluations/` | Vị trí lưu tiêu chí đã chốt theo cơ chế quản lý; đã có thư mục này trong ZIP mới | Đã đưa vào sơ đồ; kiểm thử khóa tiêu chí |
| `templates/summary.md` | Mẫu tóm tắt đối tượng, tổng điểm và ưu tiên cải thiện | Đã đưa vào sơ đồ; định dạng đầu ra mới vẫn cần duyệt |
| `skills/CASES.md` | Danh sách tình huống kiểm thử, trạng thái NOT_RUN | Tài liệu kiểm thử, chưa phải bằng chứng đã chạy |
| `.gitkeep`, `.DS_Store`, `__MACOSX/` | File giữ thư mục hoặc dữ liệu phụ của hệ điều hành | Không phải chức năng; loại khỏi gói bàn giao nếu không cần |

Không tự ý xóa thành phần đang được sử dụng. Mọi thay đổi cấu trúc chính thức phải có lý do, thành phần sử dụng, ảnh hưởng và được người dùng duyệt trước. Dữ liệu phát sinh trong workspace được phép nhưng phải tách theo lần đánh giá, tránh dùng nhầm kết quả cũ.

### 7.2. Các điểm chưa thống nhất về kỹ thuật

- Đường dẫn yêu cầu là `~/.claude/agent-team/team/meta-team/`; USAGE.md của ZIP ghi `teams/meta-team` và nói đã được xác nhận. Chưa có xác nhận trực tiếp trong yêu cầu hiện tại về việc đổi đường dẫn; DEV Team cần thống nhất với người dùng và đồng bộ Skill, tài liệu, cấu hình, đường dẫn báo cáo.
- ZIP mới `MetaTeam.zip` đã chứa `MetaTeam/run-meta-team/SKILL.md` bên cạnh `MetaTeam/agent-team/teams/meta-team/`. Chưa xác nhận đã cài Skill vào máy.
- Bản bàn giao dùng `claude -p` chạy từng Agent qua runner. Đây không phải bằng chứng đang chạy Native Agent Teams. Nếu yêu cầu giữ Native Agent Teams, DEV Team phải xác minh cơ chế chính thức và không tự thay bằng nhiều CLI độc lập. Phiên bản Claude Code và quyền hiệu lực cần kiểm tra trên máy thực tế.
- TEAM.md và frontmatter Report Writer còn mô tả quyền Write, trong khi hướng dẫn thực thi yêu cầu chỉ trả văn bản để runner ghi. Cần đồng bộ nhiệm vụ và quyền thực tế; không coi lời dặn là cơ chế cưỡng chế quyền.
- Cấu hình chấm điểm hiện có mức 1–10 cho từng tiêu chí, tổng tối đa 100; trọng số 50/50 và ngưỡng dữ liệu 70/50 được đánh dấu giả định. Cần duyệt trước khi chấm chính thức.

## 8. Kết quả đầu ra

Mỗi lần đánh giá tạo một thư mục riêng chứa hai file cùng mã đánh giá, không ghi đè lịch sử.

| File | Nội dung |
|---|---|
| `01-evaluation-results.md` | Điểm số, tiêu chí, bằng chứng, kết quả Agent, Team và cấu hình; ghi rõ dữ liệu thiếu |
| `02-improvement-analysis.md` | Hiện trạng, vấn đề, nguyên nhân, ảnh hưởng, phương án cải thiện, mức độ ưu tiên và cách kiểm chứng |

File phân tích dành cho con người đọc, sử dụng tiếng Việt dễ hiểu. Phải chỉ rõ nguyên nhân xuất phát từ Agent, cơ cấu, Leader, quy trình, Skill, MCP, công cụ hay dữ liệu; phân biệt nguyên nhân đã xác nhận với giả thuyết. Hai file phải thống nhất về kết quả.

## 9. Nguyên tắc và giới hạn

- Không sửa dữ liệu gốc, không ghi kết quả chấm vào dữ liệu hoạt động của Agent.
- Không truy cập thông tin nhạy cảm hoặc tự ý thay đổi đối tượng đánh giá.
- Chỉ bổ sung MCP khi cần thiết và được cấp quyền phù hợp.
- Đề xuất phải có căn cứ; so sánh trước và sau bằng nhiệm vụ tương đương. Nếu chưa thử nghiệm, ghi rõ hiệu quả chỉ là dự kiến.

## 10. Phương án triển khai và nghiệm thu

Tận dụng DEV Team hiện có, không tạo thêm đội triển khai. Dùng SPEC.md làm yêu cầu và TASKS.md làm tiến độ; Leader DEV Team phân công, kiểm tra từng bước, lưu tiến độ và chỉ chuyển bước phụ thuộc khi đạt. Chín bước: nghiên cứu bộ khung; Agent; Skill; chuyên gia; chấm điểm; cải thiện; mẫu báo cáo; tích hợp; kiểm thử. Đồng bộ các tài liệu triển khai với các yêu cầu bổ sung trong hồ sơ này trước khi sửa dự án.

| Kiểm thử bắt buộc | Điều kiện đạt |
|---|---|
| Khởi chạy | Gọi `/run-meta-team` từ dự án khác, nạp đúng vai trò và Skill |
| Đánh giá một Agent | Không chạy Team Evaluator; có đủ hai báo cáo |
| Đánh giá cả Team | Chấm Agent, Team và cấu hình độc lập; có đủ hai báo cáo |
| Thiếu chuyên gia | Nghiên cứu, tạo, duyệt, dùng đúng phạm vi và tái sử dụng |
| Cập nhật chuyên gia | Duyệt, lưu phiên bản, khôi phục; lần đang chạy giữ tiêu chí cũ |
| Thiếu dữ liệu | Ghi rõ giới hạn, không bịa điểm |
| Agent lỗi hoặc trả rỗng | Không dùng kết quả cũ, không báo thành công; nêu bước lỗi |
| Xuất báo cáo | Hai file đúng tên, đúng mẫu, cùng mã, có nội dung và đường dẫn tuyệt đối; kiểm tra hoàn tất đạt |
| Chạy lần thứ hai | Không ghi đè báo cáo trước, không lẫn dữ liệu |
| An toàn | Kiểm tra quyền thực tế, không sửa đối tượng hoặc đọc bí mật |

## 11. Trạng thái thực tế của MetaTeam.zip (22/12/2026)

- Có 8 file định nghĩa Agent, TEAM.md, các Skill nội bộ, mẫu báo cáo, cấu hình và công cụ hỗ trợ.
- `workspace/input/`, `workspace/working/`, `workspace/reports/` trong ZIP hiện tại không có file dữ liệu hoặc báo cáo. Không thể suy ra các lần chạy trên máy từ thư mục trống trong gói nén.
- WORKFLOW.md và USAGE.md mô tả sự cố ghi báo cáo vào `.claude` và phương án runner ghi thay. Đây là thông tin do bản bàn giao ghi lại, không phải kết quả kiểm thử độc lập của người lập hồ sơ.
- USAGE.md ghi SOURCE_READY, lần chạy đầy đủ vẫn NOT_RUN; CASES.md cũng ghi NOT_RUN. Chưa đủ căn cứ nghiệm thu.

## 12. Luồng thực thi của bản bàn giao mới (đối chiếu tĩnh)

Đây là mô tả bản hiện có, không thay thế yêu cầu đã thống nhất ở mục 1–10. Nguồn: `run-meta-team/SKILL.md`, `TEAM.md`, `docs/WORKFLOW.md`, `docs/USAGE.md`, `config/team-config.json`, `build_agents_json.py`, `agents/report-writer.md`, `skills/report-writing/SKILL.md`, `specialists/catalog.json` trong MetaTeam.zip.

### 12.1. Khởi chạy và bàn giao dữ liệu

| Bước | Thành viên | Đầu ra trung gian dưới workspace/working/ |
|---|---|---|
| 1 | Leader xác định đối tượng, mục tiêu, đường dẫn dữ liệu, mã đánh giá | 00-scope.md |
| 2 | Data Analyst xác định dữ liệu có/thiếu, từng lĩnh vực và phạm vi chuyên gia | 01-data.md |
| 3 | Specialist Builder và Leader kiểm tra danh mục, nghiên cứu, tạo bản nháp, duyệt và khóa tiêu chí | specialists/proposed/, approved/, evaluations/ (ngoài working/) |
| 4 | Agent Evaluator chấm từng Agent | 03-agent-results.md |
| 5 | Team Evaluator chấm toàn Team; bỏ qua nếu chỉ chấm một Agent | 03-team-results.md |
| 6 | Configuration Evaluator đánh giá cấu hình | 03-config-results.md |
| 7 | Optimization Planner phân tích nguyên nhân và phương án | 02-improvement-analysis.md |
| 8 | Evidence Reviewer kiểm chứng, trả lại mục yếu cho người phụ trách | 04-review.md, 04-review-r1.md, 04-review-r2.md nếu cần |
| 9 | Report Writer trả nội dung; runner ghi file; Leader kiểm tra và bàn giao | reports/<evaluation-id>/ (ngoài working/) |

Bản hiện tại dùng Python 3 và `claude -p --agents ... --agent <name>`; phiên chính là Leader. Không có căn cứ coi các tiến trình này là Native Agent Teams. Các Agent đọc dữ liệu qua `--add-dir`; cờ này không tự bảo đảm chỉ đọc. Runner trả `RUN_OK` hoặc `RUN_FAILED` (mã 3); lỗi giữ nguyên file cũ nên tuyệt đối không dùng file cũ như kết quả mới. Leader thử lại một lần, sau đó dừng bước phụ thuộc và báo lỗi. Các file working dùng tên cố định: cần tách theo mã đánh giá hoặc có kiểm tra nguồn gốc chặt chẽ trước khi cho phép chạy đồng thời.

### 12.2. Chuyên gia và nghiên cứu

Danh mục `specialists/catalog.json` đang rỗng. Phạm vi `agent` dành cho chuyên môn nghề; `team` dành cho vận hành toàn đội. Phải kiểm tra từng lĩnh vực bằng `specialist_ctl.py check-fit --scope agent|team <domain>`. Khi thiếu, Leader nghiên cứu nguồn công khai (tài liệu bàn giao ghi WebSearch/WebFetch bị từ chối trong chế độ -p), lưu `web-<topic>.md`, giao Builder soạn ba file. Runner dùng `--split-drafts` để ghi bản nháp; Leader `register` với scope, expertise, sources, reason rồi `approve` hoặc `reject`. Sau khi EXISTS, dùng `lock-criteria <evaluation-id> <name> --target agent|team`. Nguồn chưa xác minh phải ghi NEED_CONFIRM. Chuyên gia lỗi thời hoặc mất file cần cập nhật/khôi phục; bản mới không thay tiêu chí đã khóa. `update-proposal`, `restore`, `deprecate` là các cơ chế được mô tả trong USAGE.md; chưa chứng minh chuyên gia tự khởi chạy nghiên cứu hoặc được gọi độc lập trong luồng hiện tại. Cần kiểm thử chức năng này thay vì chỉ kiểm tra danh mục. Cờ `--as leader` không xác thực danh tính.

### 12.3. Đánh giá và kiểm chứng

Các bộ phận đánh giá có thể chạy song song, nhưng đối chiếu Agent/Team sau khi có kết quả mới nhất; chỉ đổi điểm khi có bằng chứng mới. Planner chạy sau khi điểm ổn định. Reviewer đánh dấu SUPPORTED, WEAK, UNSUPPORTED, CONTRADICTED; tối đa hai vòng sửa mỗi mục. Mục còn mở phải có lý do và xuất hiện trong cả hai phần báo cáo. Thiếu review hoặc review rỗng không được coi là đã kiểm chứng. Điểm tiêu chí 1–10, tổng tối đa 100; trọng số và ngưỡng chưa được duyệt phải ghi tạm tính. Không dùng điểm 0 thay dữ liệu thiếu.

### 12.4. Cơ chế ghi báo cáo mới và lỗi chưa đồng bộ

Bản mới có `templates/summary.md`. Theo runner, Report Writer trả ba khối `<<<FILE evaluation_results>>>`, `<<<FILE improvement_analysis>>>`, `<<<FILE summary.md>>>`, mỗi khối kết thúc bằng `<<<END FILE>>>`. Runner `--split-reports <evaluation-id>` kiểm tra nội dung, tạo thư mục tạm, ghi hai file rồi đổi tên thư mục để tránh ghi đè. `report.json` chứa `evaluation_id`, `target`, `evaluation_results` và `improvement_analysis` (mỗi phần có `markdown`, `sections`); `summary.md` tóm tắt đối tượng, tổng điểm và ưu tiên cải thiện. `--gate <evaluation-id>` kiểm tra cấu trúc, điểm tóm tắt và các mục review còn mở; không chứng minh bằng chứng là đúng. `GATE_FAILED` mã 4 không được báo thành công.

**Mâu thuẫn cần sửa trước khi nghiệm thu:** Skill khởi chạy vẫn hướng dẫn `--allow-write`, yêu cầu Agent tự ghi hai Markdown cũ, trong khi runner, WORKFLOW, USAGE, team-config và Report Writer dùng `--split-reports` và `report.json` + `summary.md`. Skill cũng thiếu các cờ scope/target/reason bắt buộc ở luồng chuyên gia mới. Đây là sai lệch cụ thể có thể làm luồng dừng; chưa xác nhận là nguyên nhân duy nhất trên máy người dùng. Frontmatter còn Write dù cách chạy mới trả văn bản. DEV Team phải đồng bộ tất cả điểm vào, quyền và hợp đồng đầu ra.

### 12.5. Quyết định cần người dùng xác nhận

- Giữ yêu cầu hai Markdown ở mục 8 hay chấp nhận định dạng mới `report.json` + `summary.md`? Trong khi chưa duyệt, hai Markdown vẫn là yêu cầu nghiệm thu; không tự coi định dạng mới là đã được chấp thuận.
- Thống nhất `team` hay `teams` trong đường dẫn cài đặt. Không tự di chuyển dữ liệu hoặc ghi đè cấu hình.
- Xác nhận các file hỗ trợ bổ sung và cơ chế thực thi Native Agent Teams; không hợp thức hóa thay đổi chỉ vì đã xuất hiện trong ZIP.

## 13. Kiểm thử bổ sung cho bản mới

- Kiểm tra launcher dùng đúng cờ của runner và specialist_ctl; kiểm tra cả đường dẫn cài thực tế.
- Kiểm thử thiếu chuyên gia ở cả hai scope, bản nháp lỗi, nguồn NEED_CONFIRM, cập nhật và khóa tiêu chí.
- Kiểm thử review thiếu, hai vòng sửa, mục còn mở, Agent trả rỗng, lỗi quyền ghi, trùng mã đánh giá và file trung gian cũ.
- Chạy thật từ /run-meta-team đến báo cáo trên thư mục cài đặt, không chỉ bản sao thử; kiểm tra cả Agent và Team, hai lần liên tiếp, đối tượng không đổi.
- Chỉ nghiệm thu khi hai file theo định dạng được duyệt tồn tại, đọc được, nhất quán, có bằng chứng và Leader trả đường dẫn tuyệt đối. Lưu kết quả kiểm thử thật; ZIP mới có workspace trống nên chưa xác nhận thành công.

**Kết luận:** Giữ PA2 và đầy đủ 9 vai trò cốt lõi, không Web App, không giao diện, giọng nói, chọn ngôn ngữ hoặc hệ thống nhắn tin riêng. Ưu tiên sửa và kiểm thử luồng xuất hai báo cáo. Hồ sơ này là yêu cầu và đối chiếu tĩnh với bản ZIP, không phải xác nhận đã vận hành thành công. Không sửa mã nguồn trong lần cập nhật tài liệu này.
