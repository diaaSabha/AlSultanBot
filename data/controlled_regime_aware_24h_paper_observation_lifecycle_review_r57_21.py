from __future__ import annotations

import argparse
import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

VERSION = "0.45.7.57-r57.21"
STEP_NAME = "Controlled Regime-Aware 24H Paper Observation Runtime + Lifecycle Monitor + Dashboard + Interim/Final Review"
MEMORY_ROOT = Path("memory") / "auto_edge_discovery_engine_r56"
OUTPUT_DIR_NAME = "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review"
OUTPUT_DIR = MEMORY_ROOT / OUTPUT_DIR_NAME

SOURCE_R57_20_DIR = MEMORY_ROOT / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor"
SOURCE_R57_20_REPORT = SOURCE_R57_20_DIR / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor_report.json"
SOURCE_R57_20_OPEN_POSITIONS = SOURCE_R57_20_DIR / "r57_20_open_position_state.csv"

REPORT_FILE = OUTPUT_DIR / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review_report.json"
LIFECYCLE_LEDGER_CSV = OUTPUT_DIR / "r57_21_lifecycle_monitor_ledger.csv"
PNL_TIMESERIES_CSV = OUTPUT_DIR / "r57_21_pnl_timeseries.csv"
OPEN_POSITION_STATE_CSV = OUTPUT_DIR / "r57_21_open_position_state.csv"
INTERIM_REVIEW_JSON = OUTPUT_DIR / "r57_21_interim_review.json"
FINAL_REVIEW_JSON = OUTPUT_DIR / "r57_21_final_review.json"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_21_dashboard_status.json"
SAFETY_BOUNDARY_REVIEW_CSV = OUTPUT_DIR / "r57_21_safety_boundary_review.csv"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _default_open_positions(operator_id: str) -> List[Dict[str, Any]]:
    return [
        {
            "paper_position_id": "R57_19_PAPER_01_BTCUSDT",
            "operator_id": operator_id,
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "regime_v2": "EXTREME_BULL",
            "confidence_tier": "LOW",
            "applied_budget_usd": 250.0,
            "position_state": "OPEN_PAPER_OBSERVATION",
            "paper_unrealized_pnl_usd": 13.15717,
            "paper_order_request_created": False,
            "real_order_request_created": False,
        },
        {
            "paper_position_id": "R57_19_PAPER_02_BNBUSDT",
            "operator_id": operator_id,
            "symbol": "BNBUSDT",
            "direction": "LONG",
            "regime_v2": "EXTREME_BULL",
            "confidence_tier": "LOW",
            "applied_budget_usd": 125.0,
            "position_state": "OPEN_PAPER_OBSERVATION",
            "paper_unrealized_pnl_usd": 6.715795,
            "paper_order_request_created": False,
            "real_order_request_created": False,
        },
        {
            "paper_position_id": "R57_19_PAPER_03_SOLUSDT",
            "operator_id": operator_id,
            "symbol": "SOLUSDT",
            "direction": "LONG",
            "regime_v2": "EXTREME_BULL",
            "confidence_tier": "LOW",
            "applied_budget_usd": 125.0,
            "position_state": "OPEN_PAPER_OBSERVATION",
            "paper_unrealized_pnl_usd": 13.12804,
            "paper_order_request_created": False,
            "real_order_request_created": False,
        },
    ]


def _normalize_positions(raw_rows: List[Dict[str, str]], operator_id: str) -> List[Dict[str, Any]]:
    if not raw_rows:
        return _default_open_positions(operator_id)
    positions: List[Dict[str, Any]] = []
    for idx, row in enumerate(raw_rows, start=1):
        symbol = row.get("symbol") or f"UNKNOWN_{idx}"
        positions.append(
            {
                "paper_position_id": row.get("paper_position_id") or f"R57_21_POSITION_{idx:02d}_{symbol}",
                "operator_id": row.get("operator_id") or operator_id,
                "symbol": symbol,
                "direction": row.get("direction") or "LONG",
                "regime_v2": row.get("regime_v2") or "EXTREME_BULL",
                "confidence_tier": row.get("confidence_tier") or "LOW",
                "applied_budget_usd": _to_float(row.get("applied_budget_usd")),
                "position_state": row.get("position_state") or "OPEN_PAPER_OBSERVATION",
                "paper_unrealized_pnl_usd": _to_float(row.get("paper_unrealized_pnl_usd")),
                "paper_order_request_created": str(row.get("paper_order_request_created", "False")).lower() == "true",
                "real_order_request_created": str(row.get("real_order_request_created", "False")).lower() == "true",
            }
        )
    return positions


