from __future__ import annotations

import argparse
from research.live_public_cost_r_risk_geometry_diagnostic import run_live_public_cost_r_risk_geometry_diagnostic


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.9-r3 Live Public Cost-R / Risk Geometry Diagnostic")
    parser.add_argument("--source-dir", default="memory/live_public_pre_paper_profitability_replay_gate")
    parser.add_argument("--source-r2-dir", default="memory/live_public_failure_attribution_component_breakdown")
    parser.add_argument("--output-dir", default="memory/live_public_cost_r_risk_geometry_diagnostic")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report = run_live_public_cost_r_risk_geometry_diagnostic(
        source_dir=args.source_dir,
        source_r2_dir=args.source_r2_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    if not args.progress:
        print(f"r48_9_r3_status={report.r48_9_r3_status}")
        print(f"r48_9_r3_decision={report.r48_9_r3_decision}")
        print(f"r48_9_r3_passed={report.r48_9_r3_status.endswith('COMPLETED')}")
        print(f"primary_diagnostic={report.primary_diagnostic}")
        print(f"r48_9_r3_report_path={report.r48_9_r3_report_path}")


if __name__ == "__main__":
    main()
