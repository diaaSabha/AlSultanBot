
"""Default smoke runner for r48.7 Shadow Integration Readiness / Advisory Bridge."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict

from research.shadow_integration_readiness_advisory_bridge import run_default_shadow_integration_readiness


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.7 Shadow Integration Readiness smoke.")
    parser.add_argument("--output-dir", default="memory/shadow_integration_readiness")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    report: Dict[str, Any] = run_default_shadow_integration_readiness(
        output_dir=Path(args.output_dir),
        overwrite_output=bool(args.overwrite_output),
        progress=bool(args.progress),
    )
    ordered_keys = [
        "r48_7_status", "r48_7_decision", "version", "pipeline_version", "layer_count",
        "all_layers_passed", "contract_check_passed", "data_flow_check_passed",
        "governance_check_passed", "performance_check_passed", "paper_readiness_check_passed",
        "integration_score", "readiness_level", "advisory_count", "blocker_count",
        "operator_recommendation", "requires_operator_sign_off", "paper_trading_gate_open",
        "operator_review_required", "next_paper_trading_pilot_allowed", "order_created",
        "sizing_modified", "xgb_retrained", "activation_created", "live_trading",
        "r48_7_passed", "blocker_summary", "output_dir", "r48_7_report_path",
    ]
    for key in ordered_keys:
        print(f"{key}={report.get(key)}")

if __name__ == "__main__":
    main()
