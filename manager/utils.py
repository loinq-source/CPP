"""Shared helpers: paths, hashing, atomic writes, instance lock, transaction journal."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

INSTANCE_ID = "public:dev-factory"  # internal registry label for the user-level Factory
TEAM_ID = "dev-factory"


class ManagerError(Exception):
    """Base error with a stable machine code."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class UnsafeTree(ManagerError):
    pass


class LockError(ManagerError):
    pass


def pid_alive(pid) -> bool:
    """True when a process with this id exists. Used to tell a running team session from a record left behind by a closed window."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259     # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_txid() -> str:
    return uuid.uuid4().hex[:12]


class Paths:
    """All locations owned by the Manager under <home>/.claude/agent-team."""

    def __init__(self, home: Path):
        self.home = Path(home)
        self.claude = self.home / ".claude"
        self.root = self.claude / "agent-team"
        self.manager = self.root / "manager"
        self.registry_dir = self.root / "registry"
        self.installed_json = self.registry_dir / "installed.json"
        self.ownership_dir = self.registry_dir / "ownership"
        self.ledger = self.ownership_dir / "public-dev-factory.json"
        self.manager_ledger = self.ownership_dir / "manager.json"
        self.config = self.root / "config"
        self.locks = self.root / "locks"
        self.logs = self.root / "logs"
        self.team = self.root / "teams" / TEAM_ID
        self.releases = self.team / "releases"
        self.runtime = self.team / "runtime"
        self.models = self.root / "models"                          # voice packs shared by every team (downloaded once): models/voice-vi, models/voice-ja
        self.legacy_models = self.team / "models"                   # where older installs put them (teams/dev-factory/models); still read, removed on uninstall
        self.profiles = self.team / "profiles"
        self.data = self.team / "data"
        self.backups = self.team / "backups"
        self.active_json = self.team / "active.json"
        self.adapter_dir = self.claude / "skills" / "agent-team"
        self.run_skill_dir = self.claude / "skills" / "run-team"      # global /run-team: opens the team from any folder
        self.runteam_skill_dir = self.claude / "skills" / "runteam"   # global /runteam --<id>: opens a team the Factory generated
        self.lock_file = self.locks / "dev-factory.lock"
        self.journal_file = self.locks / "dev-factory.journal.json"

    def cli(self) -> Path:
        return self.manager / "bin" / "agent-team"


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def tree_manifest(root: Path) -> dict[str, str]:
    """rel-posix-path -> sha256 for every regular file. Rejects symlinks and non-regular files."""
    root = Path(root)
    out: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dp = Path(dirpath)
        for d in list(dirnames):
            if (dp / d).is_symlink():
                raise UnsafeTree("SYMLINK", f"symlink not allowed: {(dp / d).relative_to(root).as_posix()}")
        for f in filenames:
            p = dp / f
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                raise UnsafeTree("SYMLINK", f"symlink not allowed: {rel}")
            if not p.is_file():
                raise UnsafeTree("NOT_REGULAR", f"not a regular file: {rel}")
            if ".." in Path(rel).parts:
                raise UnsafeTree("TRAVERSAL", f"path traversal: {rel}")
            out[rel] = sha256_file(p)
    return dict(sorted(out.items()))


def digest_of(manifest: dict[str, str]) -> str:
    h = hashlib.sha256()
    for rel, sha in sorted(manifest.items()):
        h.update(f"{rel}\0{sha}\n".encode("utf-8"))
    return h.hexdigest()


def read_json(path: Path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def atomic_write_bytes(path: Path, data: bytes, mode: int | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp-{uuid.uuid4().hex[:8]}")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def atomic_write_text(path: Path, text: str, mode: int | None = None) -> None:
    atomic_write_bytes(path, text.encode("utf-8"), mode)


def atomic_write_json(path: Path, obj) -> None:
    atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


@contextlib.contextmanager
def instance_lock(lock_file: Path, txid: str, op: str):
    """Exclusive per-instance lock. A leftover lock is never broken silently."""
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(lock_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise LockError("LOCKED", f"instance is locked by another operation ({lock_file.name}); "
                                  "run 'agent-team repair dev-factory' to inspect a stale lock")
    try:
        os.write(fd, json.dumps({"txid": txid, "op": op, "since": now_iso()}).encode())
        os.close(fd)
        yield
    finally:
        with contextlib.suppress(FileNotFoundError):
            lock_file.unlink()


class Journal:
    """Records every path a transaction creates so a crash/failure can be rolled back precisely."""

    def __init__(self, path: Path, txid: str, op: str):
        self.path = Path(path)
        self.data = {"txid": txid, "op": op, "status": "in-progress", "created": [], "started": now_iso()}
        self._flush()

    def _flush(self):
        atomic_write_json(self.path, self.data)

    def add(self, p: Path) -> None:
        self.data["created"].append(str(p))
        self._flush()

    def commit(self) -> None:
        self.data["status"] = "committed"
        self.data["finished"] = now_iso()
        self._flush()

    def rollback(self, allowed_root: Path) -> list[str]:
        """Remove only paths created by this tx and located under allowed_root."""
        removed = []
        allowed = Path(os.path.realpath(allowed_root))
        for s in reversed(self.data["created"]):
            p = Path(s)
            if not (p.exists() or p.is_symlink()):
                continue
            rp = Path(os.path.realpath(p.parent)) / p.name
            if allowed not in rp.parents:
                continue
            if p.is_symlink() or p.is_file():
                p.unlink()
            else:
                shutil.rmtree(p)
            removed.append(s)
        self.data["status"] = "rolled-back"
        self.data["finished"] = now_iso()
        self._flush()
        return removed


def recover_stale_journal(paths: Paths) -> list[str]:
    """If a previous transaction died mid-flight (journal in-progress, no lock), roll it back."""
    j = read_json(paths.journal_file)
    if not j or j.get("status") != "in-progress" or paths.lock_file.exists():
        return []
    jr = Journal.__new__(Journal)
    jr.path = paths.journal_file
    jr.data = j
    return jr.rollback(paths.root)


# ---------------------------------------------------------------- platform helpers (Windows support)

def find_bash(environ=None) -> str | None:
    """Return the bash to run run-team.sh with. On Windows that must be Git for Windows' bash:
    the `bash.exe` in System32 is the WSL launcher and is deliberately never used."""
    if sys.platform != "win32":
        return "bash"
    env = os.environ if environ is None else environ

    def ok(p: Path) -> bool:
        return p.is_file() and "system32" not in str(p).lower() and "windowsapps" not in str(p).lower()

    explicit = env.get("AGENT_TEAM_BASH")
    if explicit:
        return str(Path(explicit)) if ok(Path(explicit)) else None
    roots: list[Path] = []
    git = shutil.which("git", path=env.get("PATH"))
    if git:
        g = Path(git).resolve()
        roots += [g.parents[i] for i in range(min(3, len(g.parents)))]
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        if env.get(var):
            roots.append(Path(env[var]) / "Git")
            roots.append(Path(env[var]) / "Programs" / "Git")
    for r in roots:
        for rel in ("bin/bash.exe", "usr/bin/bash.exe"):
            if ok(r / rel):
                return str(r / rel)
    return None


def manager_cli_command(manager_dir: Path) -> list[str]:
    """Argv prefix that runs the installed Manager CLI on this platform."""
    if sys.platform == "win32":
        return ["cmd.exe", "/c", str(manager_dir / "bin" / "agent-team.cmd")]
    return ["bash", str(manager_dir / "bin" / "agent-team")]


OS_JUNK = {".DS_Store", "Thumbs.db", "desktop.ini", "Icon\r"}


def os_junk(p: Path) -> bool:
    """A file the operating system drops in a folder someone opened (Finder, Explorer): never part of a release."""
    return p.name in OS_JUNK or p.name.startswith("._")


def clear_os_junk(d: Path) -> int:
    """Remove only the OS junk files inside d (so a release folder that holds nothing else can be removed or reused). Returns how many."""
    n = 0
    if d.is_dir() and not d.is_symlink():
        for p in d.rglob("*"):
            if p.is_file() and not p.is_symlink() and os_junk(p):
                p.unlink()
                n += 1
    return n
