
from __future__ import annotations

import argparse
from research.live_public_failure_attribution_component_breakdown import (
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SOURCE_REPORT,
    DEFAULT_SOURCE_TRADES,
    report_to_cli_lines,
    run_live_public_failure_attribution_component_breakdown,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.9-r2 live-public failure attribution and component breakdown.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--source-report-path", default=str(DEFAULT_SOURCE_REPORT))
    parser.add_argument("--source-trades-path", default=str(DEFAULT_SOURCE_TRADES))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report = run_live_public_failure_attribution_component_breakdown(
        output_dir=args.output_dir,
        source_report_path=args.source_report_path,
        source_trades_path=args.source_trades_path,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    for line in report_to_cli_lines(report):
        print(line)


if __name__ == "__main__":
    main()
