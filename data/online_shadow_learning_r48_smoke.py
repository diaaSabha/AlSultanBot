
"""Default smoke runner for r48.6 Online Shadow Learning."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict

from research.online_shadow_learning import run_default_online_shadow_learning


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.6 Online Shadow Learning smoke.")
    parser.add_argument("--output-dir", default="memory/online_shadow_learning")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report: Dict[str, Any] = run_default_online_shadow_learning(
        output_dir=Path(args.output_dir),
        overwrite_output=bool(args.overwrite_output),
        progress=bool(args.progress),
    )
    ordered_keys = [
        "r48_6_status",
        "r48_6_decision",
        "version",
        "source_r48_5_report_loaded",
        "source_r48_5_passed",
        "shadow_only",
        "affects_live_trading",
        "affects_paper_trading",
        "modifies_position_size",
        "total_trades_processed",
        "belief_count",
        "belief_update_count",
        "information_ratio",
        "overall_win_rate",
        "overall_kelly",
        "active_alert_count",
        "alert_history_count",
        "recalibration_needed",
        "recalibration_urgency",
        "best_regime_edge",
        "worst_regime_edge",
        "kelly_matches_ema",
        "ir_formula_correct",
        "recalibration_threshold_enforced",
        "in_memory_only",
        "public_only",
        "order_created",
        "sizing_modified",
        "xgb_retrained",
        "live_trading",
        "next_shadow_integration_allowed",
        "r48_6_passed",
        "blocker_summary",
        "output_dir",
        "r48_6_report_path",
    ]
    for key in ordered_keys:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
