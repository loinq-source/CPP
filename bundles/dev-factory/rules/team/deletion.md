# Rule: deleting files (R06 §16.2)

Never delete directly (no `rm`, `git clean`, scripts, MCP). Ask the delete broker, which classifies the request:

| Level | Examples | Who approves |
|---|---|---|
| P0 | secrets, anything outside the workspace, `~/.claude`, Manager files | nobody in an Agent session: denied |
| P1 | source, config, manifests, Skills/Agents/Rules/Hooks, data, backups, git-tracked files, anything unclear | the user only |
| P2 | verified regenerable temp artifacts of this job (provenance recorded, untouched, untracked, no secrets) | Main Session via the broker |

Teammates may only propose a deletion. A folder or batch takes the highest level of its contents. File names such as `tests/`, `test_*.py`, `fixtures/` or `*.log` are NOT automatically P2. When unsure, treat as P1.
Deletions go to quarantine and can be restored; report the operation id.
