# Tài liệu chính thức cần đọc trước khi đề xuất một Team (cho research-agent)

Nguồn duy nhất được coi là "đã xác minh" về Agent, Skill, Hook, quyền và MCP là trang tài liệu Claude Code của Anthropic (docs.claude.com, nay chuyển về code.claude.com/docs). Mở bằng WebFetch (cần Lead mở quyền `web`), ghi URL thật sau khi chuyển hướng và ngày truy cập vào `sources.json`. Đừng đoán tên trang: nếu một đường dẫn dưới đây không còn, tìm lại bằng WebSearch giới hạn miền docs.

| Chủ đề | Trang (đường dẫn tham khảo) | Lấy gì ra |
|---|---|---|
| Subagent (Agent) | `/docs/claude-code/sub-agents` | field frontmatter hợp lệ (`name`, `description`, `tools`, `model`, `skills`...), cách viết `description` để được gọi đúng lúc, giới hạn tools |
| Skill | `/docs/claude-code/skills` | cấu trúc `SKILL.md`, `description` quyết định khi nào tự kích hoạt, `disable-model-invocation`, file phụ `references/` |
| Hook | `/docs/claude-code/hooks`, `/docs/claude-code/hooks-guide` | sự kiện (PreToolUse, PostToolUse, Stop, SessionStart...), dữ liệu stdin, mã thoát 2 = chặn, ví dụ chặn đọc file |
| Quyền | `/docs/claude-code/settings`, `/docs/claude-code/iam` | `permissions.allow/deny/ask`, cú pháp `Read(...)`/`Bash(...)`, thứ tự ưu tiên, phạm vi user/project |
| MCP | `/docs/claude-code/mcp` | cách khai báo server, phạm vi, rủi ro prompt injection qua tool |
| Bộ nhớ / CLAUDE.md | `/docs/claude-code/memory` | file nào nạp lúc khởi động, nên giữ ngắn |
| Cô lập | `/docs/claude-code/sandboxing`, `/docs/claude-code/security` | giới hạn hệ thống file và mạng, điều chưa được đảm bảo |

## Bản đề xuất Team (blueprint): gọn mà đủ
Một file `results/research/team-<loại>/blueprint.md`, tối đa khoảng 150 dòng, đúng 8 mục, bảng thay cho đoạn văn dài:
1. **Mục tiêu và người dùng** của team (một đoạn ngắn) và tiêu chí xong việc.
2. **Thành viên tối thiểu**: bảng `id | vai trò | việc chính | KHÔNG làm | model rẻ nhất đủ dùng | tools`. Không thêm người nếu một người đã làm được; không hai người trùng việc.
3. **Skill từng người**: tên, một dòng "dùng khi", đầu vào, đầu ra. Mỗi Skill một việc; Skill dùng chung ghi một lần; mỗi `SKILL.md` ngắn, phần dài đưa sang `references/`.
4. **MCP từng người**: chỉ server thuộc đúng miền việc (theo `config/mcp-catalog.json`), kèm lý do; không có thì ghi "không cần".
5. **Hook và quyền chặn nguy hiểm** cho từng nhóm vai: file/thư mục cần cấm đọc (`.env*`, khóa, token, `~/.claude`, ssh, kho mật khẩu), lệnh cấm (xóa, `sudo`, tải rồi chạy, push), cách chặn (hook PreToolUse mã thoát 2 + `permissions.deny`), và hook nào dùng lại từ `.claude/hooks/` của factory.
6. **Luồng phối hợp**: ai nhận từ ai, gate duyệt, chỗ cần người dùng xác nhận.
7. **Rủi ro, giả định, chưa rõ**: nhãn `assumed` / NEED_CONFIRM, không nói chắc khi chưa có nguồn.
8. **Nguồn**: bảng URL, nhà cung cấp, ngày truy cập, claim được hỗ trợ.

Ví dụ khung cho team BA (chỉ để hình dung, phải nghiên cứu lại theo brief): phân tích yêu cầu, viết user story/tiêu chí chấp nhận, mô hình quy trình, QA tài liệu. Đừng chép khung này; mỗi team phải có căn cứ từ brief và nguồn.

## Bàn giao
Research gửi blueprint cho **Lead** (báo cáo + đường dẫn). Lead duyệt từng mục có nguồn; chưa đạt thì trả lại (CHANGES_REQUESTED). Chỉ khi Lead duyệt, Lead mới chuyển cho **dispatcher** để tách thành task, chọn model và mở quyền theo từng thành viên.
