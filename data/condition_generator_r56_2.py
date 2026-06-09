"""CLI entrypoint for AlSultanBot r56.2 Condition Generator."""

import argparse
from pathlib import Path

from research.condition_generator_r56_2 import run_condition_generation


def main() -> int:
    parser = argparse.ArgumentParser(description="Run r56.2 Condition Generator / No Data Read")
    parser.add_argument("--overwrite-output", action="store_true", help="Overwrite r56.2 output artifacts")
    parser.add_argument("--progress", action="store_true", help="Print key report fields")
    parser.add_argument("--root", default=".", help="Project root path")
    args = parser.parse_args()
    report = run_condition_generation(
        root=Path(args.root),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    return 0 if report.get("r56_2_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
