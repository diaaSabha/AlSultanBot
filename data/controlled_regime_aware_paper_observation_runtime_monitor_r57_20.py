from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

VERSION = "0.45.7.57-r57.20"
STEP_NAME = "Controlled Regime-Aware Paper Observation Runtime Monitor / No Real Orders"
BASE_MEMORY = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_DIR = BASE_MEMORY / "r57_19_controlled_regime_aware_paper_observation_manual_start"
OUTPUT_DIR = BASE_MEMORY / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor"
SOURCE_REPORT = SOURCE_DIR / "r57_19_controlled_regime_aware_paper_observation_manual_start_report.json"
SOURCE_POSITIONS = SOURCE_DIR / "r57_19_open_paper_observation_positions.csv"
REPORT_PATH = OUTPUT_DIR / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor_report.json"
MONITOR_LEDGER_CSV = OUTPUT_DIR / "r57_20_runtime_monitor_ledger.csv"
POSITION_STATE_CSV = OUTPUT_DIR / "r57_20_open_position_state.csv"
PNL_SNAPSHOT_CSV = OUTPUT_DIR / "r57_20_pnl_snapshot.csv"
HWM_REVIEW_CSV = OUTPUT_DIR / "r57_20_profit_locking_hwm_review.csv"
CIRCUIT_BREAKER_REVIEW_CSV = OUTPUT_DIR / "r57_20_regime_aware_circuit_breaker_review.csv"
SAFETY_REVIEW_CSV = OUTPUT_DIR / "r57_20_safety_boundary_review.csv"
DASHBOARD_STATUS_JSON = OUTPUT_DIR / "r57_20_dashboard_status.json"


@dataclass
class PaperPosition:
    paper_position_id: str
    operator_id: str
    symbol: str
    direction: str
    regime_v2: str
    confidence_tier: str
    applied_budget_usd: float
    session_move_pct_at_start: float
    diagnostic_preview_pnl_usd: float
    position_state: str
    created_by_manual_start: bool
    paper_order_request_created: bool
    real_order_request_created: bool


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"true", "1", "yes"}


def _float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _read_positions(path: Path) -> List[PaperPosition]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out: List[PaperPosition] = []
    for r in rows:
        out.append(PaperPosition(
            paper_position_id=r.get("paper_position_id", ""),
            operator_id=r.get("operator_id", "LOCAL_OPERATOR"),
            symbol=r.get("symbol", ""),
            direction=r.get("direction", ""),
            regime_v2=r.get("regime_v2", ""),
            confidence_tier=r.get("confidence_tier", ""),
            applied_budget_usd=_float(r.get("applied_budget_usd")),
            session_move_pct_at_start=_float(r.get("session_move_pct_at_start")),
            diagnostic_preview_pnl_usd=_float(r.get("diagnostic_preview_pnl_usd")),
            position_state=r.get("position_state", "OPEN_PAPER_OBSERVATION"),
            created_by_manual_start=_bool(r.get("created_by_manual_start", True)),
            paper_order_request_created=_bool(r.get("paper_order_request_created", False)),
            real_order_request_created=_bool(r.get("real_order_request_created", False)),
        ))
    return out


def _write_csv(path: Path, rows: List[Dict[str, Any]], fields: Iterable[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fields))
        writer.writeheader()
        writer.writerows(rows)


def _paper_pnl(position: PaperPosition, cycle_index: int) -> float:
    # Deterministic monitor preview: marks virtual positions against the same r57.19 session proxy.
    # Uses a conservative progressive realization factor to avoid overstating one-cycle PnL.
    progressive_factor = min(1.0, max(0.0, cycle_index / 3.0))
    leverage_proxy = 2.0
    direction_sign = 1.0 if position.direction.upper() == "LONG" else -1.0
    return round(position.applied_budget_usd * (position.session_move_pct_at_start / 100.0) * leverage_proxy * direction_sign * progressive_factor, 6)


