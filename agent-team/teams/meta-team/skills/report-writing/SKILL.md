---
name: report-writing
description: Write the Vietnamese evaluation report (saved as report.json) and summary.md from reviewed results. Use as the last step of a run.
---

# report-writing

Used by: `report-writer`. Tools in use: Read, Grep, Glob (the agent returns text; the runner writes the files). No MCP. Shared rules: `meta-team-rules`.

## When to use
- Evidence Reviewer has returned its verdict and no item is unmarked (WORKFLOW step 9 rule): each item is closed, or still open after two rework rounds and marked open.
- Open items are allowed only if stated: list each in evaluation_results section 10 and say what it limits in improvement_analysis; never hide them or turn them into a conclusion.
- For every row still open after two rounds (the Leader passes you the list), write a line `OPEN #<row>: <reason>` in BOTH `evaluation_results` (section 10) and `improvement_analysis`; `<row>` is the number in `04-review.md`. Put it at the start of its own line (a `-` bullet is fine), not in a table. A missing line makes the runner refuse the report. No list given while a row is open: ask the Leader.

## When not to use
- Before review; to create new scores or findings (only copy reviewed ones).

## Steps
1. Use the evaluation-id given by the Leader (format `YYYYMMDD-HHMM-<short-name>`, lowercase a-z0-9 and hyphens, e.g. `20261218-1430-meta-team`); only if none is given, make one in that format. Use the same id and the same target info in all three texts.
2. Export folder: `workspace/reports/<evaluation-id>/`, created by the runner, never by you. Glob `workspace/reports/` first; if the id's folder already holds any file, tell the Leader (the runner refuses to overwrite and the Leader picks a new id). Never edit or overwrite an older report.
3. Return exactly three text blocks (`<<<FILE evaluation_results>>>`, `<<<FILE improvement_analysis>>>`, `<<<FILE summary.md>>>`, each closed by `<<<END FILE>>>`, delimiters alone on a line). The runner builds `report.json` from the first two and saves `summary.md`; never write or escape JSON yourself.
   - `evaluation_results`, from `templates/evaluation-results.md`: id block 0 (keep the line `- Đối tượng: ...`, it becomes `target` in report.json), then sections 1-11 (target with the row `| Loại | Agent |` or `| Loại | Team |`, scope, sources, missing data, Agent scores, specialist criteria, evidence, Team score, configuration score, Evidence Reviewer result, not concluded). Results and scores only.
   - `improvement_analysis`, from `templates/improvement-analysis.md`: sections A-H (summary, problems, proposals labelled `ĐỀ XUẤT`, options, after-change configuration, plan, how to confirm, `ĐÃ KIỂM CHỨNG` (keep it, write "chưa có" if empty)). Plain Vietnamese for non-builders; explain Skill/MCP in one line.
   - `summary.md`, from `templates/summary.md`: the three headings `## Đối tượng đã đánh giá`, `## Tổng điểm`, `## Cần cải thiện (theo thứ tự ưu tiên)`, and the evaluation-id. Exactly one line `- Tổng điểm: ...`: copy the `Tổng điểm Team:` number (Team target) or `Tổng điểm Agent:` number (Agent target) from evaluation_results, adding `(tạm tính)` while the scoring weights are not approved; if there is no number, write `- Tổng điểm: chưa đánh giá được` and a line `- Lý do: ...`. Nothing else on the `- Tổng điểm:` line, and write `Tổng điểm:` nowhere else in summary.md. In evaluation_results keep the total line exactly as `- Tổng điểm Agent: <number or không ghi>` (or `Team`), never in a table or with words before the colon. Improvements are a numbered list, highest priority first, taken from improvement_analysis.
   Single-Agent target: there is no Team result. Keep the Team section heading, write "chưa đánh giá được" with the reason "đối tượng là một Agent, không chấm Team"; no T1-T9 scores or rows. In the specialist criteria section, state the scope (`agent` or `team`) of each Specialist used.
4. Plain Vietnamese, short sentences; keep technical terms, paths and labels (NOT_RUN, NEED_CONFIRM, "chưa đánh giá được") unchanged.
5. Put each fact in one of the two report parts only; the other refers to it by section (summary.md only repeats the total score and the improvement list). Scores and conclusions in improvement_analysis and summary.md must match evaluation_results; "chưa đánh giá được" there is never turned into a firm conclusion elsewhere.
6. Every score/finding keeps its evidence reference; drop items marked UNSUPPORTED or list them as unconfirmed. New benefits stay "expected, not confirmed" until tested.
7. Mask secrets: never write `.env` values, keys or tokens; show only kind and masked path.
8. Self-check: exactly three blocks, all headings present, same id and target, no contradiction in numbers or names.
9. Reply with the three blocks; a user decision needed for a proposed change goes in one line before the first block. Nothing between or after the blocks, and no `<<<` delimiter line inside a text (the runner refuses the reply).

## Output
The three blocks above (on disk: `report.json` and `summary.md`).

## Errors
- Reviewer verdict missing: stop, ask the Leader.
- Contradiction found: return to the owner agent, do not smooth it over.
