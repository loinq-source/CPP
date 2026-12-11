# Architecture

```
Installer (main)                    Persistent Manager (~/.claude/agent-team/manager)
 install.sh -> setup.sh -> setup/    registry + ownership ledger + journal/lock
   menu (vi/en/ja)  ───────────────► install / update / repair / rollback / uninstall / launch / broker
 bundles/dev-factory (generated)     verifies digest + structure BEFORE anything is copied
 bundle.lock.json (digest pin)
                                    Factory release (~/.claude/agent-team/teams/dev-factory/releases/<ver>)
                                     1 Main Session (CLAUDE.md + config/team-lead.md) + 7 teammates + 11 skills
                                     runtime/<key>/.venv   profiles/<key>/{inventory,settings}.json
                                     data/ backups/ (kept on uninstall by default)
```

- **Leader is the Main Session**, never an Agent: no `agents/leader/`, no `leader` in the manifest. Enforced in `manager/bundle.py` and `validate_team.py`.
- **Transactions:** every created path is journaled; failure rolls back exactly those paths; a stale journal is recovered on the next run. Per-instance lock; no silent lock breaking.
- **Ownership:** uninstall/repair act only on files in the ledger with matching hashes; user-modified files are conflicts and are kept.
- **Profile compiler:** produces an inventory + ACL map and a hooks `settings.json` passed via `--settings`; it never edits the user's `settings.json`. Runtime discovery/ACL is NOT verified (P0 PoC).
- **States:** `READY` only when every required check is `PASSED` with evidence; otherwise `CONFIG_REQUIRED` / `ERROR`.
- Generated Teams are independent sources; the Factory never links into them and they never link back.
