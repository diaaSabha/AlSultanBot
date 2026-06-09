from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Dict

from research.market_state_constants import REQUIRED_DEPENDENCIES


@dataclass(frozen=True)
class DependencyCheck:
    passed: bool
    missing: Dict[str, str]


def require_exact_dependencies() -> DependencyCheck:
    missing: Dict[str, str] = {}
    for module_name, required_object in REQUIRED_DEPENDENCIES.items():
        try:
            importlib.import_module(module_name)
        except Exception as exc:
            missing[module_name] = f"{required_object} is required and no fallback is allowed: {exc}"
    if missing:
        message = "Missing required Market State Engine dependencies:\n" + "\n".join(
            f"- {module}: {reason}" for module, reason in missing.items()
        ) + "\nInstall with: python -m pip install -r requirements-market-state-engine.txt"
        raise RuntimeError(message)
    return DependencyCheck(passed=True, missing={})
