# Scoring criteria: <specialist-name>

Professional criteria and evidence cues, not scores. The Agent Evaluator decides the score.

Scope: `<agent|team>` (exactly one; `agent` = the profession of one Agent, `team` = how a Team works as a whole).

## Competencies and criteria
Weights are proposals; they must sum to 100. Scope `agent`: they are Part A of agent scoring, rescaled by the evaluator if some criteria cannot be scored. Scope `team`: they only show priority; the Team score keeps T1-T9 of `config/scoring-config.json`. The Leader approves them with the Specialist.

| ID | Competency | Weight (sum 100) | What good looks like | Evidence to look for | Common mistakes |
|----|------------|------------------|----------------------|----------------------|-----------------|
| C1 | <name> | <number> | <observable description> | <file/behaviour/test> | <typical error> |
| Total | | 100 | | | |

## Levels
- Meets: <describe>
- Partly meets: <describe>
- Does not meet: <describe>

## Missing-data rule
If evidence for a criterion is missing, say "no evidence" and the evaluator labels it "chưa đánh giá được"; do not infer or invent. Indirect evidence follows skill `scoring` step 3b (cap level 5, flagged "gián tiếp").