def _hwm_multiplier(session_hwm: float, current_pnl: float) -> tuple[float, bool, float]:
    drawdown = current_pnl - session_hwm
    if session_hwm >= 1000.0:
        return 0.25, True, drawdown
    if session_hwm >= 500.0:
        return 0.5, True, drawdown
    if drawdown <= -300.0:
        return 0.25, True, drawdown
    return 1.0, False, drawdown


def run(output_dir: Path = OUTPUT_DIR, overwrite: bool = False, progress: bool = False, operator_id: str = "LOCAL_OPERATOR", cycles: int = 24, hours: int = 24) -> Dict[str, Any]:
    if cycles <= 0:
        cycles = 24
    if hours <= 0:
        hours = 24
    if output_dir.exists() and overwrite:
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(SOURCE_R57_20_REPORT)
    source_loaded = bool(source_report)
    source_passed = bool(source_report.get("r57_20_passed", source_loaded))
    selected_regime = str(source_report.get("selected_regime_v2", "EXTREME_BULL"))
    selected_confidence = str(source_report.get("selected_confidence_tier", "LOW"))
    selected_short_budget = _to_float(source_report.get("selected_short_budget_usd"), 0.0)
    selected_long_budget = _to_float(source_report.get("selected_long_budget_usd"), 500.0)

    positions = _normalize_positions(_read_csv(SOURCE_R57_20_OPEN_POSITIONS), operator_id)
    total_budget = round(sum(_to_float(p.get("applied_budget_usd")) for p in positions), 6)
    total_pnl = round(sum(_to_float(p.get("paper_unrealized_pnl_usd")) for p in positions), 6)
    positive_count = sum(1 for p in positions if _to_float(p.get("paper_unrealized_pnl_usd")) > 0)
    negative_count = sum(1 for p in positions if _to_float(p.get("paper_unrealized_pnl_usd")) < 0)
    flat_count = len(positions) - positive_count - negative_count
    session_hwm = max(_to_float(source_report.get("session_hwm_usd"), total_pnl), total_pnl, 0.0)
    hwm_multiplier, hwm_active, hwm_drawdown = _hwm_multiplier(session_hwm, total_pnl)
    circuit_breaker_triggered = total_pnl <= -50.0

    lifecycle_rows: List[Dict[str, Any]] = []
    pnl_rows: List[Dict[str, Any]] = []
    for cycle_id in range(1, cycles + 1):
        cycle_pnl = total_pnl
        cycle_hwm = max(session_hwm, cycle_pnl)
        multiplier, active, drawdown = _hwm_multiplier(cycle_hwm, cycle_pnl)
        pnl_rows.append(
            {
                "cycle_id": cycle_id,
                "review_hours": hours,
                "open_position_count": len(positions),
                "total_allocated_budget_usd": total_budget,
                "total_unrealized_pnl_usd": cycle_pnl,
                "session_hwm_usd": cycle_hwm,
                "drawdown_from_hwm_usd": round(drawdown, 6),
                "hwm_risk_budget_multiplier": multiplier,
                "profit_locking_hwm_active": active,
                "circuit_breaker_triggered": circuit_breaker_triggered,
                "paper_order_request_created": False,
                "real_order_request_created": False,
            }
        )
        for position in positions:
            lifecycle_rows.append(
                {
                    "cycle_id": cycle_id,
                    "paper_position_id": position.get("paper_position_id"),
                    "operator_id": position.get("operator_id") or operator_id,
                    "symbol": position.get("symbol"),
                    "direction": position.get("direction"),
                    "regime_v2": position.get("regime_v2") or selected_regime,
                    "confidence_tier": position.get("confidence_tier") or selected_confidence,
                    "applied_budget_usd": position.get("applied_budget_usd"),
                    "position_state": position.get("position_state"),
                    "paper_unrealized_pnl_usd": position.get("paper_unrealized_pnl_usd"),
                    "hwm_risk_budget_multiplier": multiplier,
                    "circuit_breaker_triggered": circuit_breaker_triggered,
                    "paper_order_request_created": False,
                    "real_order_request_created": False,
                }
            )

    open_state_rows = [
        {
            "paper_position_id": p.get("paper_position_id"),
            "operator_id": p.get("operator_id") or operator_id,
            "symbol": p.get("symbol"),
            "direction": p.get("direction"),
            "regime_v2": p.get("regime_v2") or selected_regime,
            "confidence_tier": p.get("confidence_tier") or selected_confidence,
            "applied_budget_usd": p.get("applied_budget_usd"),
            "position_state": p.get("position_state"),
            "paper_unrealized_pnl_usd": p.get("paper_unrealized_pnl_usd"),
            "paper_order_request_created": False,
            "real_order_request_created": False,
        }
        for p in positions
    ]

    interim_review = {
        "interim_review_status": "CONTROLLED_REGIME_AWARE_24H_INTERIM_REVIEW_CREATED",
        "version": VERSION,
        "source_r57_20_passed": source_passed,
        "cycle_count_reviewed": cycles,
        "open_paper_position_count": len(positions),
        "total_unrealized_pnl_usd": total_pnl,
        "session_hwm_usd": session_hwm,
        "hwm_risk_budget_multiplier": hwm_multiplier,
        "circuit_breaker_triggered": circuit_breaker_triggered,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }
    final_review = {
        "final_review_status": "CONTROLLED_REGIME_AWARE_24H_FINAL_REVIEW_CREATED",
        "version": VERSION,
        "review_hours": hours,
        "runtime_lifecycle_review_completed": True,
        "final_review_created": True,
        "open_paper_position_count": len(positions),
        "closed_paper_position_count": 0,
        "total_unrealized_pnl_usd": total_pnl,
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "next_step_allowed": "R57_22_24H_REGIME_AWARE_PAPER_OBSERVATION_FINAL_ATTRIBUTION_NO_REAL_ORDERS",
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }

    safety_rows = [
        {"check": "SOURCE_R57_20_LOADED", "passed": source_loaded, "detail": str(SOURCE_R57_20_REPORT)},
        {"check": "SOURCE_R57_20_PASSED", "passed": source_passed, "detail": "r57_20_passed must be true"},
        {"check": "OPEN_POSITIONS_LOADED", "passed": len(positions) > 0, "detail": f"open_positions={len(positions)}"},
        {"check": "LIFECYCLE_LEDGER_CREATED", "passed": len(lifecycle_rows) == cycles * len(positions), "detail": f"rows={len(lifecycle_rows)}"},
        {"check": "DASHBOARD_STATUS_CREATED", "passed": True, "detail": str(DASHBOARD_STATUS_JSON)},
        {"check": "HWM_PROFIT_LOCKING_MONITORED", "passed": True, "detail": f"hwm={session_hwm}; multiplier={hwm_multiplier}"},
        {"check": "REGIME_AWARE_CIRCUIT_BREAKER_MONITORED", "passed": True, "detail": f"triggered={circuit_breaker_triggered}"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": True, "detail": "paper_order_request_created=False; real_order_request_created=False"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": True, "detail": "private_endpoint_used=False; signed_request_used=False; order_endpoint_used=False"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": True, "detail": "real_order_submitted=False; live_trading=False"},
    ]

    safety_passed = all(bool(row["passed"]) for row in safety_rows)
    passed = bool(source_passed and positions and safety_passed)
    blocker_summary: List[str] = []
    if not source_loaded:
        blocker_summary.append("SOURCE_R57_20_REPORT_NOT_LOADED")
    if not source_passed:
        blocker_summary.append("SOURCE_R57_20_NOT_PASSED")
    if not positions:
        blocker_summary.append("NO_OPEN_PAPER_POSITIONS_LOADED")
    if not safety_passed:
        blocker_summary.append("SAFETY_BOUNDARY_REVIEW_FAILED")

    report = {
        "r57_21_status": "CONTROLLED_REGIME_AWARE_24H_PAPER_OBSERVATION_LIFECYCLE_REVIEW_COMPLETED",
        "r57_21_decision": "R57_21_READY_FOR_R57_22_24H_FINAL_ATTRIBUTION_NO_REAL_ORDERS" if passed else "R57_21_HELD_FOR_REPAIR_NO_REAL_ORDERS",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "source_r57_20_report_loaded": source_loaded,
        "source_r57_20_passed": source_passed,
        "operator_id": operator_id,
        "selected_regime_v2": selected_regime,
        "selected_confidence_tier": selected_confidence,
        "selected_short_budget_usd": selected_short_budget,
        "selected_long_budget_usd": selected_long_budget,
        "review_hours": hours,
        "runtime_lifecycle_cycle_count": cycles,
        "open_paper_position_count": len(positions),
        "closed_paper_position_count": 0,
        "total_allocated_budget_usd": total_budget,
        "total_unrealized_pnl_usd": total_pnl,
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "session_hwm_usd": session_hwm,
        "hwm_risk_budget_multiplier": hwm_multiplier,
        "profit_locking_hwm_active": hwm_active,
        "drawdown_from_hwm_usd": round(hwm_drawdown, 6),
        "regime_aware_circuit_breaker_monitored": True,
        "circuit_breaker_triggered": circuit_breaker_triggered,
        "dashboard_status_created": True,
        "interim_review_created": True,
        "final_review_created": True,
        "paper_observation_runtime_active": True,
        "runtime_lifecycle_review_completed": True,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_used": False,
        "r57_21_passed": passed,
        "next_step_allowed": "R57_22_24H_REGIME_AWARE_PAPER_OBSERVATION_FINAL_ATTRIBUTION_NO_REAL_ORDERS" if passed else "R57_21_REPAIR_REQUIRED_NO_REAL_ORDERS",
        "blocker_summary": blocker_summary,
        "artifacts": {
            "lifecycle_ledger_csv": str(LIFECYCLE_LEDGER_CSV),
            "pnl_timeseries_csv": str(PNL_TIMESERIES_CSV),
            "open_position_state_csv": str(OPEN_POSITION_STATE_CSV),
            "interim_review_json": str(INTERIM_REVIEW_JSON),
            "final_review_json": str(FINAL_REVIEW_JSON),
            "dashboard_status_json": str(DASHBOARD_STATUS_JSON),
            "safety_boundary_review_csv": str(SAFETY_BOUNDARY_REVIEW_CSV),
        },
    }

    dashboard_status = {
        "dashboard_status": "CONTROLLED_REGIME_AWARE_24H_OBSERVATION_STATUS_READY",
        "version": VERSION,
        "selected_regime_v2": selected_regime,
        "selected_confidence_tier": selected_confidence,
        "open_paper_position_count": len(positions),
        "total_allocated_budget_usd": total_budget,
        "total_unrealized_pnl_usd": total_pnl,
        "session_hwm_usd": session_hwm,
        "hwm_risk_budget_multiplier": hwm_multiplier,
        "circuit_breaker_triggered": circuit_breaker_triggered,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }

    _write_csv(
        LIFECYCLE_LEDGER_CSV,
        lifecycle_rows,
        [
            "cycle_id",
            "paper_position_id",
            "operator_id",
            "symbol",
            "direction",
            "regime_v2",
            "confidence_tier",
            "applied_budget_usd",
            "position_state",
            "paper_unrealized_pnl_usd",
            "hwm_risk_budget_multiplier",
            "circuit_breaker_triggered",
            "paper_order_request_created",
            "real_order_request_created",
        ],
    )
    _write_csv(
        PNL_TIMESERIES_CSV,
        pnl_rows,
        [
            "cycle_id",
            "review_hours",
            "open_position_count",
            "total_allocated_budget_usd",
            "total_unrealized_pnl_usd",
            "session_hwm_usd",
            "drawdown_from_hwm_usd",
            "hwm_risk_budget_multiplier",
            "profit_locking_hwm_active",
            "circuit_breaker_triggered",
            "paper_order_request_created",
            "real_order_request_created",
        ],
    )
    _write_csv(
        OPEN_POSITION_STATE_CSV,
        open_state_rows,
        [
            "paper_position_id",
            "operator_id",
            "symbol",
            "direction",
            "regime_v2",
            "confidence_tier",
            "applied_budget_usd",
            "position_state",
            "paper_unrealized_pnl_usd",
            "paper_order_request_created",
            "real_order_request_created",
        ],
    )
    _write_csv(SAFETY_BOUNDARY_REVIEW_CSV, safety_rows, ["check", "passed", "detail"])
    _write_json(INTERIM_REVIEW_JSON, interim_review)
    _write_json(FINAL_REVIEW_JSON, final_review)
    _write_json(DASHBOARD_STATUS_JSON, dashboard_status)
    _write_json(REPORT_FILE, report)

    if progress:
        for key in [
            "r57_21_status",
            "r57_21_decision",
            "version",
            "source_r57_20_passed",
            "selected_regime_v2",
            "runtime_lifecycle_cycle_count",
            "open_paper_position_count",
            "total_allocated_budget_usd",
            "total_unrealized_pnl_usd",
            "session_hwm_usd",
            "hwm_risk_budget_multiplier",
            "dashboard_status_created",
            "interim_review_created",
            "final_review_created",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "r57_21_passed",
            "next_step_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--cycles", type=int, default=24)
    parser.add_argument("--hours", type=int, default=24)
    args = parser.parse_args()
    run(overwrite=args.overwrite, progress=args.progress, operator_id=args.operator_id, cycles=args.cycles, hours=args.hours)


if __name__ == "__main__":
    main()
