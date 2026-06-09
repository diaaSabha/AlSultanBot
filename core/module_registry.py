"""Module registry helpers."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_module_registry(path: str | Path = "config/module_registry.json") -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        registry = json.load(handle)
    required = {"active_modules", "research_only_modules", "frozen_legacy_concepts", "forbidden_shortcuts"}
    missing = required.difference(registry)
    if missing:
        raise ValueError("module registry missing keys: " + ", ".join(sorted(missing)))
    return registry
