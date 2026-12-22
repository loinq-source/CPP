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
8. Final verdict to the Leader: counts per mark and open items. Take every count from the table rows: count the rows per mark first, then state the number; it must equal the rows. Output the heading and table of "Output" below (counts as plain lines), no preamble.

## Output
The build runner reads these files (`--split-reports` and `--gate` fail without them), so keep the format.
- First heading names the evaluation-id given by the Leader, in the first review and in every recheck. No id given: ask the Leader.
- First review (`working/04-review.md`): a table with the row number in the first column (unique) and a column `Mức` holding exactly SUPPORTED, WEAK, UNSUPPORTED or CONTRADICTED.

```
# Review <evaluation-id>

| # | Mục | Nguồn | Mức | Cần sửa |
|---|---|---|---|---|
| 1 | ... | ... | WEAK | ... |
```

- Rechecks (`working/04-review-r1.md`, then `04-review-r2.md`, at most two rounds): same heading rule; one row per rechecked item, with its original row number.

```
# Recheck 1 <evaluation-id>

| # | Mức | open / closed | Lý do |
|---|---|---|---|
| 1 | WEAK | open | ... |
```

- Every row not marked SUPPORTED needs `closed` in a recheck, or stays `open` after both rounds with a reason in `Lý do`. A row still `open` after round 1 must be listed again in round 2.
- No other table may have a column named `Mức` (its rows would be read as review items). Write a literal `|` inside a cell as `\|`.

## Errors
- Source unreadable: mark UNSUPPORTED and say why.
- Owner disagrees: send both views to the Leader.
