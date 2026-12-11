# Update, repair, rollback

- **Update** (`agent-team update dev-factory --bundle … --lock …`): verifies the new bundle, refuses same/older versions (no downgrade) and running sessions, shows added/removed/changed files, stages next to the old release, builds a new runtime and profile, runs checks. The active pointer moves only if the result is not worse than the current state; otherwise everything created is rolled back and the old release stays active. `data/` is never overwritten; `data/config` is copied to `backups/` first.
- **Rollback**: switches back to the kept previous release after a preview; data is untouched.
- **Repair**: restores files that are MISSING from the pinned release and rebuilds the runtime/profile. Files whose hash differs are reported as conflicts and kept. A stale lock is only cleared with an explicit confirmation.
- There is no `git pull` inside the install and no update from `HEAD`.
