# Agent Team và Meta-Team

Repo này có hai phần:

| Phần | Dùng để | Bắt đầu từ |
|---|---|---|
| **Agent Team** (`dev-factory`) | Một team gồm 1 Lead và 10 teammate, làm việc qua trang web trên máy. Team nghiên cứu, thiết kế và tạo ra các team khác | [CPP/README.md](CPP/README.md) |
| **Meta-Team** | Đánh giá và đề xuất cải thiện một Agent hoặc cả một Team. Chạy trong Claude Code bằng lệnh `/run-meta-team`, báo cáo bằng tiếng Việt | [MetaTeam/agent-team/teams/meta-team/docs/USAGE.md](MetaTeam/agent-team/teams/meta-team/docs/USAGE.md) |

## Agent Team

- Hướng dẫn cài và chạy: [CPP/README.md](CPP/README.md)
- Mã nguồn team: [CPP/team/dev-factory/](CPP/team/dev-factory/)
- Gói cài (sinh tự động, không sửa tay): [CPP/bundles/dev-factory/](CPP/bundles/dev-factory/)
- Lịch sử thay đổi: [CPP/team/dev-factory/CHANGELOG.md](CPP/team/dev-factory/CHANGELOG.md)

## Meta-Team

- Tổng quan và vai trò: [MetaTeam/agent-team/teams/meta-team/TEAM.md](MetaTeam/agent-team/teams/meta-team/TEAM.md)
- Cách dùng: [docs/USAGE.md](MetaTeam/agent-team/teams/meta-team/docs/USAGE.md)
- Quy trình: [docs/WORKFLOW.md](MetaTeam/agent-team/teams/meta-team/docs/WORKFLOW.md)
- Cách chấm điểm: [docs/SCORING-RULES.md](MetaTeam/agent-team/teams/meta-team/docs/SCORING-RULES.md)
- Skill khởi chạy `/run-meta-team`: [MetaTeam/run-meta-team/SKILL.md](MetaTeam/run-meta-team/SKILL.md)
- Hồ sơ đề xuất: [ho_so_meta_team_day_du_cap_nhat.md](ho_so_meta_team_day_du_cap_nhat.md)

## Vị trí sau khi cài

| | Nguồn trong repo | Bản cài trên máy |
|---|---|---|
| Agent Team | `CPP/team/dev-factory/` | `~/.claude/agent-team/teams/dev-factory/`, workspace `~/DevFactory/dev-factory/` |
| Meta-Team | `MetaTeam/agent-team/teams/meta-team/` | `~/.claude/agent-team/teams/meta-team/` |
| Skill `/run-meta-team` | `MetaTeam/run-meta-team/` | `~/.claude/skills/run-meta-team/` |

Sửa ở thư mục nguồn trong repo. Với Agent Team, sửa xong thì dựng lại gói (`python3 packaging/build_installer.py` trong `CPP/`) rồi cập nhật bản cài.
