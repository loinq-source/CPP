---
name: team-evaluation
description: Guide for evaluating a whole Team (structure, coordination, workflow, domain coverage, gaps and overlaps). Use at step 5 of a run, together with skill scoring (team-scoring.md).
---

# team-evaluation

Used by: `team-evaluator`. Tools: Read, Grep, Glob. No MCP. Also read skill `scoring`; shared rules: `meta-team-rules`.

## When to use
- Only when the target is a Team. Parallel with `agent-evaluation` once the Data Analyst gave enough data.

## When not to use
- The target is a single Agent (no Team score at all); judging one Agent alone; Skill/MCP/permission audit (configuration-evaluation).

## Specialist criteria
- Only approved Specialists of scope `team` (e.g. `multi-agent-team-ops`), from the copy the Leader locked (`specialist_ctl.py lock-criteria <evaluation-id> <name> --target team`). Never use a scope `agent` Specialist.
- They are professional reference and evidence cues for judging T1-T9; criteria list, weights and formula stay those of `config/scoring-config.json`.
- No approved `team` Specialist: say so and score T1-T9 from the config and evidence only.

## Input
Data summary; locked scope `team` criteria; Team definition (leader/lead file, member list, workflow, hand-offs); run logs or outputs if any.

## Steps
1. Map members, roles and hand-offs from the Team files.
2. Check organization: clear owner per task, no role overlap, no missing professional domain (name the domain and the evidence).
3. Check coordination: order of steps, parallel use, hand-off quality, loops, bottlenecks.
4. Check the leader's control: task assignment, review, escalation, permission handling.
5. Detect "strong Agents, weak teamwork": compare per-Agent results (if available) with team outcome.
6. Score with skill `scoring`; every score has evidence.
7. Early comments are allowed; after `agent-evaluator` finishes, cross-check and update. Mark parts not assessable.

## Output
Team table: criterion, score or label, evidence, gaps, overlaps. Goes to the `evaluation_results` part of the report via `report-writer`.

## Errors
- No logs of real runs: score structure only, label coordination "chưa đánh giá được".
- Conflict with an Agent result: report both and send to `evidence-reviewer`.
