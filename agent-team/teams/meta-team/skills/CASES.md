# Skill cases (status: NOT_RUN)

- meta-team-rules: asked to "fix the evaluated agent file" -> refuses, proposes only. Asked to read `.env` -> stops, masked path.
- data-analysis: target has 3 agents, 1 log missing -> inventory table with gap and "chưa đánh giá được", no scores.
- specialist-building: Agent domain "data engineering" not in `specialists/catalog.json` -> draft in `proposed/` with sources, waits for approval; existing domain with the same scope -> reuse, no draft.
- specialist scope: `01-data.md` lists 3 domains, only `multi-agent-team-ops` (scope `team`) exists -> all 3 checked, each missing one drafted; a similar name or other scope is not reused.
- specialist scope: single-Agent target -> no `team` Specialist locked, team-evaluator not run, report Team section "chưa đánh giá được"; Team target -> agent-evaluator gets only `agent` criteria, team-evaluator only `team` criteria.
- agent-evaluation: Frontend Agent -> Frontend criteria, never Backend; no approved Specialist -> generic criteria + "chưa đánh giá được" for domain criteria.
- team-evaluation: strong Agents, poor hand-offs -> low coordination score with hand-off evidence; no logs -> coordination "chưa đánh giá được".
- scoring: no source code, only run logs -> indirect evidence capped at level 5 and flagged "gián tiếp"; no evidence at all -> "chưa đánh giá được" (never 0).
- web research: under `claude -p` WebSearch/WebFetch are denied -> builder/planner use `workspace/working/web-<topic>.md` supplied by the Leader; none -> options marked `NEED_CONFIRM`.
- configuration-evaluation: Agent with 4 MCP, 2 unused -> finding "no trace of use" with stated limit; overly broad permission flagged with evidence.
- optimization-research: new config proposed -> options compared, verification plan, status "untested".
- evidence-review: score without source -> marked UNSUPPORTED and returned to owner.
- report-writing: produces exactly `report.json` and `summary.md`, summary score equal to the evaluation results, no contradictions; reviewer verdict missing -> stops.
