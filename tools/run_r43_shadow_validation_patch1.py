"""Convenience runner for r43.0-r1-r1 patch1 shadow validation."""
from __future__ import annotations

from research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate import main

if __name__ == "__main__":
    raise SystemExit(main(["--overwrite", "--progress"]))
