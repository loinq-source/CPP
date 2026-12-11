# Architecture

```
Installer (main)                    Persistent Manager (~/.claude/agent-team/manager)
 install.sh -> setup.sh -> setup/    registry + ownership ledger + journal/lock
   menu (vi/en/ja)  ───────────────► install / update / repair / rollback / uninstall / launch / broker
 bundles/dev-factory (generated)     verifies digest + structure BEFORE anything is copied
 bundle.lock.json (digest pin)
                                    Factory release (~/.claude/agent-team/teams/dev-factory/releases/<ver>)
                                     1 Main Session (CLAUDE.md + .claude/skills/run-team) + 7 teammates + 11 skills
                                     runtime/<key>/.venv   profiles/<key>/{inventory,settings}.json
                                     data/ backups/ (kept on uninstall by default)
```

- **Leader is the Main Session**, never an Agent: no leader agent file, no `leader` in the manifest. Enforced in `manager/bundle.py` and `validate_team.py`.
- **Transactions:** every created path is journaled; failure rolls back exactly those paths; a stale journal is recovered on the next run. Per-instance lock; no silent lock breaking.
- **Ownership:** uninstall/repair act only on files in the ledger with matching hashes; user-modified files are conflicts and are kept.
- **Profile compiler:** produces an inventory + ACL map and a hooks `settings.json` passed via `--settings`; it never edits the user's `settings.json`. Runtime discovery/ACL is NOT verified (P0 PoC).
- **States:** `READY` only when every required check is `PASSED` with evidence; otherwise `CONFIG_REQUIRED` / `ERROR`.
- Generated Teams are independent sources; the Factory never links into them and they never link back.

## Team folder layout (CCP style)
The Factory source is a project folder run directly with `./run-team.sh`:
`CLAUDE.md` (team rules), `.claude/agents/<role>.md` (7 teammates; frontmatter `tools`, `skills`, `model`, `color`),
`.claude/skills/<skill>/SKILL.md` (flat; `run-team` = the lead's process, `disable-model-invocation: true`),
`.claude/team.settings.json` (Agent Teams flag, permissions allow/ask/deny, hooks), `.claude/hooks/` (path/bash guards,
audit log, `check_deliverable.py` quality gate on `TaskCompleted`/`TeammateIdle`), `.claude/languages/{vi,en,ja}.md`,
`context/` (security, deletion, reporting), `results/` (the only writable output, gitignored).
`agent-team start dev-factory --workspace W` copies the verified release into `W/dev-factory/` (never overwrites; an existing
folder is reused only if its critical files equal the release) and runs `run-team.sh` there with the Manager token.
Note: per the Claude Code docs, the `skills:` field of a teammate definition is NOT applied to teammates (they load skills from project/user settings),
so per-role skill ACL is a convention checked by tests, not an enforced boundary.
