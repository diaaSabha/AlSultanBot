
"""Default smoke runner for r48.5 XGBoost Probability Gate."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict

from research.xgboost_probability_gate import run_default_xgboost_probability_gate


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.5 XGBoost Probability Gate smoke.")
    parser.add_argument("--output-dir", default="memory/xgboost_probability_gate")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report: Dict[str, Any] = run_default_xgboost_probability_gate(
        output_dir=Path(args.output_dir),
        overwrite_output=bool(args.overwrite_output),
        progress=bool(args.progress),
    )
    ordered_keys = [
        "r48_5_status",
        "r48_5_decision",
        "version",
        "source_r48_4_report_loaded",
        "source_r48_4_passed",
        "wf_window_count",
        "wf_windows_pass",
        "avg_oos_accuracy",
        "avg_oos_logloss",
        "avg_kelly",
        "negative_kelly_pct",
        "probability_std",
        "high_conf_pct",
        "avg_feature_stability_cv",
        "no_temporal_leakage",
        "purge_bars_applied",
        "embargo_bars_applied",
        "no_future_features",
        "calibration_applied",
        "platt_scaling_used",
        "random_split_used",
        "expanding_window_used",
        "feature_count",
        "top_features",
        "next_online_shadow_learning_allowed",
        "xgb_signal_created",
        "sizing_created",
        "order_created",
        "activation_created",
        "live_trading",
        "r48_5_passed",
        "blocker_summary",
        "output_dir",
        "r48_5_report_path",
    ]
    for key in ordered_keys:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
