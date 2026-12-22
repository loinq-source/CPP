---
name: data-analysis
description: Read, check and summarize the evaluation data for an Agent or Team (what exists, what is missing, which domain is needed). Use at step 2 of a run, before any scoring.
---

# data-analysis

Used by: `data-analyst` (haiku). Tools: Read, Grep, Glob. No MCP needed. Shared rules: `meta-team-rules`.

## When to use
- Right after the Leader fixes the target (one Agent or a Team) and scope.

## When not to use
- Scoring or judging quality (evaluators do that); writing reports.

## Input
Target path(s) from the Leader: agent files, skills, configs, logs, task outputs, user-provided data.

## Steps
1. Inventory the target: list files found (Glob), note size and date; never open secret files.
2. Read each relevant file by search first, then only the needed lines.
3. Check data quality: empty files, duplicates, contradictions, stale items.
4. Build a table: data present / data missing / effect on which criteria.
5. Name the professional domain of each Agent (backend, frontend, QA, ...), with the evidence that shows it.
   Write one domain table: domain, scope (`agent` or `team`), Agent(s) concerned, evidence. One domain per row, never merged; this table is the checklist of step 3. Scope `agent` = each Agent's own profession. Scope `team` = how the Team works as a whole, listed only when the target is a Team.
6. Summarize facts only, each with a source path; no scores, no opinions.
7. Hand the summary to the Leader; every listed domain is checked by `specialist-builder`.

## Output
A data summary (in the working notes of the run, not a final report): inventory, gaps, domains, source list.

## Errors
- Target path unreadable or missing: stop and ask the Leader/user for it.
- Data insufficient for a criterion: record "chưa đánh giá được" for that criterion, continue.
