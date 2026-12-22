# Team scoring (SPEC 5.2)

One result for the whole Team, its own criteria T1-T9 (`scoring-config.json`, sum 100).

## Rules
- Only when the target is a Team. Specialist criteria of scope `team` only (never `agent`); they inform the judgement of T1-T9 and do not change criteria or weights.
- Evidence must be about joint work and joint results: workflow files, handoffs, logs, deliverables, how failures and changed requirements were handled.
- Never add or average Agent scores. Never read an Agent score as Team evidence of a criterion; Agent results may only be used to cross-check remarks, and that is written as a remark, not a number.
- T7 (time and resources) only with measured data; otherwise "chưa đánh giá được", weight redistributed.
- Possible to run in parallel with Agent scoring (SPEC step 4-5). Final merge only when both streams are done or the unscored parts are stated.
- Strong Agents with a poor handoff process still give a low T4: score what the evidence shows.
- Level, evidence, strengths, weaknesses per criterion; coverage and "tạm tính" rules as in SKILL.md.
