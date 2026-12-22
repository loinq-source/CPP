"""Registry (installed.json) and ownership ledger. All writes are atomic."""
from __future__ import annotations

from .schema import load_schema, validate
from .utils import INSTANCE_ID, ManagerError, Paths, atomic_write_json, now_iso, read_json

STATES = {"NOT_INSTALLED", "STAGING", "INSTALLED", "INITIALIZING", "CONFIG_REQUIRED",
          "READY", "ERROR", "UPDATING", "UNINSTALLING"}


class Registry:
    def __init__(self, paths: Paths):
        self.p = paths

    def load(self) -> dict:
        data = read_json(self.p.installed_json, {"schema_version": 1, "instances": {}})
        errs = validate(data, load_schema("registry.schema.json"))
        if errs:
            raise ManagerError("REGISTRY_INVALID", "; ".join(errs))
        return data

    def get(self):
        return self.load()["instances"].get(INSTANCE_ID)

    def save(self, data: dict) -> None:
        errs = validate(data, load_schema("registry.schema.json"))
        if errs:
            raise ManagerError("REGISTRY_INVALID", "; ".join(errs))
        atomic_write_json(self.p.installed_json, data)

    def update(self, state: str, note: str = "", **fields) -> dict:
        if state not in STATES:
            raise ManagerError("BAD_STATE", state)
        data = self.load()
        inst = data["instances"].setdefault(INSTANCE_ID, {
            "id": "dev-factory", "scope": "public", "install_root": str(self.p.team), "history": [],
            "data_retained": False,
        })
        inst["state"] = state
        inst.update(fields)
        inst["history"].append({"at": now_iso(), "state": state, "note": note})
        self.save(data)
        return inst

    def restore(self, snapshot) -> None:
        """Put the registry back to a previously captured instance dict (or remove it)."""
        data = self.load()
        if snapshot is None:
            data["instances"].pop(INSTANCE_ID, None)
        else:
            data["instances"][INSTANCE_ID] = snapshot
        self.save(data)


class Ledger:
    def __init__(self, path):
        self.path = path

    def load(self) -> dict:
        return read_json(self.path, {"schema_version": 1, "instance": INSTANCE_ID, "releases": {},
                                     "owned_trees": [], "shortcuts": {}})

    def save(self, data: dict) -> None:
        atomic_write_json(self.path, data)
