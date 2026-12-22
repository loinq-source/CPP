---
name: agent-evaluation
description: Guide for evaluating each Agent on role fit and on its Specialist's domain criteria. Use at step 4 of a run, together with skill scoring (agent-scoring.md).
---

# agent-evaluation

Used by: `agent-evaluator`. Tools: Read, Grep, Glob. No MCP. Also read skill `scoring`; shared rules: `meta-team-rules`.

## When to use
- Evaluating one or more Agents; may run in parallel with `team-evaluation`.

## When not to use
- Team-wide coordination (team-evaluation); Skill/MCP/permission fit (configuration-evaluation).

## Input
Data summary from `data-analyst`; the matching Specialist criteria (approved only, scope `agent` only); Agent file(s) and work evidence.

## Steps
1. For each Agent, pick the scope `agent` Specialist whose domain is exactly that Agent's profession. A Backend Agent gets Backend criteria, a Frontend Agent gets Frontend criteria; never cross them. Never use a scope `team` Specialist (e.g. `multi-agent-team-ops`), even when no `agent` one exists.
2. No approved Specialist: say so, use generic criteria only, mark domain criteria "chưa đánh giá được".
   With an approved Specialist: the Leader locks its criteria first (`specialist_ctl.py lock-criteria <evaluation-id> <name> --target agent`); read the locked copy path the Leader gives you, not `approved/`.
3. Check role fit: does the Agent do what its definition says, nothing outside it?
4. Check task performance: output quality, correctness, following instructions, handling of errors and missing data.
5. Collect evidence per criterion (path + quote); apply skill `scoring` for scores and missing-data handling.
6. Record strengths, problems and suspected causes (Agent skill, structure, process, data), without fixing anything.
7. Send results to `evidence-reviewer` and the Leader.

## Output
Per-Agent table: criterion, score or label, evidence, note. Goes to the `evaluation_results` part of the report via `report-writer`.

## Errors
- Evidence thin: lower confidence or label, never fill a number.
- Agent file unreadable: report BLOCKED for that Agent, continue with the others.
