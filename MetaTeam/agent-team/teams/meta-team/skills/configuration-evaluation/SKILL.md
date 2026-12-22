---
name: configuration-evaluation
description: Evaluate Agent, Skill, MCP, tool and permission configuration for need, overlap, risk and cost. Use when a target has Skills, MCP, tools or permissions to check, with skill scoring (configuration-scoring.md).
---

# configuration-evaluation

Used by: `configuration-evaluator`. Tools: Read, Grep, Glob. No MCP. Also read skill `scoring`; shared rules: `meta-team-rules`.

## When to use
- Any run where config exists: agent frontmatter, skills, MCP lists, tools, permission/settings files.

## When not to use
- Judging Agent work quality or teamwork; applying any config change (never allowed without user approval).

## Steps
1. Open the config files yourself (agent frontmatter, settings, MCP and skill files) and cite their lines; do not rely on the Data Analyst's summary (`01-data.md`) for a cited line. List per Agent: model, tools, Skills, MCP, permissions (read-only; skip secret files, mask values).
2. Skills: is each needed for a real task? Find duplicated or contradicting content; missing Skill for a task.
3. For every MCP ask (SPEC 7): needed by this Agent? which task? already covered by Claude Code built-ins? another MCP doing the same? stable and trusted? permission fit? cost, latency, upkeep reasonable?
4. Used vs unused: search logs/outputs for evidence of use; "no trace of use" is a finding, not proof, state the limit.
5. Permissions: flag too-broad access (write, bash, web, wide paths) against the Agent's role.
6. Score with skill `scoring`; each finding: evidence, risk level, suggested direction.
7. Propose MCP only with a clear need; label any proposal "untested" until tried.

## Output
Config table + findings list for the `evaluation_results` part of the report; proposals go to `optimization-planner`.

## Errors
- Config file missing: "chưa đánh giá được".
- Secret met: stop that file, report kind and masked path.
