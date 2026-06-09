"""AlSultanBot r57.10 - Controlled Paper Portfolio Runtime Monitor.

Creates a read-only runtime monitoring layer for the r57.9 integrated 2 SHORT + 1 LONG
hedge paper portfolio session.

Safety boundaries:
- No real orders
- No live trading
- No network
- No runner execution
- No signal pump
- Monitor only; read local r57.9 runtime state and produce monitor artifacts
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.57-r57.10"
STEP_NAME = "Controlled Paper Portfolio Runtime Monitor"
OUTPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"

SOURCE_R57_9_REPORT = OUTPUT_DIR / "r57_9_manual_controlled_paper_portfolio_start_report.json"
SOURCE_R57_9_RUNTIME_STATE = OUTPUT_DIR / "r57_9_paper_portfolio_runtime_state.json"
SOURCE_R57_9_LEDGER_INITIAL_STATE = OUTPUT_DIR / "r57_9_ledger_initial_state.csv"

REPORT_JSON = OUTPUT_DIR / "r57_10_controlled_paper_portfolio_runtime_monitor_report.json"
MONITOR_SNAPSHOT_JSON = OUTPUT_DIR / "r57_10_runtime_monitor_snapshot.json"
NEXT_RUNTIME_CONTRACT_JSON = OUTPUT_DIR / "r57_10_next_runtime_contract.json"
HEARTBEAT_CSV = OUTPUT_DIR / "r57_10_runtime_monitor_heartbeat.csv"
OPEN_POSITIONS_MONITOR_CSV = OUTPUT_DIR / "r57_10_open_positions_monitor.csv"
PORTFOLIO_LIMITS_CSV = OUTPUT_DIR / "r57_10_portfolio_runtime_limits.csv"
SAFETY_MONITOR_CHECKS_CSV = OUTPUT_DIR / "r57_10_safety_monitor_checks.csv"
KILL_SWITCH_MONITOR_CSV = OUTPUT_DIR / "r57_10_kill_switch_monitor_rules.csv"

DEFAULT_MAX_PAPER_CAPITAL_USD = 10000.0
DEFAULT_MAX_PAPER_POSITIONS = 5
EXPECTED_PORTFOLIO_EDGE_COUNT = 3
EXPECTED_SHORT_EDGE_COUNT = 2
EXPECTED_LONG_EDGE_COUNT = 1
EXPECTED_START_MODE = "NEW_SESSION_PRESERVE_HISTORY"
MONITOR_MODE = "LOCAL_READ_ONLY_RUNTIME_MONITOR_NO_NETWORK_NO_ORDERS"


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


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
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
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _source_value(primary: Dict[str, Any], fallback: Dict[str, Any], key: str, default: Any = None) -> Any:
    if key in primary and primary.get(key) not in (None, ""):
        return primary.get(key)
    if key in fallback and fallback.get(key) not in (None, ""):
        return fallback.get(key)
    return default


def load_sources(memory_dir: Path) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Dict[str, Any]]:
    report_path = memory_dir / SOURCE_R57_9_REPORT.name
    state_path = memory_dir / SOURCE_R57_9_RUNTIME_STATE.name
    ledger_path = memory_dir / SOURCE_R57_9_LEDGER_INITIAL_STATE.name
    report = _read_json(report_path)
    state = _read_json(state_path)
    meta = {
        "source_r57_9_report_loaded": report is not None,
        "source_r57_9_runtime_state_loaded": state is not None,
        "source_r57_9_ledger_initial_state_found": ledger_path.exists(),
        "source_r57_9_report_path": str(report_path),
        "source_r57_9_runtime_state_path": str(state_path),
        "source_r57_9_ledger_initial_state_path": str(ledger_path),
    }
    return report, state, meta


def build_monitor_checks(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("source_r57_9_passed", _bool(report.get("r57_9_passed"))),
        ("source_controlled_paper_portfolio_started", _bool(report.get("controlled_paper_portfolio_started"))),
        ("source_paper_portfolio_started", _bool(report.get("paper_portfolio_started"))),
        ("source_ledger_initialized", _bool(report.get("ledger_initialized"))),
        ("source_start_mode_preserved", report.get("start_mode") == EXPECTED_START_MODE),
        ("source_prior_artifacts_preserved", _bool(report.get("prior_artifacts_preserved"))),
        ("source_legacy_positions_not_carried", not _bool(report.get("legacy_open_positions_carried_forward"))),
        ("portfolio_edge_count_is_3", _int(report.get("portfolio_edge_count")) == EXPECTED_PORTFOLIO_EDGE_COUNT),
        ("short_edge_count_is_2", _int(report.get("short_edge_count")) == EXPECTED_SHORT_EDGE_COUNT),
        ("long_edge_count_is_1", _int(report.get("long_edge_count")) == EXPECTED_LONG_EDGE_COUNT),
        ("max_paper_positions_is_5", _int(report.get("max_paper_positions")) == DEFAULT_MAX_PAPER_POSITIONS),
        ("max_paper_capital_not_above_limit", _float(report.get("max_paper_capital_usd")) <= DEFAULT_MAX_PAPER_CAPITAL_USD),
        ("open_position_count_within_cap", _int(report.get("open_position_count")) <= DEFAULT_MAX_PAPER_POSITIONS),
        ("source_runner_not_started", not _bool(report.get("runner_execution_started"))),
        ("source_no_real_order", not _bool(report.get("real_order_request_created")) and not _bool(report.get("real_order_submitted"))),
        ("source_no_live_trading", not _bool(report.get("live_trading"))),
        ("source_no_network", not _bool(report.get("network_used"))),
    ]
    return [{"check_name": name, "passed": bool(passed)} for name, passed in checks]


def build_kill_switch_rules() -> List[Dict[str, Any]]:
    return [
        {"rule_id": "R57_10_KILL_01", "rule": "STOP_IF_OPEN_POSITIONS_ABOVE_MAX_CAP", "threshold": DEFAULT_MAX_PAPER_POSITIONS, "armed": True},
        {"rule_id": "R57_10_KILL_02", "rule": "STOP_IF_LEDGER_INTEGRITY_FAILS", "threshold": "ANY_FAILURE", "armed": True},
        {"rule_id": "R57_10_KILL_03", "rule": "STOP_IF_PRICE_SOURCE_MISMATCH_DETECTED", "threshold": "ANY_MISMATCH", "armed": True},
        {"rule_id": "R57_10_KILL_04", "rule": "STOP_IF_RISK_ENGINE_REJECTS_PORTFOLIO", "threshold": "ANY_REJECTION", "armed": True},
        {"rule_id": "R57_10_KILL_05", "rule": "STOP_IF_MANUAL_OPERATOR_STOP_REQUESTED", "threshold": "ANY_REQUEST", "armed": True},
        {"rule_id": "R57_10_KILL_06", "rule": "STOP_IF_REAL_ORDER_PATH_DETECTED", "threshold": "ANY_DETECTION", "armed": True},
    ]


def run_review(
    project_root: Optional[Path] = None,
    memory_dir: Optional[Path] = None,
    *,
    overwrite: bool = False,
    operator_id: str = "LOCAL_OPERATOR",
    max_paper_capital_usd: float = DEFAULT_MAX_PAPER_CAPITAL_USD,
    max_paper_positions: int = DEFAULT_MAX_PAPER_POSITIONS,
) -> Dict[str, Any]:
    root = project_root_from(project_root)
    out_dir = (root / OUTPUT_DIR) if memory_dir is None else Path(memory_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    source_report, source_state, source_meta = load_sources(out_dir)
    blockers: List[str] = []

    if source_report is None:
        blockers.append("SOURCE_R57_9_REPORT_MISSING")
        source_report = {}
    if source_state is None:
        blockers.append("SOURCE_R57_9_RUNTIME_STATE_MISSING")
        source_state = {}

    source_r57_9_passed = _bool(source_report.get("r57_9_passed"))
    source_controlled_started = _bool(source_report.get("controlled_paper_portfolio_started"))
    source_paper_started = _bool(source_report.get("paper_portfolio_started"))
    source_ledger_initialized = _bool(_source_value(source_report, source_state, "ledger_initialized", False))
    source_start_mode = _source_value(source_report, source_state, "start_mode", "")
    source_session_id = _source_value(source_state, source_report, "session_id", "R57_9_SESSION_UNKNOWN")
    source_max_positions = _int(_source_value(source_report, source_state, "max_paper_positions", 0))
    source_max_capital = _float(_source_value(source_report, source_state, "max_paper_capital_usd", 0.0))
    open_position_count = _int(_source_value(source_report, source_state, "open_position_count", 0))
    closed_position_count = _int(_source_value(source_report, source_state, "closed_position_count", 0))

    if not source_r57_9_passed:
        blockers.append("SOURCE_R57_9_NOT_PASSED")
    if not source_controlled_started:
        blockers.append("SOURCE_CONTROLLED_PAPER_PORTFOLIO_NOT_STARTED")
    if not source_paper_started:
        blockers.append("SOURCE_PAPER_PORTFOLIO_NOT_STARTED")
    if not source_ledger_initialized:
        blockers.append("SOURCE_LEDGER_NOT_INITIALIZED")
    if source_start_mode != EXPECTED_START_MODE:
        blockers.append("SOURCE_START_MODE_NOT_PRESERVE_HISTORY")
    if source_max_positions != DEFAULT_MAX_PAPER_POSITIONS:
        blockers.append("SOURCE_MAX_PAPER_POSITIONS_NOT_5")
    if max_paper_positions != DEFAULT_MAX_PAPER_POSITIONS:
        blockers.append("RUNTIME_MONITOR_MAX_POSITIONS_MUST_BE_5")
    if max_paper_capital_usd > DEFAULT_MAX_PAPER_CAPITAL_USD:
        blockers.append("RUNTIME_MONITOR_MAX_CAPITAL_ABOVE_APPROVED_LIMIT")
    if open_position_count > max_paper_positions:
        blockers.append("OPEN_POSITION_COUNT_ABOVE_APPROVED_CAP")

    portfolio_edge_count = _int(_source_value(source_report, source_state, "portfolio_edge_count", 0))
    short_edge_count = _int(_source_value(source_report, source_state, "short_edge_count", 0))
    long_edge_count = _int(_source_value(source_report, source_state, "long_edge_count", 0))
    selected_candidate_id = _source_value(source_report, source_state, "selected_candidate_id", "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90")
    selected_mechanism = _source_value(source_report, source_state, "selected_mechanism", "MARKET_WIDE_UPSIDE_BREADTH")

    monitor_checks = build_monitor_checks(source_report)
    check_failures = [row for row in monitor_checks if not row["passed"]]
    if check_failures:
        blockers.append("RUNTIME_MONITOR_CHECK_FAILURES_PRESENT")

    created_at = utc_now()
    monitor_session_id = f"R57_10_RUNTIME_MONITOR_{created_at.replace(':', '').replace('-', '').split('.')[0]}"

    runtime_monitor_armed = len(blockers) == 0
    controlled_paper_portfolio_runtime_monitor_passed = len(blockers) == 0
    price_integrity_monitor_ready = len(blockers) == 0
    exposure_monitor_ready = len(blockers) == 0
    position_cap_monitor_ready = len(blockers) == 0
    ledger_integrity_monitor_ready = len(blockers) == 0
    kill_switch_monitor_armed = len(blockers) == 0
    manual_stop_monitor_ready = len(blockers) == 0

    monitor_snapshot = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "monitor_session_id": monitor_session_id,
        "created_utc": created_at,
        "monitor_mode": MONITOR_MODE,
        "source_session_id": source_session_id,
        "operator_id": operator_id,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "max_paper_capital_usd": float(max_paper_capital_usd),
        "max_paper_positions": int(max_paper_positions),
        "open_position_count": open_position_count,
        "closed_position_count": closed_position_count,
        "runtime_monitor_armed": runtime_monitor_armed,
        "price_integrity_monitor_ready": price_integrity_monitor_ready,
        "exposure_monitor_ready": exposure_monitor_ready,
        "position_cap_monitor_ready": position_cap_monitor_ready,
        "ledger_integrity_monitor_ready": ledger_integrity_monitor_ready,
        "kill_switch_monitor_armed": kill_switch_monitor_armed,
        "manual_stop_monitor_ready": manual_stop_monitor_ready,
        "runner_execution_started": False,
        "signal_pump_started": False,
        "network_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_activation_created": False,
    }

    next_runtime_contract = {
        "version": VERSION,
        "created_utc": created_at,
        "source_step": "r57.9",
        "next_step_allowed": "R57_11_CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_NO_REAL_ORDERS" if not blockers else None,
        "requires_public_market_data_flag_next": True,
        "requires_price_source_integrity_next": True,
        "requires_last_price_normalization_next": True,
        "requires_no_real_order_path_next": True,
        "requires_risk_engine_final_authority_next": True,
        "max_paper_capital_usd": float(max_paper_capital_usd),
        "max_paper_positions": int(max_paper_positions),
        "runner_execution_started_in_r57_10": False,
        "signal_pump_started_in_r57_10": False,
        "real_order_request_created": False,
        "live_trading": False,
    }

    report = {
        "r57_10_status": "CONTROLLED_PAPER_PORTFOLIO_RUNTIME_MONITOR_COMPLETED",
        "r57_10_decision": "R57_10_CONTROLLED_PAPER_PORTFOLIO_RUNTIME_MONITOR_PASSED_READY_FOR_R57_11_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_NO_REAL_ORDERS" if not blockers else "R57_10_CONTROLLED_PAPER_PORTFOLIO_RUNTIME_MONITOR_HELD_FOR_REPAIR_NO_ACTIVATION",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": created_at,
        **source_meta,
        "source_r57_9_passed": source_r57_9_passed,
        "source_controlled_paper_portfolio_started": source_controlled_started,
        "source_paper_portfolio_started": source_paper_started,
        "source_ledger_initialized": source_ledger_initialized,
        "source_start_mode": source_start_mode,
        "source_session_id": source_session_id,
        "source_max_paper_positions": source_max_positions,
        "source_max_paper_capital_usd": source_max_capital,
        "operator_id": operator_id,
        "monitor_mode": MONITOR_MODE,
        "monitor_session_id": monitor_session_id,
        "portfolio_edge_count": portfolio_edge_count,
        "short_edge_count": short_edge_count,
        "long_edge_count": long_edge_count,
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "max_paper_capital_usd": float(max_paper_capital_usd),
        "max_paper_positions": int(max_paper_positions),
        "open_position_count": open_position_count,
        "closed_position_count": closed_position_count,
        "runtime_monitor_snapshot_created": len(blockers) == 0,
        "runtime_monitor_heartbeat_created": len(blockers) == 0,
        "open_positions_monitor_created": len(blockers) == 0,
        "portfolio_limits_monitor_created": len(blockers) == 0,
        "safety_monitor_checks_created": len(blockers) == 0,
        "kill_switch_monitor_rules_created": len(blockers) == 0,
        "runtime_monitor_armed": runtime_monitor_armed,
        "price_integrity_monitor_ready": price_integrity_monitor_ready,
        "exposure_monitor_ready": exposure_monitor_ready,
        "position_cap_monitor_ready": position_cap_monitor_ready,
        "ledger_integrity_monitor_ready": ledger_integrity_monitor_ready,
        "kill_switch_monitor_armed": kill_switch_monitor_armed,
        "manual_stop_monitor_ready": manual_stop_monitor_ready,
        "runtime_monitor_check_count": len(monitor_checks),
        "runtime_monitor_check_pass_count": len([row for row in monitor_checks if row["passed"]]),
        "runtime_monitor_check_failure_count": len(check_failures),
        "controlled_paper_portfolio_runtime_monitor_passed": controlled_paper_portfolio_runtime_monitor_passed,
        "signal_pump_started": False,
        "runner_execution_started": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runtime_activation_created": False,
        "safety_review_passed": len(blockers) == 0,
        "risk_engine_final_authority": True,
        "r57_10_passed": len(blockers) == 0,
        "next_step_allowed": "R57_11_CONTROLLED_PUBLIC_PAPER_PORTFOLIO_SIGNAL_PUMP_LEDGER_WRITER_NO_REAL_ORDERS" if not blockers else None,
        "blocker_summary": blockers,
        "report_path": str(REPORT_JSON),
    }

    if len(blockers) == 0 or overwrite:
        _write_json(out_dir / REPORT_JSON.name, report)
        _write_json(out_dir / MONITOR_SNAPSHOT_JSON.name, monitor_snapshot)
        _write_json(out_dir / NEXT_RUNTIME_CONTRACT_JSON.name, next_runtime_contract)
        _write_csv(out_dir / HEARTBEAT_CSV.name, [{
            "monitor_session_id": monitor_session_id,
            "created_utc": created_at,
            "monitor_mode": MONITOR_MODE,
            "source_session_id": source_session_id,
            "runtime_monitor_armed": runtime_monitor_armed,
            "open_position_count": open_position_count,
            "max_paper_positions": max_paper_positions,
            "runner_execution_started": False,
            "signal_pump_started": False,
            "network_used": False,
            "real_order_request_created": False,
            "live_trading": False,
        }])
        _write_csv(out_dir / OPEN_POSITIONS_MONITOR_CSV.name, [{
            "monitor_session_id": monitor_session_id,
            "open_position_count": open_position_count,
            "max_paper_positions": max_paper_positions,
            "open_position_count_within_cap": open_position_count <= max_paper_positions,
            "legacy_open_positions_carried_forward": False,
        }])
        _write_csv(out_dir / PORTFOLIO_LIMITS_CSV.name, [{
            "max_paper_capital_usd": max_paper_capital_usd,
            "max_paper_positions": max_paper_positions,
            "portfolio_edge_count": portfolio_edge_count,
            "short_edge_count": short_edge_count,
            "long_edge_count": long_edge_count,
            "short_total_risk_budget_percent": 80.0,
            "long_hedge_risk_budget_percent": 20.0,
            "limits_monitor_ready": len(blockers) == 0,
        }])
        _write_csv(out_dir / SAFETY_MONITOR_CHECKS_CSV.name, monitor_checks)
        _write_csv(out_dir / KILL_SWITCH_MONITOR_CSV.name, build_kill_switch_rules())

    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--max-paper-capital-usd", type=float, default=DEFAULT_MAX_PAPER_CAPITAL_USD)
    parser.add_argument("--max-paper-positions", type=int, default=DEFAULT_MAX_PAPER_POSITIONS)
    args = parser.parse_args(argv)

    report = run_review(
        overwrite=args.overwrite,
        operator_id=args.operator_id,
        max_paper_capital_usd=args.max_paper_capital_usd,
        max_paper_positions=args.max_paper_positions,
    )

    if args.progress:
        ordered_keys = [
            "r57_10_status", "r57_10_decision", "version",
            "source_r57_9_report_loaded", "source_r57_9_runtime_state_loaded", "source_r57_9_passed",
            "source_controlled_paper_portfolio_started", "source_paper_portfolio_started", "source_ledger_initialized",
            "source_start_mode", "source_max_paper_positions", "max_paper_positions", "max_paper_capital_usd",
            "portfolio_edge_count", "short_edge_count", "long_edge_count", "selected_candidate_id", "selected_mechanism",
            "monitor_mode", "runtime_monitor_snapshot_created", "runtime_monitor_heartbeat_created",
            "open_positions_monitor_created", "portfolio_limits_monitor_created", "safety_monitor_checks_created",
            "kill_switch_monitor_rules_created", "runtime_monitor_armed", "price_integrity_monitor_ready",
            "exposure_monitor_ready", "position_cap_monitor_ready", "ledger_integrity_monitor_ready",
            "kill_switch_monitor_armed", "manual_stop_monitor_ready", "open_position_count", "closed_position_count",
            "runtime_monitor_check_count", "runtime_monitor_check_pass_count", "runtime_monitor_check_failure_count",
            "controlled_paper_portfolio_runtime_monitor_passed", "signal_pump_started", "runner_execution_started",
            "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading", "network_used",
            "runtime_activation_created", "safety_review_passed", "risk_engine_final_authority", "r57_10_passed",
            "next_step_allowed", "blocker_summary", "report_path",
        ]
        for key in ordered_keys:
            if key in report:
                print(f"{key}={report[key]}")
    return 0 if report.get("r57_10_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
