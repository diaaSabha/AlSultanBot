"""Convenience runner for r43.0-r1-r1 stabilization check."""

from __future__ import annotations

from research.legacy_r43_test_contract_repair_full_suite_stabilization import main

if __name__ == "__main__":
    raise SystemExit(main(["--overwrite", "--progress"]))
