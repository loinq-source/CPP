"""Path and workspace policy (R06 §16.1). Pure checks; OS-level sandboxing is NOT provided here."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from .utils import ManagerError, Paths

SECRET_NAME_RE = re.compile(
    r"(^\.env(\..*)?$|\.env$|\.pem$|\.key$|\.p12$|\.pfx$|\.kdbx$|^id_rsa$|^id_ed25519$|^\.npmrc$|^\.pypirc$)",
    re.IGNORECASE,
)


class PolicyError(ManagerError):
    pass


def is_secret_name(name: str) -> bool:
    return SECRET_NAME_RE.search(name) is not None


def _real(p) -> Path:
    return Path(os.path.realpath(p))


def check_install_target(home: Path, environ=None) -> Paths:
    """Validate that ~/.claude/agent-team is a safe, owned install target (SET-05, HOME-02, HOME-03)."""
    environ = os.environ if environ is None else environ
    home_real = _real(home)
    if not home_real.is_dir():
        raise PolicyError("HOME_INVALID", f"home is not a directory: {home_real}")
    if sys.platform == "darwin":
        parts = home_real.parts
        if len(parts) < 3 or parts[:2] != ("/", "Users"):
            raise PolicyError("HOME_INVALID", "home must be /Users/<current-user> on macOS")
    claude = home_real / ".claude"
    env_dir = environ.get("CLAUDE_CONFIG_DIR")
    if env_dir and _real(env_dir) != _real(claude):
        raise PolicyError("CONFIG_DIR_CONFLICT",
                          "CLAUDE_CONFIG_DIR points elsewhere; resolve it yourself (not changed automatically)")
    if claude.is_symlink():
        raise PolicyError("CLAUDE_DIR_SYMLINK", "~/.claude is a symlink; refusing to install through it")
    root = claude / "agent-team"
    if root.is_symlink():
        raise PolicyError("ROOT_SYMLINK", "~/.claude/agent-team is a symlink")
    if root.exists() and not root.is_dir():
        raise PolicyError("ROOT_NOT_DIR", "~/.claude/agent-team exists and is not a directory")
    if home_real not in _real(root).parents:
        raise PolicyError("ROOT_ESCAPES_HOME", "install root resolves outside home")
    return Paths(home_real)


def validate_workspace(workspace, home: Path) -> Path:
    """WORKSPACE_REAL must be an existing directory strictly inside HOME_REAL, not ~/.claude (SEC-08)."""
    home_real = _real(home)
    ws = Path(workspace)
    if not ws.exists() or not ws.is_dir():
        raise PolicyError("WORKSPACE_MISSING", f"workspace does not exist: {ws}")
    ws_real = _real(ws)
    if ws_real == home_real:
        raise PolicyError("WORKSPACE_IS_HOME", "workspace must not be the home directory")
    if home_real not in ws_real.parents:
        raise PolicyError("WORKSPACE_OUTSIDE_HOME", "workspace must be inside the current user's home")
    claude_real = _real(home_real / ".claude")
    if ws_real == claude_real or claude_real in ws_real.parents:
        raise PolicyError("WORKSPACE_IN_CLAUDE", "workspace must not be inside ~/.claude")
    if hasattr(os, "getuid") and ws_real.stat().st_uid != os.getuid():
        raise PolicyError("WORKSPACE_OWNER", "workspace is not owned by the current user")
    return ws_real


def safe_relative(rel: str) -> str:
    """Reject absolute paths and traversal in manifest/ledger relative paths."""
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or rel.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", rel):
        raise PolicyError("PATH_TRAVERSAL", f"unsafe relative path: {rel}")
    return rel


def under(child: Path, parent: Path) -> bool:
    c, p = _real(child), _real(parent)
    return c == p or p in c.parents
