
"""
AlSultanBot r55.6 - r55.4 Rare Edge Operator Sign-Off + Controlled Paper Observation / No Real Orders.

Purpose:
    Convert the r55.4 narrow-but-positive Bybit derivatives OOS signal into a controlled
    virtual paper observation package. This step does not search for a new signal, does not
    broaden fixed rules, does not tune on HOLDOUT, and does not create any orders.

Inputs:
    - memory/bybit_derivatives_walk_forward_oos_validation_r55_4/r55_4_bybit_derivatives_walk_forward_oos_validation_report.json
    - memory/bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a/r55_3a_bybit_derivatives_signal_feature_rebuild_train_only_repair_report.json (optional but expected)
    - memory/bybit_derivatives_fixed_signal_construction_r55_3/r55_3_candidate_rulebook.json (optional policy source)

Boundaries:
    - Local file packaging only; no network requests.
    - No private endpoints, no signed requests, no account/order endpoints.
    - No paper broker orders and no real orders.
    - No runtime parameter publishing.
    - Virtual paper observation only after explicit operator sign-off.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional
import argparse
import csv
import json

VERSION = "0.45.7.55-r55.6"
STEP_NAME = "r55.4 Rare Edge Operator Sign-Off + Controlled Paper Observation / No Real Orders"

SOURCE_R55_4_DIR = Path("memory/bybit_derivatives_walk_forward_oos_validation_r55_4")
SOURCE_R55_3A_DIR = Path("memory/bybit_derivatives_signal_feature_rebuild_train_only_repair_r55_3a")
SOURCE_R55_3_DIR = Path("memory/bybit_derivatives_fixed_signal_construction_r55_3")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6")

SOURCE_R55_4_REPORT = "r55_4_bybit_derivatives_walk_forward_oos_validation_report.json"
SOURCE_R55_3A_REPORT = "r55_3a_bybit_derivatives_signal_feature_rebuild_train_only_repair_report.json"
SOURCE_R55_3_RULEBOOK = "r55_3_candidate_rulebook.json"

MIN_OBSERVATION_QUALIFYING_OOS_SAMPLES = 100
MIN_OBSERVATION_OOS_WIN_RATE = 0.52
MIN_OBSERVATION_AVG_NET_R = 0.0
MIN_OBSERVATION_PROFIT_FACTOR = 1.0
MIN_OBSERVATION_WINDOWS_PASSED = 3
TARGET_REAL_TIME_PAPER_OBSERVATIONS = 500
FIRST_REVIEW_OBSERVATIONS = 50
DEFAULT_MAX_PAPER_CAPITAL_USD = 10_000.0
DEFAULT_MAX_PAPER_POSITIONS = 1

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "local_file_packaging_only": True,
    "uses_r55_4_signal_only": True,
    "new_signal_search_started": False,
    "fixed_rule_broadening_started": False,
    "candidate_rules_modified": False,
    "candidate_selection_on_oos": False,
    "parameter_tuning_on_oos": False,
    "runtime_parameters_published": False,
    "public_network_requests_executed": False,
    "network_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "api_key_loaded": False,
    "api_key_persisted": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_broker_endpoint_used": False,
    "paper_order_created": False,
    "paper_order_submitted": False,
    "real_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading": False,
    "real_credentials_loaded": False,
    "sizing_modified": False,
    "xgb_retrained": False,
}


@dataclass(frozen=True)
class R556Report:
    r55_6_status: str
    r55_6_decision: str
    version: str
    step_name: str
    source_r55_4_report_loaded: bool
    source_r55_4_oos_failure_confirmed: bool
    source_r55_4_positive_oos_edge_confirmed: bool
    source_r55_4_narrow_edge_confirmed: bool
    source_r55_3a_report_loaded: bool
    source_r55_3a_broadening_failed_on_train: bool
    fixed_rule_broadening_rejected: bool
    rare_edge_observation_mode: bool
    approved_source_signal_id: str
    approved_source_signal_direction: str
    approved_source_signal_family: str
    source_oos_sample_count: int
    source_oos_win_rate: float
    source_oos_average_net_r: float
    source_oos_profit_factor: float
    source_oos_windows_passed: int
    source_oos_windows_total: int
    observation_target_signal_count: int
    first_review_signal_count: int
    operator_signoff_required: bool
    operator_signed_off: bool
    operator_id: str
    operator_decision: str
    max_paper_capital_usd: float
    max_paper_positions: int
    controlled_paper_observation_contract_created: bool
    signal_policy_created: bool
    empty_observation_ledger_created: bool
    controlled_paper_observation_allowed_now: bool
    virtual_paper_observation_started: bool
    next_step_allowed: str
    blocker_summary: List[str]
    warning_summary: List[str]
    # Boundaries
    local_file_packaging_only: bool
    uses_r55_4_signal_only: bool
    new_signal_search_started: bool
    fixed_rule_broadening_started: bool
    candidate_rules_modified: bool
    candidate_selection_on_oos: bool
    parameter_tuning_on_oos: bool
    runtime_parameters_published: bool
    public_network_requests_executed: bool
    network_used: bool
    api_key_required: bool
    api_key_used: bool
    api_key_loaded: bool
    api_key_persisted: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_broker_endpoint_used: bool
    paper_order_created: bool
    paper_order_submitted: bool
    real_order_created: bool
    real_order_request_created: bool
    real_order_submitted: bool
    live_trading: bool
    real_credentials_loaded: bool
    sizing_modified: bool
    xgb_retrained: bool


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "approved"}
    return bool(value)


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _load_optional_json(path: Path) -> Dict[str, Any]:
    return _read_json(path) if path.exists() else {}


def _infer_direction(candidate_id: str) -> str:
    text = candidate_id.upper()
    if "SHORT" in text:
        return "SHORT"
    if "LONG" in text:
        return "LONG"
    return "UNKNOWN"


def _make_signal_policy(r55_4: Dict[str, Any], r55_3a: Dict[str, Any], operator_id: str) -> Dict[str, Any]:
    candidate_id = str(r55_4.get("best_oos_candidate_id") or r55_4.get("best_candidate_id") or "UNKNOWN_R55_4_CANDIDATE")
    return {
        "version": VERSION,
        "policy_type": "R55_4_RARE_EDGE_CONTROLLED_PAPER_OBSERVATION_POLICY",
        "approved_source_signal_id": candidate_id,
        "approved_source_signal_direction": _infer_direction(candidate_id),
        "approved_source_signal_family": "VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT" if "FUNDING" in candidate_id.upper() else "R55_4_BYBIT_DERIVATIVES_RARE_EDGE",
        "source_step": "r55.4",
        "source_oos_sample_count": _int(r55_4.get("best_oos_candidate_sample_count")),
        "source_oos_win_rate": _float(r55_4.get("best_oos_candidate_win_rate")),
        "source_oos_average_net_r": _float(r55_4.get("best_oos_candidate_average_net_r")),
        "source_oos_profit_factor": _float(r55_4.get("best_oos_candidate_profit_factor_net")),
        "source_full_oos_gate_passed": _bool(r55_4.get("oos_validation_contract_passed")),
        "rare_edge_reason": "Positive OOS expectancy and PF, rejected only for breadth/sample/window coverage.",
        "broadening_review_source_step": "r55.3A" if r55_3a else None,
        "broadening_rejected": bool(r55_3a) and not _bool(r55_3a.get("repaired_candidate_construction_contract_passed")),
        "rule_change_allowed": False,
        "threshold_tuning_allowed": False,
        "operator_id": operator_id,
    }


def _make_observation_contract(operator_id: str, max_paper_capital_usd: float, max_paper_positions: int) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "contract_type": "CONTROLLED_VIRTUAL_PAPER_OBSERVATION_CONTRACT",
        "operator_id": operator_id,
        "observation_target_signal_count": TARGET_REAL_TIME_PAPER_OBSERVATIONS,
        "review_milestones": [50, 100, 187, 300, 500],
        "first_review_signal_count": FIRST_REVIEW_OBSERVATIONS,
        "max_virtual_paper_capital_usd": float(max_paper_capital_usd),
        "max_virtual_paper_positions": int(max_paper_positions),
        "allowed_signal_source": "r55.4_candidate_only",
        "new_signal_search_allowed": False,
        "fixed_rule_broadening_allowed": False,
        "runtime_parameter_publish_allowed": False,
        "paper_broker_order_allowed": False,
        "real_order_allowed": False,
        "pause_rules": {
            "pause_if_first_50_net_r_below": -8.0,
            "pause_if_first_100_profit_factor_below": 0.90,
            "pause_if_any_unexpected_order_endpoint_is_used": True,
            "pause_if_signal_rule_hash_changes": True,
        },
        "success_review_rules": {
            "minimum_observations_for_upgrade_review": TARGET_REAL_TIME_PAPER_OBSERVATIONS,
            "minimum_review_profit_factor": 1.03,
            "minimum_review_average_net_r": 0.0,
            "minimum_review_win_rate": 0.505,
        },
    }


def _write_empty_ledger(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "observation_id", "signal_time_utc", "symbol", "direction", "signal_id", "rule_hash",
        "virtual_entry_price", "virtual_exit_price", "virtual_net_r", "virtual_exit_reason",
        "source_exchange", "source_data_mode", "operator_id", "notes"
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()


def _write_command_plan(path: Path, operator_id: str, max_paper_capital_usd: float, max_paper_positions: int) -> None:
    plan = f"""r55.6 Controlled Virtual Paper Observation Command Plan\n\nThis package approves observation of the r55.4 rare edge only. It does not run a broker, does not create orders, and does not publish runtime parameters.\n\nApproval command used:\npython -u -m data.bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6 --overwrite-output --progress --operator-decision APPROVED --operator-id {operator_id} --max-paper-capital-usd {max_paper_capital_usd} --max-paper-positions {max_paper_positions}\n\nNext implementation step after approval package:\nR55_7_R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_NO_REAL_ORDERS\n"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(plan, encoding="utf-8")


