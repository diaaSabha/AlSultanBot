"""No-op execution boundary."""
from __future__ import annotations


def submit_is_disabled() -> str:
    return "EXECUTION_DISABLED_IN_CLEAN_FULL_REBUILD"
