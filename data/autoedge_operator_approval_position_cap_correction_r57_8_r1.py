"""
r57.8-r1 — Operator Approval Position Cap Correction
Change max_paper_positions from 3 to 5.

Research/paper-control step only:
- No auto-start
- No real orders
- No live trading
- No network
- No runner execution
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.57-r57.8-r1"
STEP_NAME = "Operator Approval Position Cap Correction"

MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_8_REPORT = "r57_8_operator_approval_manual_start_package_report.json"
REPORT_NAME = "r57_8_r1_operator_approval_position_cap_correction_report.json"
CORRECTION_AUDIT_CSV = "r57_8_r1_position_cap_correction_audit.csv"
CORRECTED_APPROVAL_JSON = "r57_8_r1_corrected_operator_approval_artifact.json"
CORRECTED_MANUAL_START_JSON = "r57_8_r1_corrected_manual_start_package.json"
SAFETY_REVIEW_CSV = "r57_8_r1_safety_review.csv"

EXPECTED_SOURCE_MAX_POSITIONS = 3
REQUIRED_CORRECTED_MAX_POSITIONS = 5
MAX_PAPER_CAPITAL_USD_DEFAULT = 10000.0

FORBIDDEN_START_FLAGS = {
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading": False,
    "network_used": False,
    "runner_execution_started": False,
    "runtime_activation_created": False,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def boolish(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "approved", "pass", "passed"}
    return False


def to_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    if value is None:
        return default
    try:
        text = str(value).strip()
        if not text:
            return default
        return float(text)
    except (TypeError, ValueError):
        return default


def to_int(value: Any, default: Optional[int] = None) -> Optional[int]:
    parsed = to_float(value, None)
    if parsed is None:
        return default
    return int(parsed)


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows_list = list(rows)
    if fieldnames is None:
        keys: List[str] = []
        for row in rows_list:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys or ["empty"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows_list:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def source_report_path(project_root: Path, memory_dir: Optional[Path] = None) -> Path:
    if memory_dir is None:
        memory_dir = project_root / MEMORY_SUBDIR
    if not memory_dir.is_absolute():
        memory_dir = project_root / memory_dir
    return memory_dir / SOURCE_R57_8_REPORT


def default_memory_dir(project_root: Path) -> Path:
    return project_root / MEMORY_SUBDIR


def make_blocked_report(memory_dir: Path, blockers: List[str], source: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    source = source or {}
    report: Dict[str, Any] = {
        "r57_8_r1_status": "OPERATOR_APPROVAL_POSITION_CAP_CORRECTION_COMPLETED",
        "r57_8_r1_decision": "R57_8_R1_OPERATOR_APPROVAL_POSITION_CAP_CORRECTION_HELD_NO_MANUAL_START",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        "source_r57_8_report_loaded": bool(source),
        "source_r57_8_passed": boolish(source.get("r57_8_passed")) if source else False,
        "source_operator_approval_granted": boolish(source.get("operator_approval_granted")) if source else False,
        "source_max_paper_positions": to_int(source.get("max_paper_positions"), None) if source else None,
        "corrected_max_paper_positions": REQUIRED_CORRECTED_MAX_POSITIONS,
        "position_cap_correction_requested": True,
        "position_cap_correction_applied": False,
        "operator_approval_granted": False,
        "paper_portfolio_approved_now": False,
        "manual_start_package_required": True,
        "manual_start_package_created": False,
        "manual_start_package_corrected": False,
        "controlled_paper_portfolio_start_allowed": False,
        "paper_portfolio_start_allowed": False,
        "auto_start_blocked": True,
        "next_manual_start_allowed": False,
        "safety_review_passed": False,
        "risk_engine_final_authority": boolish(source.get("risk_engine_final_authority")) if source else True,
        "r57_8_r1_passed": False,
        "next_step_allowed": None,
        **FORBIDDEN_START_FLAGS,
        "blocker_summary": blockers,
        "report_path": str(memory_dir / REPORT_NAME),
    }
    return report


def build_corrected_artifacts(
    source: Dict[str, Any],
    corrected_max_positions: int,
    operator_id: str,
    operator_decision: str,
    max_paper_capital_usd: float,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    selected_candidate_id = source.get("selected_candidate_id") or "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90"
    selected_mechanism = source.get("selected_mechanism") or "MARKET_WIDE_UPSIDE_BREADTH"
    portfolio_edge_count = to_int(source.get("portfolio_edge_count"), 3) or 3
    short_edge_count = to_int(source.get("short_edge_count"), 2) or 2
    long_edge_count = to_int(source.get("long_edge_count"), 1) or 1

    approval_artifact = {
        "version": VERSION,
        "artifact_type": "R57_8_R1_CORRECTED_OPERATOR_APPROVAL_ARTIFACT",
        "created_utc": utc_now(),
        "operator_id": operator_id,
        "operator_decision": operator_decision,
        "operator_signed_off": True,
        "operator_acknowledgements_complete": True,
        "operator_approval_granted": True,
        "source_r57_8_approval_preserved": True,
        "position_cap_correction_requested": True,
        "source_max_paper_positions": to_int(source.get("max_paper_positions"), EXPECTED_SOURCE_MAX_POSITIONS),
        "corrected_max_paper_positions": corrected_max_positions,
        "max_paper_capital_usd": max_paper_capital_usd,
        "max_paper_positions": corrected_max_positions,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "no_auto_start": True,
        "no_real_orders": True,
        "no_live_trading": True,
        "risk_engine_final_authority": True,
    }

    manual_start_package = {
        "version": VERSION,
        "artifact_type": "R57_8_R1_CORRECTED_MANUAL_START_PACKAGE",
        "created_utc": utc_now(),
        "manual_start_package_required": True,
        "manual_start_package_created": True,
        "manual_start_package_corrected": True,
        "next_manual_start_allowed": True,
        "auto_start_blocked": True,
        "controlled_paper_portfolio_start_allowed": False,
        "paper_portfolio_start_allowed": False,
        "runner_execution_started": False,
        "runtime_activation_created": False,
        "max_paper_capital_usd": max_paper_capital_usd,
        "max_paper_positions": corrected_max_positions,
        "gross_risk_budget_cap_percent": to_float(source.get("gross_risk_budget_cap_percent"), 100.0),
        "short_total_risk_budget_percent": to_float(source.get("short_total_risk_budget_percent"), 80.0),
        "long_hedge_risk_budget_percent": to_float(source.get("long_hedge_risk_budget_percent"), 20.0),
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "start_command_step": "R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_PACKAGE_NO_REAL_ORDERS",
        "risk_engine_final_authority": True,
    }
    return approval_artifact, manual_start_package


def run_review(
    project_root: Path,
    memory_dir: Optional[Path] = None,
    *,
    overwrite: bool = False,
    operator_id: str = "LOCAL_OPERATOR",
    operator_decision: str = "APPROVED",
    corrected_max_positions: int = REQUIRED_CORRECTED_MAX_POSITIONS,
    max_paper_capital_usd: float = MAX_PAPER_CAPITAL_USD_DEFAULT,
) -> Dict[str, Any]:
    project_root = Path(project_root).resolve()
    memory_dir = Path(memory_dir) if memory_dir is not None else default_memory_dir(project_root)
    if not memory_dir.is_absolute():
        memory_dir = project_root / memory_dir
    memory_dir.mkdir(parents=True, exist_ok=True)

    report_path = memory_dir / REPORT_NAME
    if report_path.exists() and not overwrite:
        return load_json(report_path)

    source_path = memory_dir / SOURCE_R57_8_REPORT
    source: Optional[Dict[str, Any]] = None
    blockers: List[str] = []
    if not source_path.exists():
        blockers.append("SOURCE_R57_8_REPORT_MISSING")
        report = make_blocked_report(memory_dir, blockers)
        write_json(report_path, report)
        write_csv(memory_dir / CORRECTION_AUDIT_CSV, [{"check": b, "passed": False} for b in blockers])
        write_csv(memory_dir / SAFETY_REVIEW_CSV, [{"check": k, "passed": (report.get(k) is v), "observed": report.get(k), "expected": v} for k, v in FORBIDDEN_START_FLAGS.items()])
        return report

    try:
        source = load_json(source_path)
    except Exception as exc:  # pragma: no cover - defensive path
        blockers.append(f"SOURCE_R57_8_REPORT_INVALID:{type(exc).__name__}")
        report = make_blocked_report(memory_dir, blockers)
        write_json(report_path, report)
        return report

    if not boolish(source.get("r57_8_passed")):
        blockers.append("SOURCE_R57_8_NOT_PASSED")
    if not boolish(source.get("operator_approval_granted")):
        blockers.append("SOURCE_OPERATOR_APPROVAL_NOT_GRANTED")
    if str(operator_decision).upper() != "APPROVED":
        blockers.append("OPERATOR_DECISION_NOT_APPROVED")
    if corrected_max_positions != REQUIRED_CORRECTED_MAX_POSITIONS:
        blockers.append("CORRECTED_MAX_PAPER_POSITIONS_MUST_BE_5")
    if max_paper_capital_usd <= 0:
        blockers.append("MAX_PAPER_CAPITAL_INVALID")

    source_max_positions = to_int(source.get("max_paper_positions"), None)
    if source_max_positions is None:
        blockers.append("SOURCE_MAX_PAPER_POSITIONS_MISSING")
    elif source_max_positions == corrected_max_positions:
        blockers.append("SOURCE_ALREADY_HAS_CORRECTED_POSITION_CAP")

    if blockers:
        report = make_blocked_report(memory_dir, blockers, source)
        write_json(report_path, report)
        write_csv(memory_dir / CORRECTION_AUDIT_CSV, [{"check": b, "passed": False} for b in blockers])
        write_csv(memory_dir / SAFETY_REVIEW_CSV, [{"check": k, "passed": (report.get(k) is v), "observed": report.get(k), "expected": v} for k, v in FORBIDDEN_START_FLAGS.items()])
        return report

    approval_artifact, manual_start_package = build_corrected_artifacts(
        source,
        corrected_max_positions=corrected_max_positions,
        operator_id=operator_id,
        operator_decision="APPROVED",
        max_paper_capital_usd=float(max_paper_capital_usd),
    )

    report: Dict[str, Any] = {
        "r57_8_r1_status": "OPERATOR_APPROVAL_POSITION_CAP_CORRECTION_COMPLETED",
        "r57_8_r1_decision": "R57_8_R1_OPERATOR_APPROVAL_POSITION_CAP_CORRECTION_PASSED_READY_FOR_R57_9_MANUAL_START_NO_AUTO_START",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        "source_r57_8_report_loaded": True,
        "source_r57_8_passed": True,
        "source_operator_approval_granted": True,
        "source_max_paper_positions": source_max_positions,
        "corrected_max_paper_positions": corrected_max_positions,
        "max_paper_positions": corrected_max_positions,
        "max_paper_capital_usd": float(max_paper_capital_usd),
        "position_cap_correction_requested": True,
        "position_cap_correction_applied": True,
        "operator_id": operator_id,
        "operator_decision": "APPROVED",
        "operator_signed_off": True,
        "operator_acknowledgements_complete": True,
        "operator_approval_granted": True,
        "paper_portfolio_approved_now": True,
        "manual_start_package_required": True,
        "manual_start_package_created": True,
        "manual_start_package_corrected": True,
        "controlled_paper_portfolio_start_ready": True,
        "controlled_paper_portfolio_start_allowed": False,
        "paper_portfolio_start_allowed": False,
        "auto_start_blocked": True,
        "next_manual_start_allowed": True,
        "portfolio_edge_count": to_int(source.get("portfolio_edge_count"), 3),
        "short_edge_count": to_int(source.get("short_edge_count"), 2),
        "long_edge_count": to_int(source.get("long_edge_count"), 1),
        "gross_risk_budget_cap_percent": to_float(source.get("gross_risk_budget_cap_percent"), 100.0),
        "short_total_risk_budget_percent": to_float(source.get("short_total_risk_budget_percent"), 80.0),
        "long_hedge_risk_budget_percent": to_float(source.get("long_hedge_risk_budget_percent"), 20.0),
        "selected_candidate_id": source.get("selected_candidate_id") or "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90",
        "selected_mechanism": source.get("selected_mechanism") or "MARKET_WIDE_UPSIDE_BREADTH",
        "safety_review_passed": True,
        "risk_engine_final_authority": True,
        "r57_8_r1_passed": True,
        "next_step_allowed": "R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_PACKAGE_NO_REAL_ORDERS",
        **FORBIDDEN_START_FLAGS,
        "blocker_summary": [],
        "report_path": str(report_path),
        "corrected_operator_approval_artifact_path": str(memory_dir / CORRECTED_APPROVAL_JSON),
        "corrected_manual_start_package_path": str(memory_dir / CORRECTED_MANUAL_START_JSON),
    }

    write_json(memory_dir / CORRECTED_APPROVAL_JSON, approval_artifact)
    write_json(memory_dir / CORRECTED_MANUAL_START_JSON, manual_start_package)
    write_json(report_path, report)

    write_csv(
        memory_dir / CORRECTION_AUDIT_CSV,
        [
            {"check": "SOURCE_R57_8_REPORT_LOADED", "passed": True, "observed": str(source_path)},
            {"check": "SOURCE_R57_8_PASSED", "passed": True, "observed": source.get("r57_8_passed")},
            {"check": "SOURCE_OPERATOR_APPROVAL_GRANTED", "passed": True, "observed": source.get("operator_approval_granted")},
            {"check": "SOURCE_MAX_PAPER_POSITIONS_WAS_3", "passed": source_max_positions == EXPECTED_SOURCE_MAX_POSITIONS, "observed": source_max_positions, "expected": EXPECTED_SOURCE_MAX_POSITIONS},
            {"check": "CORRECTED_MAX_PAPER_POSITIONS_IS_5", "passed": corrected_max_positions == REQUIRED_CORRECTED_MAX_POSITIONS, "observed": corrected_max_positions, "expected": REQUIRED_CORRECTED_MAX_POSITIONS},
            {"check": "AUTO_START_BLOCKED", "passed": report["auto_start_blocked"], "observed": report["auto_start_blocked"]},
            {"check": "NEXT_MANUAL_START_ALLOWED", "passed": report["next_manual_start_allowed"], "observed": report["next_manual_start_allowed"]},
        ],
    )
    write_csv(
        memory_dir / SAFETY_REVIEW_CSV,
        [{"check": key, "passed": (report.get(key) is expected), "observed": report.get(key), "expected": expected} for key, expected in FORBIDDEN_START_FLAGS.items()],
    )
    return report


def print_progress(report: Dict[str, Any]) -> None:
    ordered_keys = [
        "r57_8_r1_status",
        "r57_8_r1_decision",
        "version",
        "source_r57_8_report_loaded",
        "source_r57_8_passed",
        "source_operator_approval_granted",
        "source_max_paper_positions",
        "corrected_max_paper_positions",
        "position_cap_correction_requested",
        "position_cap_correction_applied",
        "operator_id",
        "operator_decision",
        "operator_approval_granted",
        "paper_portfolio_approved_now",
        "manual_start_package_created",
        "manual_start_package_corrected",
        "max_paper_capital_usd",
        "max_paper_positions",
        "controlled_paper_portfolio_start_allowed",
        "paper_portfolio_start_allowed",
        "auto_start_blocked",
        "next_manual_start_allowed",
        "safety_review_passed",
        "risk_engine_final_authority",
        "r57_8_r1_passed",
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
        if key in report:
            print(f"{key}={report[key]}")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--memory-dir", default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--decision", default="APPROVED")
    parser.add_argument("--acknowledge-position-cap-correction", action="store_true")
    parser.add_argument("--max-paper-capital-usd", type=float, default=MAX_PAPER_CAPITAL_USD_DEFAULT)
    parser.add_argument("--max-paper-positions", type=int, default=REQUIRED_CORRECTED_MAX_POSITIONS)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    project_root = Path(args.project_root).resolve()
    memory_dir = Path(args.memory_dir) if args.memory_dir else default_memory_dir(project_root)
    if not args.acknowledge_position_cap_correction:
        memory_dir.mkdir(parents=True, exist_ok=True)
        report = make_blocked_report(memory_dir, ["POSITION_CAP_CORRECTION_ACKNOWLEDGEMENT_REQUIRED"])
        write_json(memory_dir / REPORT_NAME, report)
        if args.progress:
            print_progress(report)
        return 0

    report = run_review(
        project_root,
        memory_dir,
        overwrite=args.overwrite,
        operator_id=args.operator_id,
        operator_decision=args.decision,
        corrected_max_positions=args.max_paper_positions,
        max_paper_capital_usd=args.max_paper_capital_usd,
    )
    if args.progress:
        print_progress(report)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
