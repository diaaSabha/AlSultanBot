import argparse
from pathlib import Path

from research.train_candidate_builder_r56_4 import format_report_lines, run_train_candidate_builder


def main() -> int:
    parser = argparse.ArgumentParser(description="r56.4 Train Candidate Builder / Train partition only / No Holdout")
    parser.add_argument("--overwrite-output", action="store_true", help="Overwrite r56.4 outputs")
    parser.add_argument("--progress", action="store_true", help="Print progress key-value report")
    parser.add_argument("--root", default=".", help="Project root path")
    args = parser.parse_args()

    report = run_train_candidate_builder(root=Path(args.root), overwrite_output=args.overwrite_output, progress=args.progress)
    if args.progress:
        for line in format_report_lines(report):
            print(line)
    return 0 if report.get("r56_4_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
