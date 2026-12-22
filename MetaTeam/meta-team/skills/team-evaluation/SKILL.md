---
name: team-evaluation
description: Guide for evaluating a whole Team (structure, coordination, workflow, domain coverage, gaps and overlaps). Use at step 5 of a run, together with skill scoring (team-scoring.md).
---

# team-evaluation

Used by: `team-evaluator`. Tools: Read, Grep, Glob. No MCP. Also read skill `scoring`; shared rules: `meta-team-rules`.

## When to use
- The target is a Team, or the user asks about team-level effect. Parallel with `agent-evaluation` once the Data Analyst gave enough data.

## When not to use
- Judging one Agent alone; Skill/MCP/permission audit (configuration-evaluation).

## Input
Data summary; Team definition (leader/lead file, member list, workflow, hand-offs); run logs or outputs if any.

## Steps
1. Map members, roles and hand-offs from the Team files.
2. Check organization: clear owner per task, no role overlap, no missing professional domain (name the domain and the evidence).
3. Check coordination: order of steps, parallel use, hand-off quality, loops, bottlenecks.
4. Check the leader's control: task assignment, review, escalation, permission handling.
5. Detect "strong Agents, weak teamwork": compare per-Agent results (if available) with team outcome.
6. Score with skill `scoring`; every score has evidence.
7. Early comments are allowed; after `agent-evaluator` finishes, cross-check and update. Mark parts not assessable.

## Output
Team table: criterion, score or label, evidence, gaps, overlaps. Goes to `01-evaluation-results.md` via `report-writer`.

## Errors
- No logs of real runs: score structure only, label coordination "chưa đánh giá được".
- Conflict with an Agent result: report both and send to `evidence-reviewer`.
