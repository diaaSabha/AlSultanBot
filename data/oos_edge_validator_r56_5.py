import argparse
from pathlib import Path

from research.oos_edge_validator_r56_5 import run_oos_edge_validator


def main() -> None:
    parser = argparse.ArgumentParser(description="r56.5 OOS Walk-Forward Validator / Holdout First-and-Only Read")
    parser.add_argument("--overwrite-output", action="store_true", help="Overwrite r56.5 output artifacts")
    parser.add_argument("--progress", action="store_true", help="Print key report fields")
    parser.add_argument("--root", default=".", help="Project root")
    args = parser.parse_args()
    run_oos_edge_validator(root=Path(args.root), overwrite_output=args.overwrite_output, progress=args.progress)


if __name__ == "__main__":
    main()