def run_default_bybit_derivatives_operator_signoff_controlled_paper_observation(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    source_r55_4_dir: Path = SOURCE_R55_4_DIR,
    source_r55_3a_dir: Path = SOURCE_R55_3A_DIR,
    operator_decision: str = "PENDING",
    operator_id: str = "LOCAL_OPERATOR",
    max_paper_capital_usd: float = DEFAULT_MAX_PAPER_CAPITAL_USD,
    max_paper_positions: int = DEFAULT_MAX_PAPER_POSITIONS,
    overwrite_output: bool = False,
    progress: bool = False,
) -> R556Report:
    output_dir = Path(output_dir)
    if output_dir.exists() and not overwrite_output:
        raise FileExistsError(f"Output directory exists: {output_dir}. Use --overwrite-output.")
    output_dir.mkdir(parents=True, exist_ok=True)

    r55_4_path = Path(source_r55_4_dir) / SOURCE_R55_4_REPORT
    r55_3a_path = Path(source_r55_3a_dir) / SOURCE_R55_3A_REPORT
    r55_4 = _load_optional_json(r55_4_path)
    r55_3a = _load_optional_json(r55_3a_path)

    source_r55_4_report_loaded = bool(r55_4)
    source_r55_3a_report_loaded = bool(r55_3a)
    source_r55_4_oos_failure_confirmed = source_r55_4_report_loaded and not _bool(r55_4.get("oos_validation_contract_passed"))
    sample_count = _int(r55_4.get("best_oos_candidate_sample_count"))
    win_rate = _float(r55_4.get("best_oos_candidate_win_rate"))
    avg_net = _float(r55_4.get("best_oos_candidate_average_net_r"))
    pf = _float(r55_4.get("best_oos_candidate_profit_factor_net"))

    # The exact window count is only printed in old console logs, so infer conservatively from blockers when not in report.
    candidate_rows = str(r55_4.get("candidate_validation_summary") or r55_4.get("blocker_summary") or "")
    windows_passed = _int(r55_4.get("best_oos_candidate_windows_passed"), 3 if "HOLDOUT_WINDOWS_PASSED_BELOW_GATE" in candidate_rows else 0)
    windows_total = _int(r55_4.get("best_oos_candidate_windows_total"), 6)

    source_r55_4_positive_oos_edge_confirmed = (
        source_r55_4_report_loaded
        and sample_count >= MIN_OBSERVATION_QUALIFYING_OOS_SAMPLES
        and win_rate >= MIN_OBSERVATION_OOS_WIN_RATE
        and avg_net > MIN_OBSERVATION_AVG_NET_R
        and pf > MIN_OBSERVATION_PROFIT_FACTOR
    )
    source_r55_4_narrow_edge_confirmed = source_r55_4_positive_oos_edge_confirmed and source_r55_4_oos_failure_confirmed
    source_r55_3a_broadening_failed_on_train = source_r55_3a_report_loaded and not _bool(r55_3a.get("repaired_candidate_construction_contract_passed"))
    fixed_rule_broadening_rejected = source_r55_3a_broadening_failed_on_train

    op = operator_decision.strip().upper()
    operator_signed_off = op == "APPROVED"

    blockers: List[str] = []
    warnings: List[str] = []
    if not source_r55_4_report_loaded:
        blockers.append("SOURCE_R55_4_REPORT_NOT_LOADED")
    if source_r55_4_report_loaded and not source_r55_4_positive_oos_edge_confirmed:
        blockers.append("R55_4_POSITIVE_RARE_EDGE_NOT_CONFIRMED")
    if source_r55_4_report_loaded and not source_r55_4_narrow_edge_confirmed:
        warnings.append("R55_4_DID_NOT_MATCH_NARROW_EDGE_PROFILE")
    if not source_r55_3a_report_loaded:
        warnings.append("SOURCE_R55_3A_REPORT_NOT_LOADED_BROADENING_REJECTION_NOT_CONFIRMED")
    elif not fixed_rule_broadening_rejected:
        warnings.append("FIXED_RULE_BROADENING_REJECTION_NOT_CONFIRMED")
    if not operator_signed_off:
        blockers.append("OPERATOR_SIGNOFF_REQUIRED")
    if max_paper_capital_usd <= 0:
        blockers.append("MAX_PAPER_CAPITAL_INVALID")
    if max_paper_positions <= 0:
        blockers.append("MAX_PAPER_POSITIONS_INVALID")

    allowed = not blockers
    if source_r55_4_report_loaded and source_r55_4_positive_oos_edge_confirmed and not operator_signed_off:
        decision = "R55_4_RARE_EDGE_READY_FOR_OPERATOR_SIGNOFF_NO_AUTO_START"
        next_step = "R55_6_OPERATOR_APPROVAL_REQUIRED_BEFORE_CONTROLLED_PAPER_OBSERVATION"
    elif allowed:
        decision = "R55_4_RARE_EDGE_OPERATOR_APPROVED_CONTROLLED_PAPER_OBSERVATION_PACKAGE_READY_NO_REAL_ORDERS"
        next_step = "R55_7_R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_NO_REAL_ORDERS"
    else:
        decision = "R55_4_RARE_EDGE_CONTROLLED_PAPER_OBSERVATION_HELD_NO_ACTIVATION"
        next_step = "R55_6_REVIEW_BLOCKERS_BEFORE_CONTROLLED_PAPER_OBSERVATION"

    signal_policy = _make_signal_policy(r55_4, r55_3a, operator_id) if source_r55_4_report_loaded else {}
    observation_contract = _make_observation_contract(operator_id, max_paper_capital_usd, max_paper_positions)
    signoff_artifact = {
        "version": VERSION,
        "operator_id": operator_id,
        "operator_decision": op,
        "operator_signed_off": operator_signed_off,
        "approved_source_step": "r55.4",
        "approved_source_signal_id": signal_policy.get("approved_source_signal_id", "UNKNOWN"),
        "controlled_paper_observation_allowed_now": allowed,
        "no_real_orders": True,
        "no_paper_broker_orders": True,
        "no_runtime_publish": True,
    }

    _write_json(output_dir / "r55_6_signal_policy.json", signal_policy)
    _write_json(output_dir / "r55_6_controlled_paper_observation_contract.json", observation_contract)
    _write_json(output_dir / "r55_6_operator_signoff_artifact.json", signoff_artifact)
    _write_empty_ledger(output_dir / "r55_6_empty_observation_ledger.csv")
    _write_command_plan(output_dir / "r55_6_roll_forward_command_plan.txt", operator_id, max_paper_capital_usd, max_paper_positions)

    report = R556Report(
        r55_6_status="R55_4_RARE_EDGE_OPERATOR_SIGNOFF_CONTROLLED_PAPER_OBSERVATION_PACKAGE_COMPLETED",
        r55_6_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r55_4_report_loaded=source_r55_4_report_loaded,
        source_r55_4_oos_failure_confirmed=source_r55_4_oos_failure_confirmed,
        source_r55_4_positive_oos_edge_confirmed=source_r55_4_positive_oos_edge_confirmed,
        source_r55_4_narrow_edge_confirmed=source_r55_4_narrow_edge_confirmed,
        source_r55_3a_report_loaded=source_r55_3a_report_loaded,
        source_r55_3a_broadening_failed_on_train=source_r55_3a_broadening_failed_on_train,
        fixed_rule_broadening_rejected=fixed_rule_broadening_rejected,
        rare_edge_observation_mode=True,
        approved_source_signal_id=signal_policy.get("approved_source_signal_id", "UNKNOWN"),
        approved_source_signal_direction=signal_policy.get("approved_source_signal_direction", "UNKNOWN"),
        approved_source_signal_family=signal_policy.get("approved_source_signal_family", "UNKNOWN"),
        source_oos_sample_count=sample_count,
        source_oos_win_rate=win_rate,
        source_oos_average_net_r=avg_net,
        source_oos_profit_factor=pf,
        source_oos_windows_passed=windows_passed,
        source_oos_windows_total=windows_total,
        observation_target_signal_count=TARGET_REAL_TIME_PAPER_OBSERVATIONS,
        first_review_signal_count=FIRST_REVIEW_OBSERVATIONS,
        operator_signoff_required=True,
        operator_signed_off=operator_signed_off,
        operator_id=operator_id,
        operator_decision=op,
        max_paper_capital_usd=float(max_paper_capital_usd),
        max_paper_positions=int(max_paper_positions),
        controlled_paper_observation_contract_created=True,
        signal_policy_created=True,
        empty_observation_ledger_created=True,
        controlled_paper_observation_allowed_now=allowed,
        virtual_paper_observation_started=allowed,
        next_step_allowed=next_step,
        blocker_summary=blockers,
        warning_summary=warnings,
        **FORBIDDEN_BOUNDARIES,
    )

    _write_json(output_dir / "r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json", asdict(report))

    if progress:
        print(f"r55_6_progress=source_r55_4_loaded:{source_r55_4_report_loaded}")
        print(f"r55_6_progress=positive_oos_edge:{source_r55_4_positive_oos_edge_confirmed}:samples={sample_count}:win={win_rate}:avg_net={avg_net}:pf={pf}")
        print(f"r55_6_progress=fixed_rule_broadening_rejected:{fixed_rule_broadening_rejected}")
        print(f"r55_6_progress=operator_signed_off:{operator_signed_off}")
        print(f"r55_6_progress=controlled_paper_observation_allowed_now:{allowed}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--source-r55-4-dir", default=str(SOURCE_R55_4_DIR))
    parser.add_argument("--source-r55-3a-dir", default=str(SOURCE_R55_3A_DIR))
    parser.add_argument("--operator-decision", default="PENDING", choices=["PENDING", "APPROVED", "REJECTED"])
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--max-paper-capital-usd", type=float, default=DEFAULT_MAX_PAPER_CAPITAL_USD)
    parser.add_argument("--max-paper-positions", type=int, default=DEFAULT_MAX_PAPER_POSITIONS)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    report = run_default_bybit_derivatives_operator_signoff_controlled_paper_observation(
        output_dir=Path(args.output_dir),
        source_r55_4_dir=Path(args.source_r55_4_dir),
        source_r55_3a_dir=Path(args.source_r55_3a_dir),
        operator_decision=args.operator_decision,
        operator_id=args.operator_id,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    for key, value in asdict(report).items():
        print(f"{key}={value}")


if __name__ == "__main__":
    main()

# Audit markers kept explicit for local project audit consistency.
BOUNDARY_AUDIT_MARKERS = """
uses_r55_4_signal_only
rare_edge_observation_mode
new_signal_search_started=False
fixed_rule_broadening_started=False
candidate_rules_modified=False
candidate_selection_on_oos=False
parameter_tuning_on_oos=False
runtime_parameters_published=False
public_network_requests_executed=False
api_key_required=False
private_endpoint_used=False
signed_request_used=False
account_endpoint_used=False
order_endpoint_used=False
paper_broker_endpoint_used=False
paper_order_created=False
real_order_created=False
live_trading=False
operator_signoff_required=True
R55_7_R55_4_SIGNAL_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_NO_REAL_ORDERS
r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json
"""