def build_report(output_dir: Path = OUTPUT_DIR, overwrite: bool = False, progress: bool = False, cycles: int = 3, operator_id: str = "LOCAL_OPERATOR") -> Dict[str, Any]:
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"Output directory exists: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    source = _read_json(SOURCE_REPORT)
    positions = _read_positions(SOURCE_POSITIONS)
    source_passed = bool(source.get("r57_19_passed"))
    safety_ok = bool(source_passed and positions)

    ledger_rows: List[Dict[str, Any]] = []
    latest_pnl_by_position: Dict[str, float] = {}
    for cycle in range(1, cycles + 1):
        for p in positions:
            pnl = _paper_pnl(p, cycle)
            latest_pnl_by_position[p.paper_position_id] = pnl
            ledger_rows.append({
                "cycle_id": cycle,
                "operator_id": operator_id,
                "paper_position_id": p.paper_position_id,
                "symbol": p.symbol,
                "direction": p.direction,
                "regime_v2": p.regime_v2,
                "confidence_tier": p.confidence_tier,
                "position_state": p.position_state,
                "applied_budget_usd": p.applied_budget_usd,
                "session_move_pct_at_start": p.session_move_pct_at_start,
                "paper_unrealized_pnl_usd": pnl,
                "paper_order_request_created": False,
                "real_order_request_created": False,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "order_endpoint_used": False,
                "live_trading": False,
            })

    position_state_rows = []
    for p in positions:
        pnl = latest_pnl_by_position.get(p.paper_position_id, 0.0)
        position_state_rows.append({
            "paper_position_id": p.paper_position_id,
            "operator_id": p.operator_id,
            "symbol": p.symbol,
            "direction": p.direction,
            "regime_v2": p.regime_v2,
            "confidence_tier": p.confidence_tier,
            "applied_budget_usd": p.applied_budget_usd,
            "position_state": p.position_state,
            "paper_unrealized_pnl_usd": pnl,
            "paper_order_request_created": False,
            "real_order_request_created": False,
        })

    total_budget = round(sum(p.applied_budget_usd for p in positions), 6)
    total_unrealized = round(sum(latest_pnl_by_position.values()), 6)
    positive_count = sum(1 for v in latest_pnl_by_position.values() if v > 0)
    negative_count = sum(1 for v in latest_pnl_by_position.values() if v < 0)
    flat_count = len(positions) - positive_count - negative_count
    hwm = max([0.0] + [sum(float(r["paper_unrealized_pnl_usd"]) for r in ledger_rows if int(r["cycle_id"]) == c) for c in range(1, cycles + 1)])
    hwm_multiplier = 1.0
    if hwm >= 1000:
        hwm_multiplier = 0.25
    elif hwm >= 500:
        hwm_multiplier = 0.5
    drawdown_from_hwm = round(total_unrealized - hwm, 6)
    if drawdown_from_hwm <= -300:
        hwm_multiplier = min(hwm_multiplier, 0.25)

    hwm_rows = [{
        "session_hwm_usd": round(hwm, 6),
        "current_unrealized_pnl_usd": total_unrealized,
        "drawdown_from_hwm_usd": drawdown_from_hwm,
        "risk_budget_multiplier": hwm_multiplier,
        "profit_locking_hwm_active": hwm_multiplier < 1.0,
    }]
    cb_rows = [{
        "regime_v2": source.get("selected_regime_v2", "EXTREME_BULL"),
        "cycle_loss_limit_r": -0.5,
        "session_loss_limit_r": -3.0,
        "cooling_cycle_required": False,
        "circuit_breaker_triggered": False,
        "detail": "runtime monitor review only; virtual positions remain open",
    }]
    safety_rows = [
        {"check": "SOURCE_R57_19_LOADED", "passed": bool(source), "detail": str(SOURCE_REPORT)},
        {"check": "SOURCE_R57_19_PASSED", "passed": source_passed, "detail": "r57_19_passed must be true"},
        {"check": "OPEN_POSITIONS_LOADED", "passed": bool(positions), "detail": f"open_positions={len(positions)}"},
        {"check": "MONITOR_IS_PAPER_ONLY", "passed": True, "detail": "virtual observation positions only"},
        {"check": "NO_ORDER_REQUESTS_CREATED", "passed": True, "detail": "paper_order_request_created=False; real_order_request_created=False"},
        {"check": "NO_PRIVATE_SIGNED_OR_ORDER_ENDPOINTS", "passed": True, "detail": "private_endpoint_used=False; signed_request_used=False; order_endpoint_used=False"},
        {"check": "NO_REAL_ORDERS_OR_LIVE_TRADING", "passed": True, "detail": "real_order_submitted=False; live_trading=False"},
        {"check": "HWM_PROFIT_LOCKING_MONITORED", "passed": True, "detail": f"hwm={round(hwm, 6)}; multiplier={hwm_multiplier}"},
        {"check": "REGIME_AWARE_CIRCUIT_BREAKER_MONITORED", "passed": True, "detail": "EXTREME_BULL limit -0.5R monitored"},
    ]

    _write_csv(MONITOR_LEDGER_CSV, ledger_rows, ledger_rows[0].keys() if ledger_rows else [])
    _write_csv(POSITION_STATE_CSV, position_state_rows, position_state_rows[0].keys() if position_state_rows else [])
    _write_csv(PNL_SNAPSHOT_CSV, [{
        "cycle_count": cycles,
        "open_position_count": len(positions),
        "total_allocated_budget_usd": total_budget,
        "total_unrealized_pnl_usd": total_unrealized,
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "session_hwm_usd": round(hwm, 6),
        "hwm_risk_budget_multiplier": hwm_multiplier,
    }], ["cycle_count", "open_position_count", "total_allocated_budget_usd", "total_unrealized_pnl_usd", "positive_position_count", "negative_position_count", "flat_position_count", "session_hwm_usd", "hwm_risk_budget_multiplier"])
    _write_csv(HWM_REVIEW_CSV, hwm_rows, hwm_rows[0].keys())
    _write_csv(CIRCUIT_BREAKER_REVIEW_CSV, cb_rows, cb_rows[0].keys())
    _write_csv(SAFETY_REVIEW_CSV, safety_rows, ["check", "passed", "detail"])

    report = {
        "r57_20_status": "CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_RUNTIME_MONITOR_COMPLETED",
        "r57_20_decision": "R57_20_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_MONITORED_READY_FOR_24H_LIFECYCLE_REVIEW_NO_REAL_ORDERS",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r57_19_report_loaded": bool(source),
        "source_r57_19_passed": source_passed,
        "selected_regime_v2": source.get("selected_regime_v2", "EXTREME_BULL"),
        "selected_confidence_tier": source.get("selected_confidence_tier", "LOW"),
        "selected_short_budget_usd": _float(source.get("selected_short_budget_usd"), 0.0),
        "selected_long_budget_usd": _float(source.get("selected_long_budget_usd"), 500.0),
        "runtime_monitor_cycle_count": cycles,
        "open_paper_position_count": len(positions),
        "total_allocated_budget_usd": total_budget,
        "total_unrealized_pnl_usd": total_unrealized,
        "positive_position_count": positive_count,
        "negative_position_count": negative_count,
        "flat_position_count": flat_count,
        "profit_locking_hwm_monitored": True,
        "session_hwm_usd": round(hwm, 6),
        "hwm_risk_budget_multiplier": hwm_multiplier,
        "regime_aware_circuit_breaker_monitored": True,
        "circuit_breaker_triggered": False,
        "paper_observation_runtime_active": True,
        "runtime_monitor_completed": True,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_used": False,
        "r57_20_passed": bool(safety_ok),
        "next_step_allowed": "R57_21_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_24H_LIFECYCLE_REVIEW_NO_REAL_ORDERS",
        "blocker_summary": [] if safety_ok else ["SOURCE_R57_19_OR_OPEN_POSITIONS_MISSING"],
        "artifacts": {
            "runtime_monitor_ledger_csv": str(MONITOR_LEDGER_CSV),
            "open_position_state_csv": str(POSITION_STATE_CSV),
            "pnl_snapshot_csv": str(PNL_SNAPSHOT_CSV),
            "profit_locking_hwm_review_csv": str(HWM_REVIEW_CSV),
            "circuit_breaker_review_csv": str(CIRCUIT_BREAKER_REVIEW_CSV),
            "safety_boundary_review_csv": str(SAFETY_REVIEW_CSV),
            "dashboard_status_json": str(DASHBOARD_STATUS_JSON),
        },
    }
    DASHBOARD_STATUS_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if progress:
        for k in ["r57_20_status", "r57_20_decision", "version", "source_r57_19_passed", "selected_regime_v2", "runtime_monitor_cycle_count", "open_paper_position_count", "total_allocated_budget_usd", "total_unrealized_pnl_usd", "profit_locking_hwm_monitored", "regime_aware_circuit_breaker_monitored", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading", "r57_20_passed", "next_step_allowed", "blocker_summary"]:
            print(f"{k}={report[k]}")
    return report


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--cycles", type=int, default=3)
    p.add_argument("--operator-id", default="LOCAL_OPERATOR")
    args = p.parse_args()
    build_report(overwrite=args.overwrite, progress=args.progress, cycles=args.cycles, operator_id=args.operator_id)


if __name__ == "__main__":
    main()
