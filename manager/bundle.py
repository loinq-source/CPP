"""Bundle verification (SET-01/02/03). Runs BEFORE any bundle code is executed or installed."""
from __future__ import annotations

import json
from pathlib import Path

from .schema import load_schema, validate
from .security import is_secret_name
from .utils import ManagerError, UnsafeTree, digest_of, tree_manifest

FACTORY_TEAMMATES = {
    "research-agent", "skill-engineer", "team-architect", "backend-engineer",
    "frontend-engineer", "qa-validator", "release-engineer", "dispatcher", "mcp-curator", "staff-creator",
}


class BundleError(ManagerError):
    pass


def parse_frontmatter(text: str):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            out = {}
            for ln in lines[1:i]:
                if ":" in ln and not ln.lstrip().startswith("#"):
                    k, v = ln.split(":", 1)
                    out[k.strip()] = v.strip().strip('"').strip("'")
            return out
    return None


def load_lock(lock_path: Path) -> dict:
    try:
        lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BundleError("LOCK_MISSING", "bundle.lock.json not found")
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise BundleError("LOCK_INVALID", f"bundle.lock.json is not valid JSON: {e}")
    errs = validate(lock, load_schema("bundle.schema.json"))
    if errs:
        raise BundleError("LOCK_INVALID", "; ".join(errs))
    return lock


def check_factory_structure(root: Path, manifest: dict) -> None:
    """Hard structural rules of R06 §5 / §23.4 (LEAD-01, LEAD-02, FAC-01), CCP-style project folder."""
    if not (root / "CLAUDE.md").is_file():
        raise BundleError("NO_LEAD_INSTRUCTIONS", "CLAUDE.md (Main Session) missing")
    if not (root / ".claude" / "skills" / "run-team" / "SKILL.md").is_file():
        raise BundleError("NO_LEAD_CONFIG", ".claude/skills/run-team/SKILL.md missing")
    if not (root / ".claude" / "team.settings.json").is_file():
        raise BundleError("NO_TEAM_SETTINGS", ".claude/team.settings.json missing")
    agents_dir = root / ".claude" / "agents"
    if not agents_dir.is_dir():
        raise BundleError("NO_AGENTS", ".claude/agents missing")
    names = {f.stem for f in agents_dir.glob("*.md") if f.is_file()}
    for name in names:
        if "leader" in name.lower():
            raise BundleError("LEADER_FORBIDDEN", f".claude/agents/{name}.md is forbidden")
    ids = [a["id"] for a in manifest["agents"]]
    if any("leader" in i.lower() for i in ids):
        raise BundleError("LEADER_FORBIDDEN", "leader listed in manifest.agents")
    if len(set(ids)) != len(ids) or set(ids) != names:
        raise BundleError("MANIFEST_MISMATCH", f"manifest agents differ from .claude/agents: {sorted(set(ids) ^ names)}")
    if manifest["kind"] == "factory":
        if manifest["id"] != "dev-factory" or set(ids) != FACTORY_TEAMMATES or len(ids) != 10:
            raise BundleError("FACTORY_ROLES", "factory must have exactly the 10 defined teammates")
    for i in ids:
        fm = parse_frontmatter((agents_dir / f"{i}.md").read_text(encoding="utf-8"))
        if not fm or fm.get("name") != i or not fm.get("description"):
            raise BundleError("AGENT_INVALID", f".claude/agents/{i}.md missing or bad frontmatter")


def verify_bundle(bundle_root, lock_path, bundle_id: str = "dev-factory", allow_unsigned: bool = False) -> dict:
    root = Path(bundle_root)
    if not root.is_dir():
        raise BundleError("BUNDLE_MISSING", f"bundle directory not found: {root}")
    lock = load_lock(lock_path)
    entry = next((b for b in lock["bundles"] if b["id"] == bundle_id), None)
    if entry is None:
        raise BundleError("BUNDLE_NOT_IN_LOCK", f"{bundle_id} is not pinned in bundle.lock.json")
    try:
        files = tree_manifest(root)
    except UnsafeTree as e:
        raise BundleError(e.code, e.message)
    for rel in files:
        if is_secret_name(Path(rel).name):
            raise BundleError("SECRET_FILE", f"secret-like file in bundle: {rel}")
    digest = digest_of(files)
    if digest != entry["digest"]:
        raise BundleError("DIGEST_MISMATCH", "bundle content does not match the pinned digest")
    if "manifest.json" not in files:
        raise BundleError("NO_MANIFEST", "manifest.json missing")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    errs = validate(manifest, load_schema("manifest.schema.json"))
    if errs:
        raise BundleError("MANIFEST_INVALID", "; ".join(errs))
    if manifest["id"] != bundle_id or manifest["version"] != entry["version"]:
        raise BundleError("MANIFEST_LOCK_MISMATCH", "manifest id/version differ from bundle.lock.json")
    if "run-team.sh" not in files:
        raise BundleError("NO_ENTRYPOINT", "run-team.sh missing in package")
    check_factory_structure(root, manifest)
    sig = entry.get("signature", {})
    if sig.get("status") != "verified":
        # No trust root is defined yet (R06 §24.3), so a signature can never be 'verified' here.
        if not allow_unsigned:
            raise BundleError("SIGNATURE_UNVERIFIED",
                              "bundle is not signed/verified; use --allow-unsigned only for development bundles")
        sig_state = "UNSIGNED_ALLOWED"
    else:
        sig_state = "VERIFIED_CLAIM_ONLY"
    return {"id": bundle_id, "version": entry["version"], "digest": digest, "files": files,
            "signature": sig_state, "manifest": manifest}
