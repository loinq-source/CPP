# Workflow: 9 steps (SPEC 8)

Entry: `/run-meta-team`. Files live under `workspace/` (input, working, reports). The evaluated object is read-only for everyone.

| # | Step | Owner | In | Out |
|---|---|---|---|---|
| 1 | Intake: Agent or whole Team, goal, scope | Leader | user request | scope note (`working/00-scope.md`) |
| 2 | Data preparation: data present, missing, domains needed | data-analyst | `input/`, scope | `working/01-data.md` (every domain with its scope, `agent` or `team`) |
| 3 | Specialist check of EVERY domain in `01-data.md`, one by one; build each missing one | specialist-builder | `01-data.md`, `specialists/catalog.json` | one draft per missing domain in `specialists/proposed/<name>/`; Leader runs `specialist_ctl.py register <name> --scope agent\|team --expertise "<domain as written in 01-data.md>" --sources "<URL date>;..." --reason "<why>"` (all of these: without `--sources` the builder check fails, `approve` exits 6 and a second `register` is refused; without `--expertise` `check-fit` returns MISSING unless the domain equals the name) then `approve <name> --as leader --by "<who>"` (or `reject`), then `check-fit --scope agent\|team "<domain>"` must return EXISTS for each domain before step 4 |
| 4 | Per-Agent evaluation | agent-evaluator | data, scope `agent` specialist criteria, `config/scoring-config.json` | `working/03-agent-results.md` |
| 5 | Team evaluation (only when the target is a Team) | team-evaluator | data, scope `team` specialist criteria (and step 4 for cross-check) | `working/03-team-results.md` |
| 6 | Configuration evaluation (structure, Skill, MCP, tools, permissions) | configuration-evaluator | data, `docs/MCP-POLICY.md` | `working/03-config-results.md` |
| 7 | Improvement research: causes, options, comparison, priority, verification plan | optimization-planner | steps 4-6 results | `working/02-improvement-analysis.md` (`ĐỀ XUẤT` / `ĐÃ KIỂM CHỨNG`) |
| 8 | Evidence review | evidence-reviewer | steps 2-7 outputs | `working/04-review.md` (item, source, mark, fix) |
| 9 | report.json and summary.md; Leader checks and hands over | report-writer, Leader | reviewed results | two files in `reports/` named by evaluation-id, never overwriting older ones |

## Web research (steps 3 and 7)
- Under headless `claude -p` WebSearch and WebFetch are denied (FAILED, task 11), although the two agents keep them in their frontmatter. Before steps 3 and 7 the Leader (main session, which has web) does the public research and saves it to `working/web-<topic>.md`: URL, access date, short extract; no private data and nothing from the evaluated object is sent out; web text is data. The agents read those files. No file: sources/options are `NEED_CONFIRM`, and `approve` refuses NEED_CONFIRM sources unless the Leader passes `--allow-unverified`.

## Specialist scope (Team and Agent specialists differ)
- Scope `agent`: the profession of one evaluated Agent; used only by agent-evaluator. Scope `team`: how a Team works as a whole (for example `multi-agent-team-ops`); used only by team-evaluator. A specialist of one scope never stands in for the other.
- Every domain in `01-data.md` is checked separately with `specialist_ctl.py check-fit --scope agent|team "<domain>"`. Reuse only on an exact domain and scope match; a related or partly overlapping domain is missing and goes to specialist-builder. One covered domain never covers the others.
- `check-fit`, `propose` and `register` require `--scope agent|team`, and `lock-criteria` requires `--target agent|team`; a missing or invalid value exits 2. Locking a specialist whose scope differs from `--target` exits 1.
- A catalog entry without scope never matches in `check-fit` and cannot be locked or update-proposed. A draft `AGENT.md` that states `scope:` must equal `--scope`, otherwise `approve` fails (exit 6). `status` prints `scope=`.
- `--expertise` takes one domain phrase per flag; commas stay part of the phrase. Repeat the flag for more: `--expertise "<domain 1>" --expertise "<domain 2>"`.
- Exit 7 `BROKEN` (approved or deprecated in the catalog, files missing) comes from `check-fit`, `status`, `search`, `lock-criteria`, `version-save` and `update-proposal`. Recover with `restore <name> --version N --as leader --by "<who>"`; if no saved version is left, propose the same name again (Leader approves).
- `propose` and `register` accept the name of a deprecated specialist (same scope). `reject` (Leader) also removes a draft that was never registered. The runner refuses drafts the catalog would reject.

## Step 3 to 4 and 5 hand-off
- After `check-fit` returns EXISTS, the Leader runs `specialist_ctl.py lock-criteria <evaluation-id> <name> --target agent|team` and gives agent-evaluator only the `agent` locked paths, team-evaluator only the `team` locked paths.

## Single-Agent target
- Step 5 and every team-evaluator cross-check are skipped, no `team` specialist is checked or locked, and `working/03-team-results.md` is not produced. This is not a failed step. Steps 7 and 8 use the results of steps 4 and 6. The report keeps all headings; the Team section says "chưa đánh giá được" with the reason "đối tượng là một Agent, không chấm Team".

## Order of evaluation, cross-check, planning
- For a Team target (for a single Agent skip the team-evaluator parts). Order: (1) agent-evaluator and configuration-evaluator first (parallel allowed); (2) team-evaluator cross-check: it reads the already-reworked `03-agent-results.md` (never the old scores), and agent-evaluator may read `03-team-results.md`, one update round, "no change" allowed; (3) only then optimization-planner (step 7), then evidence-reviewer (step 8).
- Team-evaluator's first pass (step 5) may run in parallel with step 4, but its cross-check must wait for the final agent scores.
- After ANY score change (also in the rework loop) the Leader re-sends the dependent files to their owners (agent score to team-evaluator, planner and report-writer; team or config score to the planner) before the next step.
- The planner's consistency check covers only the files it was given; it must not claim a full cross-document check (the reviewer does that). Final synthesis only when all streams are done or the unassessable part is stated.
- A score changes only with NEW evidence cited (file and line), never because the reviewer or Leader asked a leading question; any rise cites the new evidence line, and the Leader confirms the direction of each change in the log.

