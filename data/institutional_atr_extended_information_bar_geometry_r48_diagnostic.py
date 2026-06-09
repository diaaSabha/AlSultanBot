"""CLI wrapper for Mega Step r48.9-r9-r1-hotfix."""

from __future__ import annotations

import argparse
from pathlib import Path

from research.institutional_atr_geometry_on_extended_information_bars import (
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SOURCE_DIR,
    run_institutional_atr_geometry_on_information_bars,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="r48.9-r9-r1 ATR + Risk Geometry on Extended Information Bars diagnostic")
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = run_institutional_atr_geometry_on_information_bars(
        source_dir=Path(args.source_dir),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    ordered = [
        "r48_9_r9_r1_status",
        "r48_9_r9_r1_decision",
        "version",
        "source_r48_9_r8_r3_report_loaded",
        "source_r48_9_r8_r3_ready",
        "source_r9_r1_atr_geometry_allowed_for_review",
        "network_used",
        "public_network_requests_executed",
        "source_bar_row_count",
        "risk_geometry_row_count",
        "warmup_geometry_row_count",
        "symbol_count",
        "bar_type_count",
        "atr_on_information_bars_created",
        "event_true_range_with_gaps_used",
        "causal_outlier_capping_used",
        "wilder_rma_used",
        "institutional_adaptive_atr_created",
        "stop_risk_geometry_created",
        "cost_r_recalculated",
        "break_even_win_rate_recalculated",
        "tca_review_cost_integrated_review_only",
        "geometry_contract_failure_count",
        "contract_audit_failure_count",
        "candidate_count",
        "information_bar_geometry_candidate_found",
        "candidate_symbol",
        "candidate_bar_type",
        "candidate_median_cost_r",
        "candidate_median_tca_adjusted_cost_r_review_only",
        "candidate_floor_activation_percent",
        "candidate_break_even_win_rate_percent",
        "replay_validation_executed",
        "runtime_parameters_published",
        "paper_order_created",
        "real_order_created",
        "hedge_order_created",
        "short_order_created",
        "paper_trading_started",
        "live_trading",
        "entry_logic_changed",
        "exit_logic_changed",
        "xgb_retrained",
        "sizing_modified",
        "symbol_filtering_changed",
        "blocker_summary",
        "output_dir",
        "report_path",
        "summary_path",
        "candidates_path",
        "contract_audit_path",
    ]
    for key in ordered:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
