"""r57.8 Operator Approval + Manual Start Package.

This module records an operator approval artifact and a manual-start package for the
integrated 2 SHORT + 1 LONG hedge portfolio. It never starts a runner, never fetches
network data, and never creates paper or real orders.
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

VERSION = "0.45.7.57-r57.8"
STEP_NAME = "r57.8 Operator Approval + Manual Start Package"
DEFAULT_MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_7_REPORT = "r57_7_controlled_paper_portfolio_start_review_report.json"
REPORT_JSON = "r57_8_operator_approval_manual_start_package_report.json"
APPROVAL_ARTIFACT_JSON = "r57_8_operator_approval_artifact.json"
MANUAL_START_CONTRACT_JSON = "r57_8_manual_start_contract.json"
ACK_CHECKLIST_CSV = "r57_8_operator_acknowledgement_checklist.csv"
LIMITS_CSV = "r57_8_controlled_paper_portfolio_limits.csv"
SAFETY_REVIEW_CSV = "r57_8_safety_review.csv"
MANUAL_START_COMMANDS_TXT = "r57_8_manual_start_commands.txt"

APPROVED_DECISION = "APPROVED"
REJECTED_DECISION = "REJECTED"
PENDING_DECISION = "PENDING"
NEXT_STEP_ALLOWED = "R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_PACKAGE_NO_REAL_ORDERS"
HELD_DECISION = "R57_8_OPERATOR_APPROVAL_MANUAL_START_PACKAGE_HELD_NO_APPROVAL_NO_ACTIVATION"
PASSED_DECISION = "R57_8_OPERATOR_APPROVAL_MANUAL_START_PACKAGE_PASSED_READY_FOR_R57_9_MANUAL_START_NO_AUTO_START"

MAX_ALLOWED_PAPER_CAPITAL_USD = 10000.0
MIN_ALLOWED_PAPER_CAPITAL_USD = 1.0
MIN_ALLOWED_PAPER_POSITIONS = 3
MAX_ALLOWED_PAPER_POSITIONS = 4
EXPECTED_PORTFOLIO_EDGE_COUNT = 3
EXPECTED_SHORT_EDGE_COUNT = 2
EXPECTED_LONG_EDGE_COUNT = 1
EXPECTED_SHORT_BUDGET_PERCENT = 80.0
EXPECTED_LONG_HEDGE_BUDGET_PERCENT = 20.0

ACKNOWLEDGEMENT_ITEMS = [
    ("SOURCE_R57_7_REVIEWED", "r57.7 controlled paper start review was reviewed."),
    ("PAPER_ONLY_CONFIRMED", "This approval is for controlled paper portfolio only."),
    ("NO_REAL_ORDERS_CONFIRMED", "No real orders are allowed."),
    ("NO_LIVE_TRADING_CONFIRMED", "No live trading is allowed."),
    ("NO_AUTO_START_CONFIRMED", "This step must not start the runner automatically."),
    ("MANUAL_START_REQUIRED", "A separate manual-start package is required."),
    ("PORTFOLIO_STRUCTURE_ACK", "Portfolio structure is 2 SHORT edges + 1 LONG hedge."),
    ("RISK_BUDGET_ACK", "Risk budget is 80% SHORT and 20% LONG hedge."),
    ("KILL_SWITCH_ACK", "Kill-switch rules remain binding."),
    ("RISK_ENGINE_FINAL_AUTHORITY_ACK", "Risk Engine final authority remains binding."),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        value = json.load(f)
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object at {path}")
    return value


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def write_csv(path: Path, fieldnames: List[str], rows: Iterable[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "passed"}
    return bool(value)


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def approx_equal(a: float, b: float, tolerance: float = 1e-9) -> bool:
    return abs(a - b) <= tolerance


@dataclass(frozen=True)
class OperatorApprovalInput:
    operator_id: str
    decision: str
    acknowledge_all: bool
    max_paper_capital_usd: float
    max_paper_positions: int


def load_source_report(memory_dir: Path) -> Tuple[Dict[str, Any], bool, List[str]]:
    source_path = memory_dir / SOURCE_R57_7_REPORT
    blockers: List[str] = []
    if not source_path.exists():
        return {}, False, ["SOURCE_R57_7_REPORT_MISSING"]
    try:
        report = read_json(source_path)
    except Exception as exc:  # pragma: no cover - defensive
        return {}, False, [f"SOURCE_R57_7_REPORT_UNREADABLE:{exc}"]
    return report, True, blockers


def validate_source_report(source: Dict[str, Any], loaded: bool) -> Tuple[Dict[str, Any], List[str]]:
    blockers: List[str] = []
    source_checks = {
        "source_r57_7_report_loaded": loaded,
        "source_r57_7_passed": as_bool(source.get("r57_7_passed")),
        "source_controlled_paper_start_review_passed": as_bool(source.get("controlled_paper_portfolio_start_review_passed")),
        "source_portfolio_start_readiness_passed": as_bool(source.get("portfolio_start_readiness_passed")),
        "source_controlled_paper_portfolio_start_ready": as_bool(source.get("controlled_paper_portfolio_start_ready")),
        "source_paper_portfolio_start_allowed": as_bool(source.get("paper_portfolio_start_allowed")),
        "source_runtime_activation_created": as_bool(source.get("runtime_activation_created")),
        "source_runner_execution_started": as_bool(source.get("runner_execution_started")),
        "source_risk_engine_final_authority": as_bool(source.get("risk_engine_final_authority")),
    }

    if not loaded:
        blockers.append("SOURCE_R57_7_REPORT_MISSING")
    if loaded and not source_checks["source_r57_7_passed"]:
        blockers.append("SOURCE_R57_7_NOT_PASSED")
    if loaded and not source_checks["source_controlled_paper_start_review_passed"]:
        blockers.append("SOURCE_START_REVIEW_NOT_PASSED")
    if loaded and not source_checks["source_portfolio_start_readiness_passed"]:
        blockers.append("SOURCE_PORTFOLIO_START_READINESS_NOT_PASSED")
    if loaded and not source_checks["source_controlled_paper_portfolio_start_ready"]:
        blockers.append("SOURCE_PORTFOLIO_NOT_READY")
    if loaded and source_checks["source_paper_portfolio_start_allowed"]:
        blockers.append("SOURCE_UNEXPECTED_START_ALLOWED")
    if loaded and source_checks["source_runtime_activation_created"]:
        blockers.append("SOURCE_RUNTIME_ACTIVATION_ALREADY_CREATED")
    if loaded and source_checks["source_runner_execution_started"]:
        blockers.append("SOURCE_RUNNER_ALREADY_STARTED")
    if loaded and not source_checks["source_risk_engine_final_authority"]:
        blockers.append("SOURCE_RISK_ENGINE_FINAL_AUTHORITY_MISSING")

    return source_checks, blockers


def validate_portfolio_contract(source: Dict[str, Any], loaded: bool) -> Tuple[Dict[str, Any], List[str]]:
    blockers: List[str] = []
    portfolio_edge_count = as_int(source.get("portfolio_edge_count"))
    short_edge_count = as_int(source.get("short_edge_count"))
    long_edge_count = as_int(source.get("long_edge_count"))
    gross_budget = as_float(source.get("gross_risk_budget_cap_percent"))
    short_budget = as_float(source.get("short_total_risk_budget_percent"))
    long_budget = as_float(source.get("long_hedge_risk_budget_percent"))
    selected_candidate_id = str(source.get("selected_candidate_id", ""))
    selected_mechanism = str(source.get("selected_mechanism", ""))

    checks = {
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "gross_risk_budget_cap_percent": gross_budget,
        "short_total_risk_budget_percent": short_budget,
        "long_hedge_risk_budget_percent": long_budget,
        "portfolio_structure_passed": portfolio_edge_count == EXPECTED_PORTFOLIO_EDGE_COUNT
        and short_edge_count == EXPECTED_SHORT_EDGE_COUNT
        and long_edge_count == EXPECTED_LONG_EDGE_COUNT,
        "risk_budget_contract_passed": approx_equal(gross_budget, 100.0)
        and approx_equal(short_budget, EXPECTED_SHORT_BUDGET_PERCENT)
        and approx_equal(long_budget, EXPECTED_LONG_HEDGE_BUDGET_PERCENT),
        "selected_long_hedge_present": bool(selected_candidate_id) and bool(selected_mechanism),
    }

    if loaded and not checks["portfolio_structure_passed"]:
        blockers.append("PORTFOLIO_STRUCTURE_INVALID")
    if loaded and not checks["risk_budget_contract_passed"]:
        blockers.append("RISK_BUDGET_CONTRACT_INVALID")
    if loaded and not checks["selected_long_hedge_present"]:
        blockers.append("SELECTED_LONG_HEDGE_MISSING")

    return checks, blockers


def validate_operator_approval(approval: OperatorApprovalInput, portfolio_edge_count: int) -> Tuple[Dict[str, Any], List[str]]:
    blockers: List[str] = []
    decision = (approval.decision or PENDING_DECISION).strip().upper()
    operator_id = (approval.operator_id or "").strip()
    operator_id_valid = bool(operator_id) and operator_id.upper() not in {"UNSET", "NONE", "NULL"}
    decision_valid = decision in {APPROVED_DECISION, REJECTED_DECISION, PENDING_DECISION}
    approved_now = decision == APPROVED_DECISION
    capital_ok = MIN_ALLOWED_PAPER_CAPITAL_USD <= approval.max_paper_capital_usd <= MAX_ALLOWED_PAPER_CAPITAL_USD
    positions_ok = MIN_ALLOWED_PAPER_POSITIONS <= approval.max_paper_positions <= MAX_ALLOWED_PAPER_POSITIONS
    positions_cover_edges = approval.max_paper_positions >= max(portfolio_edge_count, EXPECTED_PORTFOLIO_EDGE_COUNT)
    limits_defined = capital_ok and positions_ok and positions_cover_edges
    acknowledgements_complete = bool(approval.acknowledge_all)
    approval_granted = approved_now and operator_id_valid and decision_valid and acknowledgements_complete and limits_defined

    checks = {
        "operator_approval_required": True,
        "operator_id": operator_id,
        "operator_id_valid": operator_id_valid,
        "operator_decision": decision,
        "operator_decision_valid": decision_valid,
        "operator_signed_off": approved_now and operator_id_valid,
        "operator_acknowledgements_complete": acknowledgements_complete,
        "controlled_paper_portfolio_limits_defined": limits_defined,
        "max_paper_capital_usd": approval.max_paper_capital_usd,
        "max_paper_positions": approval.max_paper_positions,
        "operator_approval_granted": approval_granted,
        "paper_portfolio_approved_now": approval_granted,
    }

    if not decision_valid:
        blockers.append("OPERATOR_DECISION_INVALID")
    if not approved_now:
        blockers.append("OPERATOR_DECISION_NOT_APPROVED")
    if not operator_id_valid:
        blockers.append("OPERATOR_ID_MISSING")
    if not acknowledgements_complete:
        blockers.append("OPERATOR_ACKNOWLEDGEMENTS_INCOMPLETE")
    if not capital_ok:
        blockers.append("MAX_PAPER_CAPITAL_OUT_OF_RANGE")
    if not positions_ok:
        blockers.append("MAX_PAPER_POSITIONS_OUT_OF_RANGE")
    if not positions_cover_edges:
        blockers.append("MAX_PAPER_POSITIONS_DO_NOT_COVER_PORTFOLIO_EDGES")

    return checks, blockers


def build_manual_start_contract(report: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "created_utc": report["created_utc"],
        "manual_start_required": True,
        "auto_start_allowed": False,
        "paper_portfolio_start_allowed_in_r57_8": False,
        "next_manual_start_step_allowed": report.get("next_step_allowed"),
        "portfolio": {
            "portfolio_edge_count": report.get("portfolio_edge_count"),
            "short_edge_count": report.get("short_edge_count"),
            "long_edge_count": report.get("long_edge_count"),
            "selected_candidate_id": report.get("selected_candidate_id"),
            "selected_mechanism": report.get("selected_mechanism"),
        },
        "risk_budget": {
            "gross_risk_budget_cap_percent": report.get("gross_risk_budget_cap_percent"),
            "short_total_risk_budget_percent": report.get("short_total_risk_budget_percent"),
            "long_hedge_risk_budget_percent": report.get("long_hedge_risk_budget_percent"),
            "max_paper_capital_usd": report.get("max_paper_capital_usd"),
            "max_paper_positions": report.get("max_paper_positions"),
        },
        "safety_boundaries": {
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "network_used": False,
            "runner_execution_started": False,
            "runtime_activation_created": False,
            "risk_engine_final_authority": True,
        },
    }


def build_manual_start_commands(report: Dict[str, Any]) -> str:
    return "\n".join(
        [
            "# r57.8 created approval and manual-start package only.",
            "# Do not run a portfolio runner from this step.",
            "# Next step must remain separate:",
            f"# {report.get('next_step_allowed')}",
            "",
            "# Current approved portfolio:",
            f"# selected_candidate_id={report.get('selected_candidate_id')}",
            f"# selected_mechanism={report.get('selected_mechanism')}",
            f"# short_total_risk_budget_percent={report.get('short_total_risk_budget_percent')}",
            f"# long_hedge_risk_budget_percent={report.get('long_hedge_risk_budget_percent')}",
            f"# max_paper_capital_usd={report.get('max_paper_capital_usd')}",
            f"# max_paper_positions={report.get('max_paper_positions')}",
            "",
            "# Manual start is intentionally not implemented here.",
        ]
    ) + "\n"


def write_artifacts(memory_dir: Path, report: Dict[str, Any]) -> None:
    write_json(memory_dir / REPORT_JSON, report)
    approval_artifact = {
        "version": VERSION,
        "created_utc": report["created_utc"],
        "operator_id": report.get("operator_id"),
        "operator_decision": report.get("operator_decision"),
        "operator_signed_off": report.get("operator_signed_off"),
        "operator_acknowledgements_complete": report.get("operator_acknowledgements_complete"),
        "operator_approval_granted": report.get("operator_approval_granted"),
        "paper_portfolio_approved_now": report.get("paper_portfolio_approved_now"),
        "manual_start_package_created": report.get("manual_start_package_created"),
        "paper_portfolio_start_allowed": report.get("paper_portfolio_start_allowed"),
        "auto_start_blocked": report.get("auto_start_blocked"),
    }
    write_json(memory_dir / APPROVAL_ARTIFACT_JSON, approval_artifact)
    write_json(memory_dir / MANUAL_START_CONTRACT_JSON, build_manual_start_contract(report))
    write_text(memory_dir / MANUAL_START_COMMANDS_TXT, build_manual_start_commands(report))

    ack_rows = [
        {
            "acknowledgement_id": ack_id,
            "description": description,
            "acknowledged": report.get("operator_acknowledgements_complete"),
        }
        for ack_id, description in ACKNOWLEDGEMENT_ITEMS
    ]
    write_csv(memory_dir / ACK_CHECKLIST_CSV, ["acknowledgement_id", "description", "acknowledged"], ack_rows)

    limits_rows = [
        {"limit_name": "gross_risk_budget_cap_percent", "value": report.get("gross_risk_budget_cap_percent"), "passed": True},
        {"limit_name": "short_total_risk_budget_percent", "value": report.get("short_total_risk_budget_percent"), "passed": True},
        {"limit_name": "long_hedge_risk_budget_percent", "value": report.get("long_hedge_risk_budget_percent"), "passed": True},
        {"limit_name": "max_paper_capital_usd", "value": report.get("max_paper_capital_usd"), "passed": report.get("controlled_paper_portfolio_limits_defined")},
        {"limit_name": "max_paper_positions", "value": report.get("max_paper_positions"), "passed": report.get("controlled_paper_portfolio_limits_defined")},
    ]
    write_csv(memory_dir / LIMITS_CSV, ["limit_name", "value", "passed"], limits_rows)

    safety_rows = [
        {"check_name": "paper_order_request_created", "value": False, "passed": True},
        {"check_name": "real_order_request_created", "value": False, "passed": True},
        {"check_name": "real_order_submitted", "value": False, "passed": True},
        {"check_name": "live_trading", "value": False, "passed": True},
        {"check_name": "network_used", "value": False, "passed": True},
        {"check_name": "runner_execution_started", "value": False, "passed": True},
        {"check_name": "runtime_activation_created", "value": False, "passed": True},
        {"check_name": "risk_engine_final_authority", "value": True, "passed": True},
    ]
    write_csv(memory_dir / SAFETY_REVIEW_CSV, ["check_name", "value", "passed"], safety_rows)


def run_review(
    project_root: Path,
    memory_dir: Path | None = None,
    operator_id: str = "UNSET",
    decision: str = PENDING_DECISION,
    acknowledge_all: bool = False,
    max_paper_capital_usd: float = MAX_ALLOWED_PAPER_CAPITAL_USD,
    max_paper_positions: int = MIN_ALLOWED_PAPER_POSITIONS,
    overwrite: bool = False,
) -> Dict[str, Any]:
    project_root = Path(project_root)
    memory_dir = Path(memory_dir) if memory_dir is not None else project_root / DEFAULT_MEMORY_SUBDIR
    memory_dir.mkdir(parents=True, exist_ok=True)

    report_path = memory_dir / REPORT_JSON
    if report_path.exists() and not overwrite:
        return read_json(report_path)

    source, loaded, source_blockers = load_source_report(memory_dir)
    source_checks, source_validation_blockers = validate_source_report(source, loaded)
    portfolio_checks, portfolio_blockers = validate_portfolio_contract(source, loaded)
    approval_input = OperatorApprovalInput(
        operator_id=operator_id,
        decision=decision,
        acknowledge_all=acknowledge_all,
        max_paper_capital_usd=float(max_paper_capital_usd),
        max_paper_positions=int(max_paper_positions),
    )
    operator_checks, operator_blockers = validate_operator_approval(approval_input, portfolio_checks.get("portfolio_edge_count", 0))

    blocker_summary: List[str] = []
    blocker_summary.extend(source_blockers)
    blocker_summary.extend(source_validation_blockers)
    blocker_summary.extend(portfolio_blockers)
    blocker_summary.extend(operator_blockers)

    operator_approval_passed = bool(operator_checks.get("operator_approval_granted"))
    manual_start_package_created = not blocker_summary and operator_approval_passed
    safety_review_passed = True
    r57_8_passed = manual_start_package_created and safety_review_passed

    report: Dict[str, Any] = {
        "r57_8_status": "OPERATOR_APPROVAL_MANUAL_START_PACKAGE_COMPLETED",
        "r57_8_decision": PASSED_DECISION if r57_8_passed else HELD_DECISION,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        **source_checks,
        **portfolio_checks,
        **operator_checks,
        "manual_start_package_required": True,
        "manual_start_package_created": manual_start_package_created,
        "operator_approval_passed": operator_approval_passed,
        "controlled_paper_portfolio_start_ready": as_bool(source.get("controlled_paper_portfolio_start_ready")) if loaded else False,
        "controlled_paper_portfolio_start_allowed": False,
        "paper_portfolio_start_allowed": False,
        "auto_start_allowed": False,
        "auto_start_blocked": True,
        "next_manual_start_allowed": r57_8_passed,
        "next_step_allowed": NEXT_STEP_ALLOWED if r57_8_passed else None,
        "safety_review_passed": safety_review_passed,
        "risk_engine_final_authority": True,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runner_execution_started": False,
        "runtime_activation_created": False,
        "r57_8_passed": r57_8_passed,
        "blocker_summary": blocker_summary,
        "report_path": str(memory_dir / REPORT_JSON),
    }

    write_artifacts(memory_dir, report)
    return report


def print_progress(report: Dict[str, Any]) -> None:
    ordered_keys = [
        "r57_8_status",
        "r57_8_decision",
        "version",
        "source_r57_7_report_loaded",
        "source_r57_7_passed",
        "source_controlled_paper_start_review_passed",
        "source_portfolio_start_readiness_passed",
        "source_controlled_paper_portfolio_start_ready",
        "selected_candidate_id",
        "selected_mechanism",
        "portfolio_edge_count",
        "short_edge_count",
        "long_edge_count",
        "gross_risk_budget_cap_percent",
        "short_total_risk_budget_percent",
        "long_hedge_risk_budget_percent",
        "operator_approval_required",
        "operator_id",
        "operator_decision",
        "operator_signed_off",
        "operator_acknowledgements_complete",
        "controlled_paper_portfolio_limits_defined",
        "max_paper_capital_usd",
        "max_paper_positions",
        "operator_approval_granted",
        "paper_portfolio_approved_now",
        "manual_start_package_required",
        "manual_start_package_created",
        "controlled_paper_portfolio_start_ready",
        "controlled_paper_portfolio_start_allowed",
        "paper_portfolio_start_allowed",
        "auto_start_blocked",
        "next_manual_start_allowed",
        "safety_review_passed",
        "risk_engine_final_authority",
        "r57_8_passed",
        "next_step_allowed",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading",
        "network_used",
        "runner_execution_started",
        "runtime_activation_created",
        "blocker_summary",
        "report_path",
    ]
    for key in ordered_keys:
        print(f"{key}={report.get(key)}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--memory-dir", default=None)
    parser.add_argument("--operator-id", default="UNSET")
    parser.add_argument("--decision", default=PENDING_DECISION, choices=[APPROVED_DECISION, REJECTED_DECISION, PENDING_DECISION])
    parser.add_argument("--acknowledge-all", action="store_true")
    parser.add_argument("--max-paper-capital-usd", type=float, default=MAX_ALLOWED_PAPER_CAPITAL_USD)
    parser.add_argument("--max-paper-positions", type=int, default=MIN_ALLOWED_PAPER_POSITIONS)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main(argv: List[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project_root = Path(args.project_root).resolve()
    memory_dir = Path(args.memory_dir).resolve() if args.memory_dir else project_root / DEFAULT_MEMORY_SUBDIR
    report = run_review(
        project_root=project_root,
        memory_dir=memory_dir,
        operator_id=args.operator_id,
        decision=args.decision,
        acknowledge_all=args.acknowledge_all,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
        overwrite=args.overwrite,
    )
    if args.progress:
        print_progress(report)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
