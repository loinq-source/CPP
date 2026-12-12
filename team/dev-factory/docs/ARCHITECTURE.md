# Architecture (dev-factory)

- **Main Session = Team Lead** (`CLAUDE.md` + `.claude/skills/run-team/SKILL.md`). Không phải Agent; không có `agents/leader/`.
- **8 teammate** (7 chuyên môn + dispatcher, thêm theo quyết định của người dùng ngày 2026-12-12) trong `agents/`, mỗi role sở hữu Skill riêng. Lead dùng được mọi Skill cùng instance qua runtime mapping được kiểm chứng (chưa PoC).
- Team đầu ra là source độc lập, chạy phiên riêng, không nested native team.
- Enforcement quyền (sandbox, broker xóa) thuộc Manager/runtime, không thuộc prompt — xem R06 §16.
- Trạng thái hiện tại: seed P1, validator tĩnh. Runtime: NOT_RUN. Strict mode: BLOCKED cho tới khi PoC chứng minh.

## Dispatcher: models and capabilities (8th teammate)

The user asked for a teammate who divides the work, saves tokens by choosing models, and controls what each member may do. `dispatcher` (Quân) does that under the Lead.

**Models.** `scripts/team_dispatch.py model` records a tier per teammate and task (`haiku`, `sonnet`, `opus`, `inherit`) from `config/model-policy.json`. Kinds `read`, `scan`, `lookup`, `summarize`, `format`, `list` are pinned to `haiku` (the script refuses more); `write/code/test/docs/plan` default to `sonnet`; `design`, `architecture`, `security-review` to `opus`. Choosing above the policy is allowed with a reason and is flagged in the dossier. **Limit:** Claude Code reads a teammate's model when the teammate starts, so the plan takes effect when the Lead creates the teammate with that model; nothing here changes a running teammate's model, and no saving is measured (no token figures are invented).

**Capabilities ("hooks").** Every teammate can always read and write its own report (`results/<role>.md`) and memory notes. `write`, `bash`, `web` are closed by default. Flow: the Lead decides (`approve`, Lead only) -> the dispatcher opens it for that task (`open`, time limited, default 90 minutes) -> the teammate works -> the capability closes when the task completes or the teammate idles (`check_deliverable.py` calls `close_cap`) or when it expires. `guard_grants.py` (PreToolUse) enforces the gate and who may run which command: only the Lead approves; only the dispatcher or the Lead sets models and opens/closes; the dispatcher itself runs only `team_dispatch.py` and `team_memory.py`. State is in `.chat/dispatch.json` (+ `dispatch.log.jsonl`), which tools cannot write (`Write/Edit(./.chat/**)` denied). The secrecy, workspace, deletion and push guards are separate and not openable.

**Dossier.** At the end the dispatcher writes `results/dossier-<job>.md` (assignments, status labels, evidence paths, `team_dispatch.py report` with models and the open/close log, what is not done) for the Lead.

**Honest limits.** The gate identifies a teammate by `agent_type`/`teammate_name` in the hook event. Verified for subagents; for interactive native teammate sessions that field is NOT verified, and an unnamed event is treated as the Lead (not gated). The gate is a least-privilege layer that fails open on an internal error; the P0 guards stay fail-closed. The R06 text says seven teammates: this is the user's decision to make it eight.

