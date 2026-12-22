# Workflow

Chi tiết từng bước nằm ở `workflows/*.md`. Tóm tắt luồng chuẩn:

```mermaid
flowchart TD
    B["Brief (Lead, team-brief)"] --> A["Cơ cấu (team-architect)"]
    A --> R["Research + Agent (research-agent)"]
    R --> D["Danh mục Skill (skill-engineer)"]
    D --> S["Viết Skill + test case (skill-engineer)"]
    S --> I["Tích hợp (backend/frontend-engineer)"]
    I --> Q["QA độc lập (qa-validator)"]
    Q -->|lỗi| S
    Q -->|đạt| P["Đóng gói (release-engineer)"]
    P --> U["Người dùng duyệt: Git / release / cài"]
```

Gate bắt buộc: người dùng duyệt brief, cơ cấu và bàn giao; Lead duyệt role spec và danh mục Skill; QA không tự duyệt thứ mình sửa.
Trạng thái job: DRAFT → RESEARCHING → DESIGN_REVIEW → AUTHORING → VALIDATING → SOURCE_READY.
`SOURCE_READY` không có nghĩa là đã chạy được, đã phát hành hay đã cài.
