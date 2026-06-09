"""CLI entrypoint for AlSultanBot r56.3 Economic Logic Filter."""

import argparse
from pathlib import Path

from research.economic_logic_filter_r56_3 import run_economic_logic_filter


def main() -> int:
    parser = argparse.ArgumentParser(description="Run r56.3 Economic Logic Filter / No Data Read")
    parser.add_argument("--overwrite-output", action="store_true", help="Overwrite r56.3 output artifacts")
    parser.add_argument("--progress", action="store_true", help="Print progress/report fields")
    parser.add_argument("--root", default=".", help="Project root")
    args = parser.parse_args()
    report = run_economic_logic_filter(root=Path(args.root), overwrite_output=args.overwrite_output, progress=args.progress)
    return 0 if report.get("r56_3_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
