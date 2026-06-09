"""Clean full rebuild diagnostics."""
from __future__ import annotations

import json
from pathlib import Path

from core.governance import GovernanceState
from core.module_registry import load_module_registry


def run_diagnostics() -> dict[str, object]:
    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
    GovernanceState(**settings["governance"]).assert_safe()
    registry = load_module_registry()
    required_dirs = ["core", "data", "strategy", "exit", "risk", "orchestrator", "execution", "scanner", "tests", "tools", "docs"]
    missing_dirs = [name for name in required_dirs if not Path(name).exists()]
    return {
        "overall_status": "PASS" if not missing_dirs else "FAIL",
        "version": settings["project"]["version"],
        "missing_dirs": missing_dirs,
        "active_module_count": len(registry["active_modules"]),
        "research_only_module_count": len(registry["research_only_modules"]),
    }


def main() -> None:
    result = run_diagnostics()
    print("CLEAN_FULL_DIAGNOSTICS")
    for key, value in result.items():
        print(f"{key}={value}")


if __name__ == "__main__":
    main()
