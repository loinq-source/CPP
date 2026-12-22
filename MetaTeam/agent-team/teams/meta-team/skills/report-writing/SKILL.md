---
name: report-writing
description: Write the two separate Vietnamese reports, 01-evaluation-results.md and 02-improvement-analysis.md, from reviewed results. Use as the last step of a run.
---

# report-writing

Used by: `report-writer`. Tools in use: Read, Grep, Glob (the agent returns text; the runner writes the files). No MCP. Shared rules: `meta-team-rules`.

## When to use
- Evidence Reviewer has returned its verdict and no item is unmarked (WORKFLOW step 9 rule): each item is closed, or still open after two rework rounds and marked open.
- Open items are allowed only if stated: list each in file 1 section 10 and say what it limits in file 2; never hide them or turn them into a conclusion.

## When not to use
- Before review; to create new scores or findings (only copy reviewed ones).

## Steps
1. Use the evaluation-id given by the Leader (format `YYYYMMDD-HHMM-<short-name>`, lowercase a-z0-9 and hyphens, e.g. `20261218-1430-meta-team`); only if none is given, make one in that format. Use the same id and the same target info in both files.
2. Export folder: `workspace/reports/<evaluation-id>/`, created by the runner, never by you. Glob `workspace/reports/` first; if the id's folder already holds any file, tell the Leader (the runner refuses to overwrite and the Leader picks a new id). Never edit or overwrite an older report.
3. Return exactly two files as text blocks (`<<<FILE 01-evaluation-results.md>>>` ... `<<<END FILE>>>`, then `<<<FILE 02-improvement-analysis.md>>>` ... `<<<END FILE>>>`, delimiters alone on a line), from `templates/evaluation-results.md` and `templates/improvement-analysis.md`; no third file:
   - `01-evaluation-results.md`: id block 0, then sections 1-11 (target, scope, sources, missing data, Agent scores, specialist criteria, evidence, Team score, configuration score, Evidence Reviewer result, not concluded). Results and scores only.
   - `02-improvement-analysis.md`: sections A-H (summary, problems, proposals labelled `ĐỀ XUẤT`, options, after-change configuration, plan, how to confirm, `ĐÃ KIỂM CHỨNG` (keep it, write "chưa có" if empty)). Plain Vietnamese for non-builders; explain Skill/MCP in one line.
   Single-Agent target: there is no Team result. Keep the Team section heading, write "chưa đánh giá được" with the reason "đối tượng là một Agent, không chấm Team"; no T1-T9 scores or rows. In the specialist criteria section, state the scope (`agent` or `team`) of each Specialist used.
4. Plain Vietnamese, short sentences; keep technical terms, paths and labels (NOT_RUN, NEED_CONFIRM, "chưa đánh giá được") unchanged.
5. Put each fact in one file only; the other refers to it by section. Scores and conclusions in file 2 must match file 1; "chưa đánh giá được" in file 1 is never turned into a firm conclusion in file 2.
6. Every score/finding keeps its evidence reference; drop items marked UNSUPPORTED or list them as unconfirmed. New benefits stay "expected, not confirmed" until tested.
7. Mask secrets: never write `.env` values, keys or tokens; show only kind and masked path.
8. Self-check: exactly two blocks, all headings present, same id and target, no contradiction in numbers or names.
9. Reply with the two blocks, plus the user decision needed if any change is proposed.

## Output
The two files above.

## Errors
- Reviewer verdict missing: stop, ask the Leader.
- Contradiction found: return to the owner agent, do not smooth it over.
