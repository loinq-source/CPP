# Meta-Team

Meta-Team đánh giá một Agent hoặc cả một Team, rồi đề xuất cách cải thiện. Team chạy trong Claude Code bằng lệnh `/run-meta-team` và trả về báo cáo tiếng Việt: `report.json` (kết quả đánh giá và phân tích cải thiện) cùng `summary.md` (tóm tắt).

| | |
|---|---|
| Phiên bản | **1.0.0** (tag `MetaTeam-v1.0.0`) |
| Nhánh | `MetaTeam`. Agent Team (bộ cài `dev-factory`) ở nhánh [`AgentTeam`](https://github.com/loinq-source/CPP/tree/AgentTeam) |
| Trạng thái | SOURCE_READY: chưa chạy thật từ đầu đến cuối, chưa publish (xem [USAGE](agent-team/teams/meta-team/docs/USAGE.md)) |

## Lấy mã

```bash
git clone -b MetaTeam https://github.com/loinq-source/CPP.git MetaTeam
```

## Cài đặt

Meta-Team không tự cài. Chép hai thư mục vào `~/.claude` (Sếp tổng tự chạy):

```bash
cd MetaTeam
mkdir -p ~/.claude/agent-team/teams ~/.claude/skills
cp -R agent-team/teams/meta-team ~/.claude/agent-team/teams/
cp -R run-meta-team ~/.claude/skills/
```

Sau đó mở một phiên Claude Code mới (hoặc gõ `/reload-skills`) rồi gõ `/run-meta-team`. Chi tiết, cách gỡ và các lưu ý: [docs/USAGE.md](agent-team/teams/meta-team/docs/USAGE.md).

## Thư mục

| Đường dẫn | Nội dung |
|---|---|
| [agent-team/teams/meta-team/TEAM.md](agent-team/teams/meta-team/TEAM.md) | Vai trò (9 vai) và luật của team |
| [agent-team/teams/meta-team/docs/](agent-team/teams/meta-team/docs/) | Cách dùng, quy trình, cách chấm điểm, chính sách MCP |
| [agent-team/teams/meta-team/agents/](agent-team/teams/meta-team/agents/) | Định nghĩa các Agent |
| [agent-team/teams/meta-team/skills/](agent-team/teams/meta-team/skills/) | Skill của từng vai |
| [agent-team/teams/meta-team/specialists/](agent-team/teams/meta-team/specialists/) | Danh mục chuyên gia chấm điểm (`catalog.json`), mẫu và công cụ `specialist_ctl.py` |
| [agent-team/teams/meta-team/templates/](agent-team/teams/meta-team/templates/) | Mẫu báo cáo (`evaluation-results`, `improvement-analysis`, `summary`) |
| [run-meta-team/SKILL.md](run-meta-team/SKILL.md) | Skill khởi chạy `/run-meta-team` |
| [ho_so_meta_team_day_du_cap_nhat.md](ho_so_meta_team_day_du_cap_nhat.md) | Hồ sơ đề xuất xây dựng Meta-Team |
