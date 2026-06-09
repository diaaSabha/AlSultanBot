"""
r57.7 — Controlled Paper Portfolio Start Review
Validate start readiness for integrated 2 SHORT + 1 LONG hedge portfolio.

Boundaries:
- No orders
- No live trading
- No runtime activation
- No network
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.57-r57.7"
STEP_NAME = "Controlled Paper Portfolio Start Review"

MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_6_REPORT_JSON = "r57_6_long_short_portfolio_integration_contract_review_report.json"

REPORT_JSON = "r57_7_controlled_paper_portfolio_start_review_report.json"
START_READINESS_CHECKLIST_CSV = "r57_7_start_readiness_checklist.csv"
INTEGRATED_PORTFOLIO_START_STATE_CSV = "r57_7_integrated_portfolio_start_state.csv"
OPERATOR_REVIEW_REQUIREMENTS_CSV = "r57_7_operator_review_requirements.csv"
RUNTIME_BLOCKERS_CSV = "r57_7_runtime_blockers.csv"
SAFETY_REVIEW_CSV = "r57_7_safety_review.csv"
START_CONTRACT_JSON = "r57_7_controlled_paper_portfolio_start_contract.json"

DECISION_PASSED = (
    "R57_7_CONTROLLED_PAPER_PORTFOLIO_START_REVIEW_PASSED_"
    "READY_FOR_R57_8_OPERATOR_APPROVAL_AND_MANUAL_START_PACKAGE_NO_ACTIVATION"
)
DECISION_HELD = "R57_7_CONTROLLED_PAPER_PORTFOLIO_START_REVIEW_HELD_NO_ACTIVATION"

REQUIRED_SOURCE_TRUE_FIELDS = (
    "source_r57_5_passed",
    "source_shadow_observation_passed",
    "portfolio_integration_contract_passed",
    "allocation_contract_passed",
    "exposure_caps_passed",
    "conflict_handling_passed",
    "kill_switch_contract_passed",
    "safety_review_passed",
    "risk_engine_final_authority",
    "r57_6_passed",
)

REQUIRED_SOURCE_COUNTS = {
    "portfolio_edge_count": 3,
    "short_edge_count": 2,
    "long_edge_count": 1,
}

EXPECTED_SHORT_RISK_BUDGET_PERCENT = 80.0
EXPECTED_LONG_HEDGE_RISK_BUDGET_PERCENT = 20.0
EXPECTED_GROSS_RISK_BUDGET_CAP_PERCENT = 100.0


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def boolish(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "pass", "passed"}
    return False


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


def ensure_output_dir(project_root: Path, memory_dir: Optional[Path] = None) -> Path:
    out_dir = memory_dir if memory_dir is not None else project_root / MEMORY_SUBDIR
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object at {path}")
    return data


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    if fieldnames is None:
        seen: List[str] = []
        for row in rows:
            for key in row.keys():
                if key not in seen:
                    seen.append(key)
        fieldnames = seen or ["empty"]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def source_report_path(project_root: Path, memory_dir: Optional[Path] = None) -> Path:
    base = memory_dir if memory_dir is not None else project_root / MEMORY_SUBDIR
    return base / SOURCE_R57_6_REPORT_JSON


def build_readiness_checklist(source: Dict[str, Any], source_loaded: bool) -> Tuple[List[Dict[str, Any]], List[str]]:
    rows: List[Dict[str, Any]] = []
    blockers: List[str] = []

    def add_check(name: str, passed: bool, detail: Any = "") -> None:
        rows.append({"check_name": name, "passed": bool(passed), "detail": detail})
        if not passed:
            blockers.append(name)

    add_check("SOURCE_R57_6_REPORT_LOADED", source_loaded, source.get("report_path", ""))

    for field in REQUIRED_SOURCE_TRUE_FIELDS:
        passed = boolish(source.get(field))
        add_check(f"SOURCE_TRUE_FIELD:{field}", passed, source.get(field))

    for field, expected in REQUIRED_SOURCE_COUNTS.items():
        observed = as_int(source.get(field), -1)
        add_check(f"SOURCE_COUNT_FIELD:{field}", observed == expected, f"observed={observed}; expected={expected}")

    gross_cap = as_float(source.get("gross_risk_budget_cap_percent"), -1.0)
    short_budget = as_float(source.get("short_total_risk_budget_percent"), -1.0)
    long_budget = as_float(source.get("long_hedge_risk_budget_percent"), -1.0)
    add_check(
        "GROSS_RISK_BUDGET_CAP_100_PERCENT",
        abs(gross_cap - EXPECTED_GROSS_RISK_BUDGET_CAP_PERCENT) <= 1e-9,
        gross_cap,
    )
    add_check(
        "SHORT_TOTAL_RISK_BUDGET_80_PERCENT",
        abs(short_budget - EXPECTED_SHORT_RISK_BUDGET_PERCENT) <= 1e-9,
        short_budget,
    )
    add_check(
        "LONG_HEDGE_RISK_BUDGET_20_PERCENT",
        abs(long_budget - EXPECTED_LONG_HEDGE_RISK_BUDGET_PERCENT) <= 1e-9,
        long_budget,
    )
    add_check(
        "BUDGETS_SUM_TO_100_PERCENT",
        abs((short_budget + long_budget) - EXPECTED_GROSS_RISK_BUDGET_CAP_PERCENT) <= 1e-9,
        short_budget + long_budget,
    )

    # No activation in r57.7. This step may approve readiness only, not start runtime.
    add_check("NO_PAPER_ORDER_REQUEST_CREATED", not boolish(source.get("paper_order_request_created")), source.get("paper_order_request_created"))
    add_check("NO_REAL_ORDER_REQUEST_CREATED", not boolish(source.get("real_order_request_created")), source.get("real_order_request_created"))
    add_check("NO_REAL_ORDER_SUBMITTED", not boolish(source.get("real_order_submitted")), source.get("real_order_submitted"))
    add_check("NO_LIVE_TRADING", not boolish(source.get("live_trading")), source.get("live_trading"))
    add_check("NO_NETWORK_USED", not boolish(source.get("network_used")), source.get("network_used"))
    add_check("NO_RUNNER_EXECUTION_STARTED", not boolish(source.get("runner_execution_started")), source.get("runner_execution_started"))
    add_check("NO_RUNTIME_ACTIVATION_CREATED", not boolish(source.get("runtime_activation_created")), source.get("runtime_activation_created"))

    return rows, blockers


def build_portfolio_state(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    selected_candidate = source.get("selected_candidate_id", "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90")
    selected_mechanism = source.get("selected_mechanism", "MARKET_WIDE_UPSIDE_BREADTH")
    return [
        {
            "edge_role": "SHORT_EDGE_1",
            "edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
            "direction": "SHORT",
            "integration_status": "READY_FOR_CONTROLLED_PAPER_REVIEW_ONLY",
            "risk_budget_percent": 40.0,
            "runtime_enabled": False,
        },
        {
            "edge_role": "SHORT_EDGE_2",
            "edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
            "direction": "SHORT",
            "integration_status": "READY_FOR_CONTROLLED_PAPER_REVIEW_ONLY",
            "risk_budget_percent": 40.0,
            "runtime_enabled": False,
        },
        {
            "edge_role": "LONG_HEDGE",
            "edge_id": selected_candidate,
            "direction": "LONG",
            "mechanism": selected_mechanism,
            "integration_status": "READY_FOR_CONTROLLED_PAPER_REVIEW_ONLY",
            "risk_budget_percent": 20.0,
            "runtime_enabled": False,
        },
    ]


def build_operator_requirements() -> List[Dict[str, Any]]:
    requirements = [
        "operator_acknowledges_2_short_1_long_portfolio",
        "operator_acknowledges_no_real_orders",
        "operator_acknowledges_no_private_or_signed_endpoints",
        "operator_acknowledges_risk_engine_final_authority",
        "operator_acknowledges_kill_switch_rules",
        "operator_acknowledges_portfolio_risk_budgets_80_20",
        "operator_acknowledges_manual_start_package_required",
    ]
    return [
        {
            "requirement": item,
            "required_before_start": True,
            "satisfied_in_r57_7": False,
            "reason": "r57.7 is start readiness review only; operator approval belongs to the next manual package.",
        }
        for item in requirements
    ]


def build_runtime_blockers() -> List[Dict[str, Any]]:
    return [
        {
            "runtime_blocker": "OPERATOR_APPROVAL_NOT_GRANTED_IN_R57_7",
            "active": True,
            "reason": "No activation step. r57.7 only validates controlled paper portfolio start readiness.",
        },
        {
            "runtime_blocker": "MANUAL_START_PACKAGE_NOT_CREATED_IN_R57_7",
            "active": True,
            "reason": "Separate r57.8 package must handle operator approval/manual start review.",
        },
        {
            "runtime_blocker": "RUNTIME_ACTIVATION_FORBIDDEN_IN_R57_7",
            "active": True,
            "reason": "No Orders / No Live Trading / No Runtime Activation.",
        },
    ]


def build_safety_review() -> List[Dict[str, Any]]:
    return [
        {"safety_field": "paper_order_request_created", "value": False, "passed": True},
        {"safety_field": "real_order_request_created", "value": False, "passed": True},
        {"safety_field": "real_order_submitted", "value": False, "passed": True},
        {"safety_field": "live_trading", "value": False, "passed": True},
        {"safety_field": "network_used", "value": False, "passed": True},
        {"safety_field": "runner_execution_started", "value": False, "passed": True},
        {"safety_field": "runtime_activation_created", "value": False, "passed": True},
        {"safety_field": "risk_engine_final_authority", "value": True, "passed": True},
    ]


def run_review(project_root: Path, memory_dir: Optional[Path] = None, overwrite: bool = False) -> Dict[str, Any]:
    project_root = Path(project_root)
    out_dir = ensure_output_dir(project_root, memory_dir)
    src_path = source_report_path(project_root, out_dir)

    source_loaded = src_path.exists()
    source: Dict[str, Any] = {}
    blocker_summary: List[str] = []
    if source_loaded:
        try:
            source = read_json(src_path)
        except Exception as exc:  # pragma: no cover - defensive path
            source = {"source_read_error": str(exc)}
            source_loaded = False
            blocker_summary.append("SOURCE_R57_6_REPORT_READ_ERROR")
    else:
        blocker_summary.append("SOURCE_R57_6_REPORT_MISSING")

    checklist, checklist_blockers = build_readiness_checklist(source, source_loaded)
    blocker_summary.extend(checklist_blockers)

    readiness_passed = source_loaded and not checklist_blockers
    portfolio_state = build_portfolio_state(source)
    operator_requirements = build_operator_requirements()
    runtime_blockers = build_runtime_blockers()
    safety_review = build_safety_review()

    integration_contract_created = readiness_passed
    operator_approval_required = True
    operator_approval_granted = False
    controlled_paper_portfolio_start_ready = readiness_passed
    controlled_paper_portfolio_start_allowed = False
    paper_portfolio_start_allowed = False
    manual_start_package_required = readiness_passed
    runtime_activation_created = False
    runner_execution_started = False

    r57_7_passed = readiness_passed
    decision = DECISION_PASSED if r57_7_passed else DECISION_HELD

    report: Dict[str, Any] = {
        "r57_7_status": "CONTROLLED_PAPER_PORTFOLIO_START_REVIEW_COMPLETED",
        "r57_7_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now_iso(),
        "source_r57_6_report_loaded": source_loaded,
        "source_r57_6_passed": boolish(source.get("r57_6_passed")),
        "source_portfolio_integration_contract_passed": boolish(source.get("portfolio_integration_contract_passed")),
        "source_allocation_contract_passed": boolish(source.get("allocation_contract_passed")),
        "source_exposure_caps_passed": boolish(source.get("exposure_caps_passed")),
        "source_conflict_handling_passed": boolish(source.get("conflict_handling_passed")),
        "source_kill_switch_contract_passed": boolish(source.get("kill_switch_contract_passed")),
        "source_risk_engine_final_authority": boolish(source.get("risk_engine_final_authority")),
        "selected_candidate_id": source.get("selected_candidate_id", "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90"),
        "selected_mechanism": source.get("selected_mechanism", "MARKET_WIDE_UPSIDE_BREADTH"),
        "portfolio_edge_count": as_int(source.get("portfolio_edge_count"), 0),
        "short_edge_count": as_int(source.get("short_edge_count"), 0),
        "long_edge_count": as_int(source.get("long_edge_count"), 0),
        "gross_risk_budget_cap_percent": as_float(source.get("gross_risk_budget_cap_percent"), 0.0),
        "short_total_risk_budget_percent": as_float(source.get("short_total_risk_budget_percent"), 0.0),
        "long_hedge_risk_budget_percent": as_float(source.get("long_hedge_risk_budget_percent"), 0.0),
        "start_readiness_check_count": len(checklist),
        "start_readiness_pass_count": sum(1 for row in checklist if boolish(row.get("passed"))),
        "start_readiness_failure_count": sum(1 for row in checklist if not boolish(row.get("passed"))),
        "controlled_paper_portfolio_start_review_passed": readiness_passed,
        "portfolio_start_readiness_passed": readiness_passed,
        "integration_contract_created": integration_contract_created,
        "operator_approval_required": operator_approval_required,
        "operator_approval_granted": operator_approval_granted,
        "manual_start_package_required": manual_start_package_required,
        "controlled_paper_portfolio_start_ready": controlled_paper_portfolio_start_ready,
        "controlled_paper_portfolio_start_allowed": controlled_paper_portfolio_start_allowed,
        "paper_portfolio_start_allowed": paper_portfolio_start_allowed,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runner_execution_started": runner_execution_started,
        "runtime_activation_created": runtime_activation_created,
        "safety_review_passed": all(boolish(row.get("passed")) for row in safety_review),
        "risk_engine_final_authority": boolish(source.get("risk_engine_final_authority")),
        "r57_7_passed": r57_7_passed,
        "next_step_allowed": "R57_8_OPERATOR_APPROVAL_AND_MANUAL_START_PACKAGE_NO_ACTIVATION" if r57_7_passed else None,
        "blocker_summary": blocker_summary,
    }

    start_contract = {
        "version": VERSION,
        "contract_type": "CONTROLLED_PAPER_PORTFOLIO_START_REVIEW_ONLY",
        "created_utc": report["created_utc"],
        "portfolio_state": portfolio_state,
        "operator_approval_required": operator_approval_required,
        "operator_approval_granted": operator_approval_granted,
        "manual_start_package_required": manual_start_package_required,
        "controlled_paper_portfolio_start_ready": controlled_paper_portfolio_start_ready,
        "controlled_paper_portfolio_start_allowed": controlled_paper_portfolio_start_allowed,
        "runtime_activation_created": runtime_activation_created,
        "runner_execution_started": runner_execution_started,
        "risk_engine_final_authority": report["risk_engine_final_authority"],
        "runtime_blockers": runtime_blockers,
    }

    if not overwrite:
        for filename in (REPORT_JSON, START_CONTRACT_JSON):
            if (out_dir / filename).exists():
                raise FileExistsError(f"Output already exists: {out_dir / filename}. Use --overwrite.")

    write_json(out_dir / REPORT_JSON, report)
    write_json(out_dir / START_CONTRACT_JSON, start_contract)
    write_csv(out_dir / START_READINESS_CHECKLIST_CSV, checklist)
    write_csv(out_dir / INTEGRATED_PORTFOLIO_START_STATE_CSV, portfolio_state)
    write_csv(out_dir / OPERATOR_REVIEW_REQUIREMENTS_CSV, operator_requirements)
    write_csv(out_dir / RUNTIME_BLOCKERS_CSV, runtime_blockers)
    write_csv(out_dir / SAFETY_REVIEW_CSV, safety_review)

    report["report_path"] = str(out_dir / REPORT_JSON)
    # Rewrite once with report_path included.
    write_json(out_dir / REPORT_JSON, report)
    return report


def print_report(report: Dict[str, Any]) -> None:
    ordered_keys = [
        "r57_7_status",
        "r57_7_decision",
        "version",
        "source_r57_6_report_loaded",
        "source_r57_6_passed",
        "source_portfolio_integration_contract_passed",
        "source_allocation_contract_passed",
        "source_exposure_caps_passed",
        "source_conflict_handling_passed",
        "source_kill_switch_contract_passed",
        "source_risk_engine_final_authority",
        "selected_candidate_id",
        "selected_mechanism",
        "portfolio_edge_count",
        "short_edge_count",
        "long_edge_count",
        "gross_risk_budget_cap_percent",
        "short_total_risk_budget_percent",
        "long_hedge_risk_budget_percent",
        "start_readiness_check_count",
        "start_readiness_pass_count",
        "start_readiness_failure_count",
        "controlled_paper_portfolio_start_review_passed",
        "portfolio_start_readiness_passed",
        "integration_contract_created",
        "operator_approval_required",
        "operator_approval_granted",
        "manual_start_package_required",
        "controlled_paper_portfolio_start_ready",
        "controlled_paper_portfolio_start_allowed",
        "paper_portfolio_start_allowed",
        "safety_review_passed",
        "risk_engine_final_authority",
        "r57_7_passed",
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


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=".", help="Project root. Defaults to current directory.")
    parser.add_argument("--memory-dir", default=None, help="Optional override for output/source memory directory.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing outputs.")
    parser.add_argument("--progress", action="store_true", help="Print progress summary.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    project_root = Path(args.project_root).resolve()
    memory_dir = Path(args.memory_dir).resolve() if args.memory_dir else None
    report = run_review(project_root, memory_dir, overwrite=args.overwrite)
    if args.progress:
        print_report(report)
    return 0 if report.get("r57_7_passed") else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
