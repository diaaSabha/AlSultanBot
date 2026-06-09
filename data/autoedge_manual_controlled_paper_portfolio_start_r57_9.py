"""AlSultanBot r57.9 - Manual Controlled Paper Portfolio Start Package.

Creates a manual paper-portfolio start state for the integrated 2 SHORT + 1 LONG hedge
portfolio after r57.8-r1 operator approval correction.

Safety boundaries:
- No real orders
- No live trading
- No network
- No runner execution
- No auto-start
- Preserves previous observation artifacts; starts a new isolated r57.9 portfolio session
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.57-r57.9"
STEP_NAME = "Manual Controlled Paper Portfolio Start Package"
OUTPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

SOURCE_R57_8_R1_REPORT = OUTPUT_DIR / "r57_8_r1_operator_approval_position_cap_correction_report.json"
SOURCE_R57_8_REPORT = OUTPUT_DIR / "r57_8_operator_approval_manual_start_package_report.json"
SOURCE_R57_6_REPORT = OUTPUT_DIR / "r57_6_long_short_portfolio_integration_contract_review_report.json"

REPORT_JSON = OUTPUT_DIR / "r57_9_manual_controlled_paper_portfolio_start_report.json"
RUNTIME_STATE_JSON = OUTPUT_DIR / "r57_9_paper_portfolio_runtime_state.json"
MANUAL_START_CONTRACT_JSON = OUTPUT_DIR / "r57_9_manual_start_contract.json"
PORTFOLIO_EDGES_CSV = OUTPUT_DIR / "r57_9_portfolio_edges.csv"
LEDGER_INITIAL_STATE_CSV = OUTPUT_DIR / "r57_9_ledger_initial_state.csv"
POSITION_CAP_REVIEW_CSV = OUTPUT_DIR / "r57_9_position_cap_review.csv"
SESSION_LINEAGE_CSV = OUTPUT_DIR / "r57_9_session_lineage.csv"
SAFETY_REVIEW_CSV = OUTPUT_DIR / "r57_9_safety_review.csv"

SHORT_EDGE_1_ID = "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT"
SHORT_EDGE_2_ID = "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT"
LONG_HEDGE_EDGE_ID = "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90"
LONG_HEDGE_MECHANISM = "MARKET_WIDE_UPSIDE_BREADTH"

DEFAULT_MAX_PAPER_CAPITAL_USD = 10000.0
DEFAULT_MAX_PAPER_POSITIONS = 5
DEFAULT_START_MODE = "NEW_SESSION_PRESERVE_HISTORY"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def project_root_from(path: Optional[Path] = None) -> Path:
    return Path.cwd() if path is None else Path(path)


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            loaded = json.load(f)
        return loaded if isinstance(loaded, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "passed"}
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


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    row_list = list(rows)
    if fieldnames is None:
        keys: List[str] = []
        for row in row_list:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys or ["empty"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in row_list:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def load_source_report(memory_dir: Path) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    r57_8_r1_path = memory_dir / SOURCE_R57_8_R1_REPORT.name
    r57_8_path = memory_dir / SOURCE_R57_8_REPORT.name
    r57_6_path = memory_dir / SOURCE_R57_6_REPORT.name

    r57_8_r1 = _read_json(r57_8_r1_path)
    r57_8 = _read_json(r57_8_path)
    r57_6 = _read_json(r57_6_path)

    selected = r57_8_r1 or r57_8
    meta = {
        "source_r57_8_r1_report_loaded": r57_8_r1 is not None,
        "source_r57_8_report_loaded": r57_8 is not None,
        "source_r57_6_report_loaded": r57_6 is not None,
        "source_report_kind": "r57_8_r1" if r57_8_r1 else ("r57_8" if r57_8 else "missing"),
        "source_r57_8_r1_path": str(r57_8_r1_path),
        "source_r57_8_path": str(r57_8_path),
        "source_r57_6_path": str(r57_6_path),
    }
    if r57_6:
        meta.update({
            "source_r57_6_passed": _bool(r57_6.get("r57_6_passed")),
            "source_portfolio_integration_contract_passed": _bool(r57_6.get("portfolio_integration_contract_passed")),
            "source_risk_engine_final_authority": _bool(r57_6.get("risk_engine_final_authority")),
        })
    return selected, meta


def build_edges(max_paper_positions: int) -> List[Dict[str, Any]]:
    return [
        {
            "edge_id": SHORT_EDGE_1_ID,
            "direction": "SHORT_PAPER",
            "role": "PRIMARY_SHORT_EDGE",
            "risk_budget_percent": 40.0,
            "max_position_slots": 2 if max_paper_positions >= 5 else 1,
            "integration_status": "FROZEN_FOR_CONTROLLED_PAPER_START",
        },
        {
            "edge_id": SHORT_EDGE_2_ID,
            "direction": "SHORT_PAPER",
            "role": "PRIMARY_SHORT_EDGE",
            "risk_budget_percent": 40.0,
            "max_position_slots": 2 if max_paper_positions >= 5 else 1,
            "integration_status": "FROZEN_FOR_CONTROLLED_PAPER_START",
        },
        {
            "edge_id": LONG_HEDGE_EDGE_ID,
            "direction": "LONG_PAPER",
            "role": "COUNTER_EDGE_HEDGE",
            "risk_budget_percent": 20.0,
            "max_position_slots": 1,
            "mechanism": LONG_HEDGE_MECHANISM,
            "integration_status": "FROZEN_FOR_CONTROLLED_PAPER_START",
        },
    ]


def run_review(
    project_root: Optional[Path] = None,
    memory_dir: Optional[Path] = None,
    *,
    overwrite: bool = False,
    operator_id: str = "LOCAL_OPERATOR",
    max_paper_capital_usd: float = DEFAULT_MAX_PAPER_CAPITAL_USD,
    max_paper_positions: int = DEFAULT_MAX_PAPER_POSITIONS,
    start_mode: str = DEFAULT_START_MODE,
) -> Dict[str, Any]:
    root = project_root_from(project_root)
    out_dir = (root / OUTPUT_DIR) if memory_dir is None else Path(memory_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    source, source_meta = load_source_report(out_dir)
    blockers: List[str] = []

    if source is None:
        blockers.append("SOURCE_R57_8_R1_OR_R57_8_REPORT_MISSING")
        source = {}

    source_passed = _bool(source.get("r57_8_r1_passed", source.get("r57_8_passed", False)))
    source_operator_approval_granted = _bool(source.get("operator_approval_granted"))
    source_next_manual_start_allowed = _bool(source.get("next_manual_start_allowed"))
    source_auto_start_blocked = _bool(source.get("auto_start_blocked", True))
    source_max_positions = _int(source.get("max_paper_positions"), 0)
    source_max_capital = _float(source.get("max_paper_capital_usd"), 0.0)

    if not source_passed:
        blockers.append("SOURCE_OPERATOR_APPROVAL_STEP_NOT_PASSED")
    if not source_operator_approval_granted:
        blockers.append("SOURCE_OPERATOR_APPROVAL_NOT_GRANTED")
    if not source_next_manual_start_allowed:
        blockers.append("SOURCE_NEXT_MANUAL_START_NOT_ALLOWED")
    if not source_auto_start_blocked:
        blockers.append("SOURCE_AUTO_START_NOT_BLOCKED")
    if max_paper_positions != 5:
        blockers.append("MAX_PAPER_POSITIONS_MUST_BE_5_AFTER_R57_8_R1")
    if max_paper_capital_usd > 10000.0:
        blockers.append("MAX_PAPER_CAPITAL_ABOVE_APPROVED_LIMIT")
    if start_mode != DEFAULT_START_MODE:
        blockers.append("UNAPPROVED_START_MODE")

    selected_candidate_id = source.get("selected_candidate_id", LONG_HEDGE_EDGE_ID) or LONG_HEDGE_EDGE_ID
    selected_mechanism = source.get("selected_mechanism", LONG_HEDGE_MECHANISM) or LONG_HEDGE_MECHANISM

    created_at = utc_now()
    session_id = f"R57_9_MANUAL_PAPER_PORTFOLIO_SESSION_{created_at.replace(':', '').replace('-', '').split('.')[0]}"

    edges = build_edges(max_paper_positions)
    short_edge_count = sum(1 for edge in edges if edge["direction"] == "SHORT_PAPER")
    long_edge_count = sum(1 for edge in edges if edge["direction"] == "LONG_PAPER")
    portfolio_edge_count = len(edges)

    prior_artifacts_preserved = True
    previous_runtime_state_reset = False
    legacy_runtime_state_continued = False
    legacy_open_positions_carried_forward = False
    new_portfolio_session_created = len(blockers) == 0
    controlled_paper_portfolio_started = len(blockers) == 0
    paper_portfolio_started = len(blockers) == 0

    runtime_state = {
        "version": VERSION,
        "session_id": session_id,
        "created_utc": created_at,
        "start_mode": start_mode,
        "source_report_kind": source_meta.get("source_report_kind"),
        "operator_id": operator_id,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "max_paper_capital_usd": float(max_paper_capital_usd),
        "max_paper_positions": int(max_paper_positions),
        "gross_risk_budget_cap_percent": 100.0,
        "short_total_risk_budget_percent": 80.0,
        "long_hedge_risk_budget_percent": 20.0,
        "prior_artifacts_preserved": prior_artifacts_preserved,
        "previous_runtime_state_reset": previous_runtime_state_reset,
        "legacy_runtime_state_continued": legacy_runtime_state_continued,
        "legacy_open_positions_carried_forward": legacy_open_positions_carried_forward,
        "new_portfolio_session_created": new_portfolio_session_created,
        "controlled_paper_portfolio_started": controlled_paper_portfolio_started,
        "paper_portfolio_started": paper_portfolio_started,
        "open_position_count": 0,
        "closed_position_count": 0,
        "ledger_initialized": len(blockers) == 0,
        "runner_execution_started": False,
        "network_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_activation_created": False,
    }

    manual_start_contract = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "session_id": session_id,
        "created_utc": created_at,
        "manual_start_only": True,
        "auto_start_blocked": True,
        "operator_id": operator_id,
        "operator_approval_source": source_meta.get("source_report_kind"),
        "max_paper_capital_usd": float(max_paper_capital_usd),
        "max_paper_positions": int(max_paper_positions),
        "start_mode": start_mode,
        "continues_previous_runtime_state": False,
        "starts_new_portfolio_session": True,
        "preserves_prior_artifacts": True,
        "carries_forward_legacy_open_positions": False,
        "deletes_or_resets_prior_artifacts": False,
        "runner_execution_started": False,
        "real_order_request_created": False,
        "live_trading": False,
    }

    report = {
        "r57_9_status": "MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_COMPLETED",
        "r57_9_decision": "R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_PASSED_READY_FOR_R57_10_CONTROLLED_PAPER_PORTFOLIO_RUNTIME_MONITOR_NO_REAL_ORDERS" if not blockers else "R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START_HELD_FOR_REPAIR_NO_ACTIVATION",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": created_at,
        **source_meta,
        "source_r57_8_r1_passed": source_passed and source_meta.get("source_report_kind") == "r57_8_r1",
        "source_operator_approval_granted": source_operator_approval_granted,
        "source_next_manual_start_allowed": source_next_manual_start_allowed,
        "source_auto_start_blocked": source_auto_start_blocked,
        "source_max_paper_positions": source_max_positions,
        "source_max_paper_capital_usd": source_max_capital,
        "operator_id": operator_id,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "max_paper_capital_usd": float(max_paper_capital_usd),
        "max_paper_positions": int(max_paper_positions),
        "gross_risk_budget_cap_percent": 100.0,
        "short_total_risk_budget_percent": 80.0,
        "long_hedge_risk_budget_percent": 20.0,
        "manual_start_package_loaded": source is not None,
        "manual_start_contract_created": len(blockers) == 0,
        "paper_portfolio_runtime_state_created": len(blockers) == 0,
        "new_portfolio_session_created": new_portfolio_session_created,
        "controlled_paper_portfolio_started": controlled_paper_portfolio_started,
        "paper_portfolio_started": paper_portfolio_started,
        "open_position_count": 0,
        "closed_position_count": 0,
        "ledger_initialized": len(blockers) == 0,
        "start_mode": start_mode,
        "prior_artifacts_preserved": prior_artifacts_preserved,
        "previous_runtime_state_reset": previous_runtime_state_reset,
        "legacy_runtime_state_continued": legacy_runtime_state_continued,
        "legacy_open_positions_carried_forward": legacy_open_positions_carried_forward,
        "auto_start_blocked": True,
        "runner_execution_started": False,
        "runtime_activation_created": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "safety_review_passed": len(blockers) == 0,
        "risk_engine_final_authority": True,
        "r57_9_passed": len(blockers) == 0,
        "next_step_allowed": "R57_10_CONTROLLED_PAPER_PORTFOLIO_RUNTIME_MONITOR_NO_REAL_ORDERS" if not blockers else None,
        "blocker_summary": blockers,
        "report_path": str(REPORT_JSON),
    }

    if len(blockers) == 0 or overwrite:
        _write_json(out_dir / REPORT_JSON.name, report)
        _write_json(out_dir / RUNTIME_STATE_JSON.name, runtime_state)
        _write_json(out_dir / MANUAL_START_CONTRACT_JSON.name, manual_start_contract)
        _write_csv(out_dir / PORTFOLIO_EDGES_CSV.name, edges)
        _write_csv(out_dir / LEDGER_INITIAL_STATE_CSV.name, [{
            "session_id": session_id,
            "created_utc": created_at,
            "portfolio_edge_count": portfolio_edge_count,
            "open_position_count": 0,
            "closed_position_count": 0,
            "ledger_initialized": len(blockers) == 0,
            "legacy_open_positions_carried_forward": legacy_open_positions_carried_forward,
        }])
        _write_csv(out_dir / POSITION_CAP_REVIEW_CSV.name, [{
            "source_max_paper_positions": source_max_positions,
            "approved_max_paper_positions": max_paper_positions,
            "max_paper_capital_usd": max_paper_capital_usd,
            "position_cap_review_passed": max_paper_positions == 5,
        }])
        _write_csv(out_dir / SESSION_LINEAGE_CSV.name, [{
            "session_id": session_id,
            "source_report_kind": source_meta.get("source_report_kind"),
            "previous_runtime_state_reset": previous_runtime_state_reset,
            "prior_artifacts_preserved": prior_artifacts_preserved,
            "legacy_runtime_state_continued": legacy_runtime_state_continued,
            "new_portfolio_session_created": new_portfolio_session_created,
        }])
        _write_csv(out_dir / SAFETY_REVIEW_CSV.name, [{
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "network_used": False,
            "runner_execution_started": False,
            "runtime_activation_created": False,
            "safety_review_passed": len(blockers) == 0,
        }])

    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--max-paper-capital-usd", type=float, default=DEFAULT_MAX_PAPER_CAPITAL_USD)
    parser.add_argument("--max-paper-positions", type=int, default=DEFAULT_MAX_PAPER_POSITIONS)
    parser.add_argument("--start-mode", default=DEFAULT_START_MODE)
    args = parser.parse_args(argv)

    report = run_review(
        overwrite=args.overwrite,
        operator_id=args.operator_id,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
        start_mode=args.start_mode,
    )

    if args.progress:
        ordered_keys = [
            "r57_9_status", "r57_9_decision", "version", "source_r57_8_r1_report_loaded",
            "source_r57_8_r1_passed", "source_operator_approval_granted", "source_next_manual_start_allowed",
            "source_max_paper_positions", "max_paper_positions", "max_paper_capital_usd", "portfolio_edge_count",
            "short_edge_count", "long_edge_count", "selected_candidate_id", "selected_mechanism", "start_mode",
            "new_portfolio_session_created", "prior_artifacts_preserved", "previous_runtime_state_reset",
            "legacy_runtime_state_continued", "legacy_open_positions_carried_forward", "controlled_paper_portfolio_started",
            "paper_portfolio_started", "open_position_count", "ledger_initialized", "manual_start_contract_created",
            "paper_portfolio_runtime_state_created", "auto_start_blocked", "runner_execution_started",
            "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading", "network_used",
            "runtime_activation_created", "safety_review_passed", "risk_engine_final_authority", "r57_9_passed",
            "next_step_allowed", "blocker_summary", "report_path",
        ]
        for key in ordered_keys:
            if key in report:
                print(f"{key}={report[key]}")
    return 0 if report.get("r57_9_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