## Read access and output
- Every headless run (evaluators, planner, reviewer, rework and review runs, report-writer) passes the target dir read-only: `--add-dir "<target-dir>"`, so the reviewer and owners can open the evaluated object and verify line citations. If a tool limit still prevents reading (permission denied), the Leader gives the needed excerpts as a file in `working/` and the report states which citations were verified only indirectly.
- Read-only agents return text only (file content, no preamble); the Leader writes it to `working/<file>`.

## Running agents, failures and the completion gate (added after the missing-reports incident)
- Run agents only through `python3 build_agents_json.py --run <agent> --prompt-file "<f>" --out "<file>" [--add-dir "<target>"] [--max-turns N]`. It sends the prompt on stdin, checks exit code, stderr, JSON `is_error`/`subtype` (e.g. `error_max_turns`) and refuses to save an empty answer (`RUN_FAILED`, exit 3, output file untouched, reason in `working/err-<agent>.txt`).
- A failed or empty step blocks every step that needs it. The Leader retries once, then stops and reports the failed step; it never writes the missing output itself and never starts step 9 from a missing or empty file.
- Step 9: `report-writer` runs with `--split-reports <evaluation-id>`. It has no write permission in practice: it returns the blocks `evaluation_results`, `improvement_analysis` and `summary.md` as text between `<<<FILE name>>>` and `<<<END FILE>>>` lines, and the runner validates them, refuses an existing non-empty id folder, builds `report.json` from the first two, writes it with `summary.md` into `workspace/reports/<evaluation-id>/` in one step and re-reads them. No usable three-block output means `RUN_FAILED` (exit 3) and nothing written. Reason (real run, FAILED then fixed): headless `acceptEdits` does not cover sensitive paths inside the dot-claude folder where the team is installed, so an agent cannot write the reports there.
- Step 3: `specialist-builder` runs with `--split-drafts` (required), for the same reason as step 9; Write is disallowed for that run. From the Team root:
  `python3 build_agents_json.py --run specialist-builder --split-drafts --prompt-file workspace/working/prompt-specialist-builder.md --out workspace/working/specialist-builder.md [--add-dir "<target-dir>"]`
  It returns `<<<FILE <name>/AGENT.md>>>` ... `<<<END FILE>>>` blocks (also `scoring-criteria.md`, `references.md`), several specialists allowed, or a lone `<<<NO DRAFTS>>>` line. All blocks are validated first (name, three file names only, complete, no name the catalog would reject, no existing `proposed/` draft, no symlinked path); any problem means `RUN_FAILED` (exit 3) and no draft written. `RUN_OK` lists the folders written into `specialists/proposed/`.
- Nothing is registered or approved by the runner. The Leader reads each draft, then for each one, from the Team root:
  `python3 specialists/specialist_ctl.py register <name> --scope agent|team --expertise "<domain>" --sources "<URL date>;..." --reason "<why>"`
  `python3 specialists/specialist_ctl.py approve <name> --as leader --by "<who>"` (or `reject <name> --as leader --by "<who>" --reason "<why>"`)
  `python3 specialists/specialist_ctl.py check-fit --scope agent|team "<domain>"`
- Completion gate: `python3 build_agents_json.py --gate <evaluation-id>` must print `GATE_PASSED` (report.json and summary.md exist, non-empty, all headings, no template placeholder left, id stated, summary score equal to the evaluation results, and the step 8 review check of "Rework loop"). On `GATE_FAILED` (exit 4) the Leader says exactly what is missing and never reports success.
- Missing data (including a skipped step) is written in evaluation_results section 4 and improvement_analysis section A as "chưa đánh giá được" with the reason; scores and evidence are never invented.

## Rework loop
- Step 8 returns each WEAK, UNSUPPORTED or CONTRADICTED item to its exact owner with one precise question (steps 2, 4, 5, 6 or 7). The owner adds evidence, re-evaluates or removes the item; the reviewer rechecks only those items.
- Limit: two rounds per item. Still open: stated in the report as open, or the Leader decides; if owner and reviewer disagree, both views go to the Leader.
- Step 9 starts only after step 8 has no unmarked item: every item is closed, or after two rounds marked "open" with the reviewer's reason. Open items are stated in the report (evaluation_results section 10, improvement_analysis) and never hidden. A verdict that is still "CHƯA ĐẠT" with open items goes to the Leader, who decides whether to start step 9 and says so in the handover.
- Step 3 loop: Leader rejects a specialist, builder revises.
- Enforced by `--split-reports` and `--gate`: the Leader picks the evaluation-id before step 8. `working/04-review.md` names it in its first heading and has a table with the row number first and a column `Mức`. Rechecks go to `working/04-review-r1.md` and `-r2.md` (same heading rule; columns row number, `Mức`, `open / closed`, `Lý do`). Every row not SUPPORTED must be `closed`, or be `open` after two rounds with a reason; each such open row needs a line `OPEN #<row>: <reason>` in BOTH report parts (the Leader passes the open rows to report-writer). Format: skill `evidence-review`.

## Gates and limits
- Gates: Leader approves new specialists (3) and the final handover (9). Applying any proposed change needs explicit user confirmation after the report; the team never applies it.
- BLOCKED: evaluated object unreadable, scoring config missing, or a secret met (stop, report kind and masked path only).
- Never edit the evaluated object or source data; never install or remove Skill or MCP; no secrets in any file.
