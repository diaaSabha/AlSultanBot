"""CLI for r48.9-r10 Information-Bar Candidate Replay Validation."""

from __future__ import annotations

import argparse
from pathlib import Path

from research.information_bar_candidate_replay_validation_r48 import (
    DEFAULT_CANDIDATES,
    DEFAULT_GEOMETRY_ROWS,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SOURCE_REPORT,
    ReplayConfig,
    run_information_bar_candidate_replay,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run r48.9-r10 information-bar candidate replay validation.")
    parser.add_argument("--source-report", type=Path, default=DEFAULT_SOURCE_REPORT)
    parser.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES)
    parser.add_argument("--geometry-rows", type=Path, default=DEFAULT_GEOMETRY_ROWS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--overwrite-output", "--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    report = run_information_bar_candidate_replay(
        source_report_path=args.source_report,
        candidates_path=args.candidates,
        geometry_rows_path=args.geometry_rows,
        output_dir=args.output_dir,
        cfg=ReplayConfig(),
        overwrite=args.overwrite_output,
    )
    if args.progress:
        print(f"r48_9_r10_status={report['r48_9_r10_status']}")
        print(f"r48_9_r10_decision={report['r48_9_r10_decision']}")
        print(f"r48_9_r10_passed={report['r48_9_r10_passed']}")
        print(f"source_ready={report['source_ready']}")
        print(f"source_candidate_count={report['source_candidate_count']}")
        print(f"replay_candidate_count={report['replay_candidate_count']}")
        print(f"expanded_candidate_count={report['expanded_candidate_count']}")
        print(f"replay_trade_count={report['replay_trade_count']}")
        print(f"candidate_pass_count={report['candidate_pass_count']}")
        print(f"candidate_fail_count={report['candidate_fail_count']}")
        print(f"contract_audit_failure_count={report['contract_audit_failure_count']}")
        print(f"blocker_summary={report['blocker_summary']}")
        print(f"report_path={report['report_path']}")


if __name__ == "__main__":
    main()
