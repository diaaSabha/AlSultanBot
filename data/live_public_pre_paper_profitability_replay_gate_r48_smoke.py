
from __future__ import annotations

import argparse
from research.live_public_pre_paper_profitability_replay_gate import (
    DEFAULT_INTERVAL,
    DEFAULT_LIMIT,
    DEFAULT_SYMBOLS,
    report_to_cli_lines,
    run_live_public_pre_paper_profitability_replay_gate,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.9-r1 live public pre-paper profitability replay gate.")
    parser.add_argument("--output-dir", default="memory/live_public_pre_paper_profitability_replay_gate")
    parser.add_argument("--source-approval-path", default="memory/operator_signoff_controlled_paper_pilot/r48_8_operator_approval_report.json")
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--interval", default=DEFAULT_INTERVAL)
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    report = run_live_public_pre_paper_profitability_replay_gate(
        output_dir=args.output_dir,
        source_approval_path=args.source_approval_path,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        symbols=symbols,
        interval=args.interval,
        limit=args.limit,
        live_public_network_required=True,
    )
    for line in report_to_cli_lines(report):
        print(line)


if __name__ == "__main__":
    main()
