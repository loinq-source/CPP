---
name: evidence-review
description: Check that every score, finding and recommendation has valid evidence, and flag unsupported or contradictory ones. Use after evaluation and optimization, before the report is written.
---

# evidence-review

Used by: `evidence-reviewer`. Tools: Read, Grep, Glob. No MCP. Shared rules: `meta-team-rules`.

## When to use
- Once evaluator and planner outputs are ready, before `report-writing`; also when a conflict appears.

## When not to use
- Producing scores or ideas itself.

## Steps
1. List every score, finding and recommendation received.
2. Open the cited source (Grep, then Read the lines); confirm it exists and says what is claimed.
3. Mark each item: SUPPORTED, WEAK (evidence thin), UNSUPPORTED (none), CONTRADICTED.
4. Check scoring consistency against skill `scoring`: same rule for same case, missing data not turned into a number, correct Specialist criteria used (exact domain; scope `agent` for Agent scores, scope `team` for Team scores, never crossed; no Team score for a single-Agent target).
5. Check cross-document consistency: Agent, Team, configuration and improvement parts do not contradict each other.
6. Check proposals: every item carries `ĐỀ XUẤT` or `ĐÃ KIỂM CHỨNG`. `ĐÃ KIỂM CHỨNG` needs a cited re-evaluation or test run; otherwise CONTRADICTED and relabel to `ĐỀ XUẤT`. Expected benefit written as a result is a fault. Each cause is checked for evidence and for symptom-vs-cause. Flag any sign the evaluated object was edited.
7. Return the list to the owner with a precise question per item; owner fixes or removes. Do not edit others' work.
8. Final verdict to the Leader: counts per mark and open items. Take every count from the table rows: count the rows per mark first, then state the number; it must equal the rows. Output the table only, no preamble.

## Output
Review table: item, source, mark, required fix. Open items are stated in the report.

## Errors
- Source unreadable: mark UNSUPPORTED and say why.
- Owner disagrees: send both views to the Leader.
