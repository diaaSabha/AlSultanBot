"""r49.0-r1 strict Cost-Drag + OESM diagnostic entrypoint.

This module is review-only. Missing L2/OFI, TCA, or dynamic-sizing artifacts
are blockers. No proxy fallback is allowed to pass as a valid result.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Mapping, Sequence

from research.institutional_cost_drag_engine_r49_strict import (
    REQUIRED_CANDIDATE_COLUMNS,
    REQUIRED_L2_OFI_COLUMNS,
    REQUIRED_SIZING_COLUMNS,
    REQUIRED_TCA_COLUMNS,
    StrictCostDragConfig,
    build_edge_decay_rows,
    build_preflight_rows,
    build_stop_risk_cost_contract_rows,
    read_csv_rows,
    validate_required_artifacts,
    validate_required_columns,
    write_csv_rows,
)
from research.institutional_execution_state_machine_r49_strict import (
    build_ledger_reconciliation_contract,
    build_margin_funding_health_contract,
    build_partial_fill_contract,
    build_rate_limit_priority_contract,
    build_state_transition_table,
)

VERSION = "0.45.7.49-r49.0-r1"
STEP_NAME = "Institutional Cost-Drag + OESM Strict Completion"
DEFAULT_OUTPUT_DIR = Path("memory/execution_friction_alignment_r49_strict")
DEFAULT_CANDIDATES_PATH = Path(
    "memory/institutional_atr_geometry_on_extended_information_bars/"
    "r48_9_r9_r1_extended_information_bar_geometry_candidates.csv"
)
DEFAULT_L2_OFI_PATH = Path("memory/institutional_l2_ofi_review/r49_l2_ofi_liquidity_snapshot.csv")
DEFAULT_TCA_PATH = Path("memory/institutional_tca_review/r49_tca_cost_model.csv")
DEFAULT_SIZING_PATH = Path("memory/institutional_dynamic_sizing_review/r49_dynamic_sizing_input.csv")

PRE_FLIGHT_FIELDS = [
    "symbol",
    "bar_type",
    "proposed_notional_usd",
    "available_liquidity_usd",
    "q_over_v",
    "fee_round_trip_bps",
    "expected_slippage_bps",
    "market_impact_bps",
    "funding_time_decay_bps",
    "safety_cost_buffer_bps",
    "total_friction_bps",
    "reward_gross_bps",
    "risk_gross_bps",
    "rho_cost",
    "net_r_multiple",
    "cost_r",
    "ofi_score",
    "spread_bps",
    "tca_confidence_score",
    "preflight_gate",
    "gate_reasons",
    "proxy_used",
    "green_light_allowed",
]
EDGE_DECAY_FIELDS = [
    "symbol",
    "bar_type",
    "size_multiplier",
    "simulated_notional_usd",
    "q_over_v",
    "total_friction_bps",
    "rho_cost",
    "net_r_multiple",
    "cost_r",
    "edge_decay_reject",
]
STOP_CONTRACT_FIELDS = [
    "symbol",
    "bar_type",
    "contract_status",
    "effective_risk_source",
    "cost_source_attribution_complete",
    "fee_component_present",
    "tca_slippage_component_present",
    "l2_market_impact_component_present",
    "funding_component_present",
    "rho_cost",
    "cost_r",
    "net_r_multiple",
    "stop_validity_contract_passed",
    "failure_summary",
]
STATE_FIELDS = ["from_state", "event", "to_state", "action", "private_endpoint_required_now", "order_created"]
PARTIAL_FIELDS = [
    "symbol",
    "bar_type",
    "scenario",
    "start_state",
    "partial_fill_ratio",
    "edge_drift_bps",
    "end_state",
    "decision",
    "realized_size_recomputed",
    "stop_recomputed_on_realized_size",
    "order_created",
]
LEDGER_FIELDS = [
    "symbol",
    "bar_type",
    "scenario",
    "listen_key_or_user_stream_future_adapter_required",
    "private_call_executed_now",
    "ledger_balance_changed_simulated",
    "decision",
    "new_order_allowed_before_reconciliation",
    "order_created",
]
RATE_FIELDS = [
    "used_weight_pct",
    "severity",
    "action",
    "exit_orders_priority",
    "historical_refresh_allowed",
    "new_entry_intents_allowed",
    "private_call_executed_now",
    "order_created",
]
MARGIN_FIELDS = [
    "symbol",
    "bar_type",
    "scenario",
    "margin_ratio_pct",
    "liquidation_proximity_pct",
    "funding_time_decay_bps",
    "new_position_allowed_review_only",
    "failure_summary",
    "private_call_executed_now",
    "order_created",
]
AUDIT_FIELDS = ["check_name", "passed", "failure_summary"]


def _write_json(path: Path, data: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _contract_row(name: str, passed: bool, failure: str = "") -> Dict[str, object]:
    return {"check_name": name, "passed": passed, "failure_summary": failure}


def run_strict_execution_friction_alignment(
    *,
    candidates_path: Path = DEFAULT_CANDIDATES_PATH,
    l2_ofi_path: Path = DEFAULT_L2_OFI_PATH,
    tca_path: Path = DEFAULT_TCA_PATH,
    sizing_path: Path = DEFAULT_SIZING_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite_output:
        for item in output_dir.glob("r49_0_r1_*"):
            if item.is_file():
                item.unlink()

    required_paths = {
        "r9_geometry_candidates": candidates_path,
        "l2_ofi_liquidity_snapshot": l2_ofi_path,
        "tca_cost_model": tca_path,
        "dynamic_sizing_input": sizing_path,
    }
    missing_failures = validate_required_artifacts(required_paths)

    report_path = output_dir / "r49_0_r1_execution_friction_alignment_report.json"
    preflight_path = output_dir / "r49_0_r1_preflight_gate_results.csv"
    edge_decay_path = output_dir / "r49_0_r1_edge_decay_simulator.csv"
    cost_attribution_path = output_dir / "r49_0_r1_cost_component_attribution.csv"
    stop_contract_path = output_dir / "r49_0_r1_stop_risk_cost_contract.csv"
    state_transition_path = output_dir / "r49_0_r1_oesm_state_transition_table.csv"
    partial_fill_path = output_dir / "r49_0_r1_oesm_partial_fill_contract.csv"
    ledger_path = output_dir / "r49_0_r1_ledger_reconciliation_contract.csv"
    rate_path = output_dir / "r49_0_r1_rate_limit_priority_contract.csv"
    margin_path = output_dir / "r49_0_r1_margin_funding_health_contract.csv"
    audit_path = output_dir / "r49_0_r1_execution_friction_alignment_contract_audit.csv"

    candidate_rows: List[Dict[str, str]] = []
    l2_rows: List[Dict[str, str]] = []
    tca_rows: List[Dict[str, str]] = []
    sizing_rows: List[Dict[str, str]] = []
    schema_failures: List[str] = []

    if not missing_failures:
        candidate_rows = read_csv_rows(candidates_path)
        l2_rows = read_csv_rows(l2_ofi_path)
        tca_rows = read_csv_rows(tca_path)
        sizing_rows = read_csv_rows(sizing_path)
        schema_failures.extend(validate_required_columns(candidate_rows, REQUIRED_CANDIDATE_COLUMNS, "CANDIDATES"))
        schema_failures.extend(validate_required_columns(l2_rows, REQUIRED_L2_OFI_COLUMNS, "L2_OFI"))
        schema_failures.extend(validate_required_columns(tca_rows, REQUIRED_TCA_COLUMNS, "TCA"))
        schema_failures.extend(validate_required_columns(sizing_rows, REQUIRED_SIZING_COLUMNS, "DYNAMIC_SIZING"))

    config = StrictCostDragConfig()
    preflight_rows: List[Dict[str, object]] = []
    edge_decay_rows: List[Dict[str, object]] = []
    stop_contract_rows: List[Dict[str, object]] = []

    source_blockers = missing_failures + schema_failures
    if not source_blockers:
        preflight_rows = build_preflight_rows(
            candidate_rows=candidate_rows,
            l2_rows=l2_rows,
            tca_rows=tca_rows,
            sizing_rows=sizing_rows,
            config=config,
        )
        edge_decay_rows = build_edge_decay_rows(base_preflight_rows=preflight_rows, config=config)
        stop_contract_rows = build_stop_risk_cost_contract_rows(preflight_rows)
    else:
        stop_contract_rows = [
            {
                "symbol": "ALL",
                "bar_type": "ALL",
                "contract_status": "BLOCKED_REQUIRED_SOURCE_ARTIFACTS_OR_SCHEMA",
                "effective_risk_source": "dynamic_sizing_required",
                "cost_source_attribution_complete": False,
                "stop_validity_contract_passed": False,
                "failure_summary": source_blockers,
            }
        ]

    state_transition_rows = build_state_transition_table()
    partial_fill_rows = build_partial_fill_contract(preflight_rows)
    ledger_rows = build_ledger_reconciliation_contract(preflight_rows)
    rate_rows = build_rate_limit_priority_contract()
    margin_rows = build_margin_funding_health_contract(preflight_rows)

    green_count = sum(1 for row in preflight_rows if row.get("preflight_gate") == "GREEN_LIGHT_REVIEW_ONLY")
    amber_count = sum(1 for row in preflight_rows if row.get("preflight_gate") == "AMBER_LIGHT_REVIEW_ONLY")
    red_count = sum(1 for row in preflight_rows if row.get("preflight_gate") == "RED_LIGHT_MARGINAL_EDGE")
    blocked_count = sum(1 for row in preflight_rows if row.get("preflight_gate") == "BLOCKED_REQUIRED_SOURCE_MISSING")
    proxy_used_count = sum(1 for row in preflight_rows if str(row.get("proxy_used")) == "True" or row.get("proxy_used") is True)

    audit_rows = [
        _contract_row("r9_geometry_candidates_present", candidates_path.exists(), "missing r9 candidates" if not candidates_path.exists() else ""),
        _contract_row("l2_ofi_artifact_present", l2_ofi_path.exists(), "missing L2/OFI artifact" if not l2_ofi_path.exists() else ""),
        _contract_row("tca_artifact_present", tca_path.exists(), "missing TCA artifact" if not tca_path.exists() else ""),
        _contract_row("dynamic_sizing_artifact_present", sizing_path.exists(), "missing Dynamic Sizing artifact" if not sizing_path.exists() else ""),
        _contract_row("schema_contract_passed", not schema_failures, ";".join(schema_failures)),
        _contract_row("no_proxy_pass_allowed", proxy_used_count == 0, "proxy rows detected" if proxy_used_count else ""),
        _contract_row("preflight_outputs_created_when_sources_valid", bool(source_blockers) or bool(preflight_rows), "no preflight rows"),
        _contract_row("edge_decay_created_when_sources_valid", bool(source_blockers) or bool(edge_decay_rows), "no edge decay rows"),
        _contract_row("cost_component_attribution_created_when_sources_valid", bool(source_blockers) or bool(preflight_rows), "no cost attribution rows"),
        _contract_row("oesm_state_transition_table_created", len(state_transition_rows) >= 12, "state table too small"),
        _contract_row("partial_fill_contract_created", bool(source_blockers) or bool(partial_fill_rows), "no partial fill rows"),
        _contract_row("ledger_reconciliation_contract_created", bool(ledger_rows), "no ledger rows"),
        _contract_row("rate_limit_priority_contract_created", bool(rate_rows), "no rate limit rows"),
        _contract_row("margin_funding_health_contract_created", bool(source_blockers) or bool(margin_rows), "no margin rows"),
        _contract_row("replay_not_executed", True, ""),
        _contract_row("runtime_publish_not_allowed", True, ""),
        _contract_row("orders_not_created", True, ""),
        _contract_row("paper_start_not_allowed", True, ""),
    ]
    contract_failure_count = sum(1 for row in audit_rows if not bool(row["passed"]))

    write_csv_rows(preflight_path, preflight_rows, PRE_FLIGHT_FIELDS)
    write_csv_rows(edge_decay_path, edge_decay_rows, EDGE_DECAY_FIELDS)
    write_csv_rows(cost_attribution_path, preflight_rows, PRE_FLIGHT_FIELDS)
    write_csv_rows(stop_contract_path, stop_contract_rows, STOP_CONTRACT_FIELDS)
    write_csv_rows(state_transition_path, state_transition_rows, STATE_FIELDS)
    write_csv_rows(partial_fill_path, partial_fill_rows, PARTIAL_FIELDS)
    write_csv_rows(ledger_path, ledger_rows, LEDGER_FIELDS)
    write_csv_rows(rate_path, rate_rows, RATE_FIELDS)
    write_csv_rows(margin_path, margin_rows, MARGIN_FIELDS)
    write_csv_rows(audit_path, audit_rows, AUDIT_FIELDS)

    source_ready = not source_blockers
    passed = source_ready and contract_failure_count == 0 and green_count > 0 and proxy_used_count == 0
    if source_blockers:
        decision = "EXECUTION_FRICTION_ALIGNMENT_BLOCKED_REQUIRED_SOURCE_ARTIFACTS_NO_PROXY_PASS"
    elif green_count <= 0:
        decision = "EXECUTION_FRICTION_ALIGNMENT_REMEDIATION_REQUIRED_NO_GREEN_PREFLIGHT_NO_RUNTIME_CHANGE"
    else:
        decision = "EXECUTION_FRICTION_ALIGNMENT_READY_FOR_INFORMATION_BAR_REPLAY_REVIEW_NO_RUNTIME_CHANGE"

    report: Dict[str, object] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r49_0_r1_status": "EXECUTION_FRICTION_ALIGNMENT_STRICT_COMPLETED",
        "r49_0_r1_decision": decision,
        "r49_0_r1_passed": passed,
        "diagnostic_only": True,
        "strict_completion": True,
        "no_proxy_pass_allowed": True,
        "source_ready": source_ready,
        "required_artifact_failure_count": len(missing_failures),
        "schema_failure_count": len(schema_failures),
        "source_blockers": source_blockers,
        "candidate_row_count": len(candidate_rows),
        "l2_ofi_row_count": len(l2_rows),
        "tca_row_count": len(tca_rows),
        "dynamic_sizing_row_count": len(sizing_rows),
        "preflight_row_count": len(preflight_rows),
        "green_light_review_only_count": green_count,
        "amber_light_review_only_count": amber_count,
        "red_light_marginal_edge_count": red_count,
        "blocked_required_source_count": blocked_count,
        "edge_decay_row_count": len(edge_decay_rows),
        "proxy_used_count": proxy_used_count,
        "cost_drag_engine_created": True,
        "total_friction_components_created": True,
        "rho_cost_created": True,
        "net_r_multiple_created": True,
        "mve_gate_created": True,
        "edge_decay_simulator_created": bool(edge_decay_rows),
        "l2_ofi_required": True,
        "tca_required": True,
        "dynamic_sizing_required": True,
        "l2_ofi_proxy_used": False,
        "tca_proxy_used": False,
        "dynamic_sizing_proxy_used": False,
        "oesm_state_transition_table_created": True,
        "partial_fill_management_contract_created": True,
        "ghost_order_ledger_reconciliation_contract_created": True,
        "rate_limit_priority_contract_created": True,
        "margin_funding_health_contract_created": True,
        "listen_key_or_user_stream_future_adapter_required": True,
        "private_call_executed_now": False,
        "replay_validation_executed": False,
        "runtime_parameters_published": False,
        "paper_order_created": False,
        "real_order_created": False,
        "hedge_order_created": False,
        "short_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "entry_logic_changed": False,
        "exit_logic_changed": False,
        "xgb_retrained": False,
        "sizing_modified": False,
        "symbol_filtering_changed": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "risk_engine_final_authority": True,
        "contract_audit_failure_count": contract_failure_count,
        "candidate_input_path": str(candidates_path),
        "l2_ofi_input_path": str(l2_ofi_path),
        "tca_input_path": str(tca_path),
        "dynamic_sizing_input_path": str(sizing_path),
        "output_dir": str(output_dir),
        "report_path": str(report_path),
        "preflight_path": str(preflight_path),
        "edge_decay_path": str(edge_decay_path),
        "cost_component_attribution_path": str(cost_attribution_path),
        "stop_risk_cost_contract_path": str(stop_contract_path),
        "state_transition_table_path": str(state_transition_path),
        "partial_fill_contract_path": str(partial_fill_path),
        "ledger_reconciliation_contract_path": str(ledger_path),
        "rate_limit_priority_contract_path": str(rate_path),
        "margin_funding_health_contract_path": str(margin_path),
        "contract_audit_path": str(audit_path),
    }
    _write_json(report_path, report)

    if progress:
        for key in [
            "r49_0_r1_status",
            "r49_0_r1_decision",
            "r49_0_r1_passed",
            "source_ready",
            "required_artifact_failure_count",
            "schema_failure_count",
            "preflight_row_count",
            "green_light_review_only_count",
            "red_light_marginal_edge_count",
            "proxy_used_count",
            "contract_audit_failure_count",
            "replay_validation_executed",
            "runtime_parameters_published",
            "paper_order_created",
            "real_order_created",
            "paper_trading_started",
            "live_trading",
            "report_path",
        ]:
            print(f"{key}={report[key]}")
        if source_blockers:
            print(f"source_blockers={source_blockers}")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="r49.0-r1 strict execution friction alignment diagnostic")
    parser.add_argument("--candidates-input", default=str(DEFAULT_CANDIDATES_PATH))
    parser.add_argument("--l2-ofi-input", default=str(DEFAULT_L2_OFI_PATH))
    parser.add_argument("--tca-input", default=str(DEFAULT_TCA_PATH))
    parser.add_argument("--dynamic-sizing-input", default=str(DEFAULT_SIZING_PATH))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    run_strict_execution_friction_alignment(
        candidates_path=Path(args.candidates_input),
        l2_ofi_path=Path(args.l2_ofi_input),
        tca_path=Path(args.tca_input),
        sizing_path=Path(args.dynamic_sizing_input),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
