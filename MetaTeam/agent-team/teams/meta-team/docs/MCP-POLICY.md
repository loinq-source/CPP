# MCP policy (SPEC 7, 13)

## Default
- The Meta-Team needs no MCP. All nine core roles run on Claude Code built-in tools (Read, Grep, Glob, WebSearch, WebFetch, Write for the report). No MCP is installed, removed or changed by the team.

## Test before proposing an MCP
The Configuration Evaluator and the planner ask, and write the answer for each:
1. Does the Agent truly need it? Which task needs its function?
2. Do Claude Code's built-in abilities already cover it?
3. Does another MCP do the same function?
4. Is it stable and trustworthy (official source, URL, access date)?
5. Are its permissions proportionate to the task?
6. Are cost, response time and maintenance effort reasonable?
Propose only when a clear need remains. "More is better" is not a reason.

## How to propose
- The `optimization-planner` writes the proposal in the `improvement_analysis` part of the report, label `ĐỀ XUẤT`: need, task, alternatives considered, source, permission scope, cost, risk, rollback, how to verify.
- The same test applies to removing or replacing an existing MCP (unused, duplicate, too wide).
- The `evidence-reviewer` checks the need and the source before the report.

## Approval
- Only the user approves, through the Leader, after seeing content, scope and impact. No approval means no install, removal or connection change on the real system, no credentials created, no private data sent out.
- After the user applies it, a re-evaluation may move the item to `ĐÃ KIỂM CHỨNG` with its evidence.
- The team never edits MCP config files itself; the user or the user's own session applies the change.
