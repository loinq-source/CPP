# Scoring rules and weight rationale

Source of truth for numbers: `config/scoring-config.json`. Requirements: SPEC 5.1-5.3, 7, 8, 4.2, 4.3.

## Scale
Each criterion is level 1-10 with evidence (Boss decision: scale 1-10). Anchors: 1 = not met or contradicted; 3 = partly met, large gaps; 5 = half met, mixed evidence; 7 = met with minor gaps; 10 = fully met, strong evidence from several places (2, 4, 6, 8, 9 in `config/scoring-config.json`). "Not evaluable / missing data" is the separate label "chưa đánh giá được", never a number and never 0. Total 0-100 = sum(weight x level / 10) over evaluated criteria after redistribution. The SPEC gives no weights; all weights below, the 50/50 split and the 70/50 thresholds are still ASSUMED (design choice, no external source; the Boss has not approved them) and need approval before formal scoring (SPEC 5.1: proposed weights must be approved first).

## Weight rationale (all sums verified = 100, see "Check")
- Agent Part B (15/20/25/15/15/10): results quality and doing the right task weigh most because they are the direct outcome; stability least because it needs several tasks. ASSUMED.
- Agent A/B split: default 50/50, range 30-70; SPEC says not fixed for all Agents, so per-Agent proposal. ASSUMED.
- Agent Part A: weights come from the Specialist criteria file, not set here.
- Team (10/10/12/10/12/10/6/20/10): joint results 20 (SPEC: score rests on joint results); coordination and Leader 12 (the Team-only part); efficiency 6 because data is often missing. ASSUMED.
- Configuration (15/20/15/15/10/10/10/5): Skill fit 20 and structure 15 first; MCP necessity 15 per SPEC 7 emphasis; cost 5 because data is often missing. ASSUMED.

## Missing data
Criterion without evidence: "chưa đánh giá được" with reason; its weight is redistributed in proportion among evaluated ones; coverage = evaluated weight. Coverage under 70: "tạm tính". Under 50: no total. Thresholds ASSUMED. Never fill a guess.

## Independence
Three results (Agent, Team, configuration), each with its own evidence table. Team score is never the sum or average of Agent scores.

## Specialist criteria plug-in
Load from `specialists/approved/<x>/scoring-criteria.md`; record its version at run start. An updated version (SPEC 4.3) applies only to the next run; a run in progress keeps its pinned version, never changed because of a poor result. Specialist gives criteria, the Evaluator gives the score. Scope `agent` criteria are used only by the Agent Evaluator for that Agent's profession; scope `team` criteria only by the Team Evaluator, only for a Team target, as reference for T1-T9 (weights unchanged).

## Check
Weights computed: B 15+20+25+15+15+10=100; Team 10+10+12+10+12+10+6+20+10=100; Config 15+20+15+15+10+10+10+5=100. JSON load: PASSED (4 JSON files load, weights sum to 100; verified in results/meta-team-09-qa.md).
