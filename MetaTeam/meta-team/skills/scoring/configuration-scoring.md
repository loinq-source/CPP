# Configuration scoring (SPEC 5.3, 7)

One result for structure, Skills, MCP, tools and permissions. Criteria C1-C8 in `scoring-config.json` (sum 100).

## Rules
- Inspect names and structure only; never read values of tokens, keys or env vars.
- Per component, one conclusion: Giữ nguyên, Bổ sung, Sửa đổi, Gộp, Thay thế, Đề xuất loại bỏ, Chưa đủ dữ liệu để kết luận. Each with evidence.
- MCP checks (SPEC 7): real need, which task needs it, covered by built-in Claude Code?, duplicate MCP?, stability, access fit, cost/latency/maintenance.
- Never call a Skill or MCP redundant only because there is no usage history; check tasks, possible needs and real function. No evidence either way = "Chưa đủ dữ liệu để kết luận".
- C8 only with cost or maintenance data.
- Read-only: proposals are not applied or tested on the real system; user confirmation needed.
- Independent of Agent and Team scores.
