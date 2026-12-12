# Uninstall

Three independent operations:

| Operation | Removes | Keeps |
|---|---|---|
| Remove installer (menu: Uninstall > installer, or Manage shortcut for the Team) | the Setup bundle directory only | Manager, Factory, generated Teams |
| Uninstall Factory (`agent-team uninstall dev-factory`) | releases, runtime, models, profiles, active pointer, owned shortcut (by ledger + hash) | `data/`, `backups/`, Manager, adapter skill, `~/.claude` config, generated Teams |
| `--purge` | additionally `data/` and `backups/` of the Factory, after a second, separate confirmation | still keeps generated Teams and source you were handed |

Files you edited after install are conflicts: they are kept and listed. Running sessions block uninstall. Registry becomes `NOT_INSTALLED` with `data_retained`; a later install detects old data and asks whether to reuse it or keep it separate.
