# HỒ SƠ ĐỀ XUẤT XÂY DỰNG META-TEAM

## 1. Mục tiêu

Xây dựng Meta-Team chạy trực tiếp trên Claude Code, không cần website riêng, có khả năng đánh giá Agent, Team và cấu hình; xác định nguyên nhân, đề xuất cải thiện và tự bổ sung chuyên gia khi thiếu chuyên môn.

## 2. Các phương án đề xuất

| Phương án | Ưu điểm | Nhược điểm |
|---|---|---|
| PA1 – Chuyên gia cố định | Có sẵn chuyên môn, dễ quản lý | Khó mở rộng, có thể dư thừa |
| PA2 – Chuyên gia linh hoạt | Tự bổ sung, cập nhật và tái sử dụng | Cần kiểm soát chất lượng chuyên gia |
| PA3 – Không có chuyên gia riêng | Cấu trúc đơn giản | Phải nghiên cứu lại, khó đảm bảo chuyên môn |

**Ưu tiên PA2:** Kết hợp thành viên cốt lõi với chuyên gia linh hoạt để đánh giá nhiều lĩnh vực mà không phải xây dựng sẵn mọi chuyên gia.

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

```text
Xác định chuyên môn cần đánh giá
               ↓
       Specialist Builder
        ┌──────┴──────┐
        ↓             ↓
      Đã có        Chưa có
        ↓             ↓
 Kiểm tra lại    Nghiên cứu, tạo mới
        │             ↓
        │        Leader phê duyệt
        └──────┬──────┘
               ↓
       Sử dụng chuyên gia
               ↓
       Lưu lại để tái sử dụng
```

Chỉ khởi chạy chuyên gia khi cần. Nếu chuyên gia hiện có không còn phù hợp, cập nhật và duyệt lại. Chuyên gia cung cấp kiến thức và tiêu chí chuyên môn; Agent Evaluator chịu trách nhiệm chấm điểm.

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

Các bộ phận đánh giá có thể chạy song song khi đủ dữ liệu. Nếu chỉ đánh giá một Agent, bỏ qua Team Evaluator. Evidence Reviewer yêu cầu bổ sung hoặc đánh giá lại khi thiếu căn cứ.

## 7. Cấu trúc thư mục đề xuất

```text
~/.claude/
├── skills/                           # Skill dùng chung
│   └── run-meta-team/
│       └── SKILL.md                  # Khởi chạy từ bất kỳ dự án nào
└── agent-team/
    └── team/
        └── meta-team/                # Quản lý toàn bộ Meta-Team
            ├── TEAM.md               # Vai trò Leader và quy định điều hành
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
            │   └── improvement-analysis.md  # Mẫu phân tích cải thiện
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

**Lưu ý:** Đây là hồ sơ đề xuất trước khi triển khai. Cơ chế nạp Agent, Specialist và Skill từ thư mục riêng, trọng số chấm điểm và danh sách MCP cụ thể cần được xác minh trên Claude Code trước khi xây dựng chính thức.
