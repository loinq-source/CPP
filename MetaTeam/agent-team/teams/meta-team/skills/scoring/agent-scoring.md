# Agent scoring (SPEC 5.1)

Each Agent gets its own result. Never score Team or configuration here.

## Parts
- **Part A, domain competence**: criteria from the matching Specialist (scope `agent` only, never scope `team`; `scoring-criteria.md`, approved, version pinned). Agent with several domains: one sub-group per domain, weights per group sum to 100. Never use another domain's criteria (no Backend criteria for Frontend/QA/UI-UX).
- **Part B, work ability**: B1-B6 in `scoring-config.json` (sum 100).
- **Split A/B**: default 50/50 (ASSUMED), allowed 30-70 per role and importance; proposed with reasons, Leader approves before formal scoring.

## Rules
- Each criterion: level 1-10 (anchors in `scoring-config.json`; missing data is the label "chưa đánh giá được", never a number), evidence (path + location), strengths, weaknesses.
- No Specialist criteria for the domain: Part A "chưa đánh giá được"; score Part B only, coverage drops, label "tạm tính" if under 70.
- B6 needs at least 2 tasks of evidence, else "chưa đánh giá được".
- Final Agent score = Part A and Part B scores combined by the approved split; the Agent Evaluator owns it, the Specialist never sets it.
- Do not average several Agents into a number for anything.
