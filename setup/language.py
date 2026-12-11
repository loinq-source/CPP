"""Locale selection and string lookup (vi / en / ja)."""
from __future__ import annotations

import json
from pathlib import Path

LOCALES = {"1": ("vi", "Tiếng Việt"), "2": ("en", "English"), "3": ("ja", "日本語")}


def load_strings(root: Path, code: str) -> dict:
    with open(Path(root) / "locales" / f"{code}.json", "r", encoding="utf-8") as f:
        return json.load(f)


def choose_locale(inp=input, out=print) -> str:
    while True:
        out("Language / Ngôn ngữ / 言語:")
        for k, (_, name) in LOCALES.items():
            out(f"  [{k}] {name}")
        c = inp("> ").strip()
        if c in LOCALES:
            return LOCALES[c][0]
        out("Invalid choice.")
