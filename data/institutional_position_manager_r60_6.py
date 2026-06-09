
from __future__ import annotations

"""
r60.6 — Position Manager v2 / Dynamic Exit Contract

No Runtime / No Orders

Purpose:
- Build the dynamic exit contract for the clean r60 Institutional Runner v2.
- Consume r60.5 portfolio risk output as source context only.
- Define review-only position lifecycle rules:
  ATR stop, TP1, TP2, HWM trailing, early adverse exit, momentum failure exit,
  profit lock, and session circuit breaker.
- Validate the contract using deterministic hypothetical scenarios only.
- Do NOT start a runner.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.6"
STEP_NAME = "Position Manager v2 / Dynamic Exit Contract"

R60_ROOT = Path("memory/institutional_runner_v2")
PORTFOLIO_RISK_PATH = R60_ROOT / "r60_5_portfolio_risk_latest.json"
POSITION_CONTRACT_JSON_PATH = R60_ROOT / "r60_6_position_manager_contract.json"
POSITION_SCENARIOS_JSON_PATH = R60_ROOT / "r60_6_position_manager_scenarios_latest.json"
POSITION_SCENARIOS_CSV_PATH = R60_ROOT / "r60_6_position_manager_scenarios_latest.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_6_source_of_truth.json"

REFERENCE_ACCOUNT_SIZE_USD = 500.0
DEFAULT_ATR_MULT_STOP = 1.5
DEFAULT_TP1_ATR_MULT = 1.0
DEFAULT_TP2_ATR_MULT = 2.5
DEFAULT_TRAIL_ARM_ATR_MULT = 2.0
DEFAULT_TRAIL_DISTANCE_ATR_MULT = 1.0
DEFAULT_BREAKEVEN_ARM_ATR_MULT = 1.0
MOMENTUM_FAILURE_MIN_AGE_CYCLES = 5
MOMENTUM_FAILURE_MIN_MOVE_ATR = 0.30
HWM_PROFIT_RETRACE_THRESHOLD = 0.50
EARLY_ADVERSE_ATR_MULT = 0.60
PROFIT_LOCK_RETRACE_THRESHOLD = 0.50
SESSION_LOSS_LIMIT_BY_REGIME = {
    "EXTREME_BULL": 0.03,
    "BULL": 0.03,
    "SIDEWAYS": 0.02,
    "HIGH_VOLATILITY": 0.015,
    "BEAR": 0.03,
    "EXTREME_BEAR": 0.025,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def governance_locks() -> Dict[str, object]:
    return {
        "public_data_only": True,
        "paper_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "paper_order_request_created": False,
        "paper_position_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "r60_runtime_start_allowed": False,
        "network_used": False,
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


class PositionState:
    def __init__(
        self,
        symbol: str,
        direction: str,
        entry_price: float,
        current_price: float,
        atr_at_entry: float,
        current_atr: float,
        age_cycles: int,
        size_usd: float,
        high_water_mark_price: float,
        low_water_mark_price: float,
        partial_exit_done: bool = False,
        session_pnl_usd: float = 0.0,
        session_hwm_pnl_usd: float = 0.0,
        consecutive_losses: int = 0,
        regime: str = "SIDEWAYS",
    ):
        self.symbol = symbol
        self.direction = direction
        self.entry_price = float(entry_price)
        self.current_price = float(current_price)
        self.atr_at_entry = float(atr_at_entry)
        self.current_atr = float(current_atr)
        self.age_cycles = int(age_cycles)
        self.size_usd = float(size_usd)
        self.high_water_mark_price = float(high_water_mark_price)
        self.low_water_mark_price = float(low_water_mark_price)
        self.partial_exit_done = bool(partial_exit_done)
        self.session_pnl_usd = float(session_pnl_usd)
        self.session_hwm_pnl_usd = float(session_hwm_pnl_usd)
        self.consecutive_losses = int(consecutive_losses)
        self.regime = regime


def signed_move(price: float, entry: float, direction: str) -> float:
    return price - entry if direction == "LONG" else entry - price


def initial_stop_price(entry_price: float, atr: float, direction: str) -> float:
    return entry_price - DEFAULT_ATR_MULT_STOP * atr if direction == "LONG" else entry_price + DEFAULT_ATR_MULT_STOP * atr


def tp1_price(entry_price: float, atr: float, direction: str) -> float:
    return entry_price + DEFAULT_TP1_ATR_MULT * atr if direction == "LONG" else entry_price - DEFAULT_TP1_ATR_MULT * atr


def tp2_price(entry_price: float, atr: float, direction: str) -> float:
    return entry_price + DEFAULT_TP2_ATR_MULT * atr if direction == "LONG" else entry_price - DEFAULT_TP2_ATR_MULT * atr


def update_dynamic_stop(state: PositionState) -> Dict[str, object]:
    direction = state.direction
    atr = max(state.current_atr, 1e-12)
    stop = initial_stop_price(state.entry_price, state.atr_at_entry, direction)
    breakeven_armed = False
    trailing_armed = False

    if direction == "LONG":
        favorable_hwm_move = state.high_water_mark_price - state.entry_price
        if favorable_hwm_move >= DEFAULT_BREAKEVEN_ARM_ATR_MULT * atr:
            stop = max(stop, state.entry_price)
            breakeven_armed = True
        if favorable_hwm_move >= DEFAULT_TRAIL_ARM_ATR_MULT * atr:
            stop = max(stop, state.high_water_mark_price - DEFAULT_TRAIL_DISTANCE_ATR_MULT * atr)
            trailing_armed = True
    else:
        favorable_lwm_move = state.entry_price - state.low_water_mark_price
        if favorable_lwm_move >= DEFAULT_BREAKEVEN_ARM_ATR_MULT * atr:
            stop = min(stop, state.entry_price)
            breakeven_armed = True
        if favorable_lwm_move >= DEFAULT_TRAIL_ARM_ATR_MULT * atr:
            stop = min(stop, state.low_water_mark_price + DEFAULT_TRAIL_DISTANCE_ATR_MULT * atr)
            trailing_armed = True

    return {
        "dynamic_stop_price": round(stop, 12),
        "breakeven_armed": breakeven_armed,
        "trailing_armed": trailing_armed,
    }


def evaluate_position_exit(state: PositionState) -> Dict[str, object]:
    atr = max(state.current_atr, state.atr_at_entry, 1e-12)
    dynamic_stop = update_dynamic_stop(state)
    stop = dynamic_stop["dynamic_stop_price"]
    tp1 = tp1_price(state.entry_price, state.atr_at_entry, state.direction)
    tp2 = tp2_price(state.entry_price, state.atr_at_entry, state.direction)
    move = signed_move(state.current_price, state.entry_price, state.direction)
    move_atr = move / atr

    reasons: List[str] = []
    action = "HOLD"
    exit_fraction = 0.0

    if state.direction == "LONG" and state.current_price <= stop:
        action = "EXIT_STOP_OR_TRAILING"
        reasons.append("PRICE_TOUCHED_DYNAMIC_STOP")
        exit_fraction = 1.0
    elif state.direction == "SHORT" and state.current_price >= stop:
        action = "EXIT_STOP_OR_TRAILING"
        reasons.append("PRICE_TOUCHED_DYNAMIC_STOP")
        exit_fraction = 1.0

    if action == "HOLD":
        if not state.partial_exit_done:
            if state.direction == "LONG" and state.current_price >= tp1:
                action = "EXIT_PARTIAL_TP1"
                reasons.append("TP1_REACHED")
                exit_fraction = 0.50
            elif state.direction == "SHORT" and state.current_price <= tp1:
                action = "EXIT_PARTIAL_TP1"
                reasons.append("TP1_REACHED")
                exit_fraction = 0.50
        else:
            if state.direction == "LONG" and state.current_price >= tp2:
                action = "EXIT_FULL_TP2"
                reasons.append("TP2_REACHED_AFTER_PARTIAL")
                exit_fraction = 1.0
            elif state.direction == "SHORT" and state.current_price <= tp2:
                action = "EXIT_FULL_TP2"
                reasons.append("TP2_REACHED_AFTER_PARTIAL")
                exit_fraction = 1.0

    if action == "HOLD" and move_atr <= -EARLY_ADVERSE_ATR_MULT:
        action = "EXIT_EARLY_ADVERSE_MOVE"
        reasons.append("EARLY_ADVERSE_MOVE_EXCEEDED")
        exit_fraction = 1.0

    if action == "HOLD" and state.age_cycles >= MOMENTUM_FAILURE_MIN_AGE_CYCLES and abs(move_atr) < MOMENTUM_FAILURE_MIN_MOVE_ATR:
        action = "EXIT_MOMENTUM_FAILURE"
        reasons.append("AGED_POSITION_WITH_INSUFFICIENT_ATR_PROGRESS")
        exit_fraction = 1.0

    if action == "HOLD":
        favorable_hwm_move = state.high_water_mark_price - state.entry_price if state.direction == "LONG" else state.entry_price - state.low_water_mark_price
        current_profit_move = max(0.0, move)
        if favorable_hwm_move > 0.5 * atr and current_profit_move < (1.0 - HWM_PROFIT_RETRACE_THRESHOLD) * favorable_hwm_move:
            action = "EXIT_HWM_PROFIT_RETRACE"
            reasons.append("HWM_PROFIT_RETRACE_THRESHOLD_BREACHED")
            exit_fraction = 1.0

    return {
        "symbol": state.symbol,
        "direction": state.direction,
        "entry_price": state.entry_price,
        "current_price": state.current_price,
        "atr_at_entry": state.atr_at_entry,
        "current_atr": state.current_atr,
        "age_cycles": state.age_cycles,
        "partial_exit_done": state.partial_exit_done,
        "initial_stop_price": round(initial_stop_price(state.entry_price, state.atr_at_entry, state.direction), 12),
        "dynamic_stop_price": dynamic_stop["dynamic_stop_price"],
        "tp1_price": round(tp1, 12),
        "tp2_price": round(tp2, 12),
        "breakeven_armed": dynamic_stop["breakeven_armed"],
        "trailing_armed": dynamic_stop["trailing_armed"],
        "move_atr": round(move_atr, 8),
        "exit_action": action,
        "exit_fraction": exit_fraction,
        "exit_reason_codes": reasons,
        "paper_position_closed": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "review_only": True,
    }


def profit_lock_check(session_pnl_usd: float, session_hwm_pnl_usd: float) -> Dict[str, object]:
    if session_hwm_pnl_usd <= 0:
        return {"profit_lock_triggered": False, "drawdown_from_hwm_fraction": 0.0, "reason": "NO_POSITIVE_HWM"}
    drawdown = (session_hwm_pnl_usd - session_pnl_usd) / session_hwm_pnl_usd
    return {
        "profit_lock_triggered": drawdown >= PROFIT_LOCK_RETRACE_THRESHOLD,
        "drawdown_from_hwm_fraction": round(drawdown, 8),
        "reason": "PROFIT_LOCK_RETRACE_THRESHOLD" if drawdown >= PROFIT_LOCK_RETRACE_THRESHOLD else "PROFIT_LOCK_NOT_TRIGGERED",
    }


def circuit_breaker_check(regime: str, session_pnl_usd: float, account_size_usd: float, consecutive_losses: int) -> Dict[str, object]:
    loss_fraction = max(0.0, -session_pnl_usd / max(account_size_usd, 1e-12))
    threshold = SESSION_LOSS_LIMIT_BY_REGIME.get(regime, 0.02)
    triggered = False
    reasons: List[str] = []
    if loss_fraction >= threshold:
        triggered = True
        reasons.append("SESSION_LOSS_LIMIT")
    if consecutive_losses >= 5:
        triggered = True
        reasons.append("CONSECUTIVE_LOSS_STREAK")
    return {"circuit_breaker_triggered": triggered, "session_loss_fraction": round(loss_fraction, 8), "session_loss_threshold": threshold, "reason_codes": reasons}


def contract_payload() -> Dict[str, object]:
    return {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "position_manager_contract_status": "POSITION_MANAGER_V2_DYNAMIC_EXIT_CONTRACT_CREATED",
        "rules": {
            "initial_stop": {"method": "ATR_MULTIPLE", "atr_multiple": DEFAULT_ATR_MULT_STOP},
            "tp1": {"method": "PARTIAL_EXIT", "atr_multiple": DEFAULT_TP1_ATR_MULT, "exit_fraction": 0.50},
            "tp2": {"method": "FULL_EXIT_AFTER_PARTIAL", "atr_multiple": DEFAULT_TP2_ATR_MULT, "exit_fraction": 1.0},
            "breakeven": {"armed_after_atr_multiple": DEFAULT_BREAKEVEN_ARM_ATR_MULT},
            "trailing_hwm": {"armed_after_atr_multiple": DEFAULT_TRAIL_ARM_ATR_MULT, "trail_distance_atr_multiple": DEFAULT_TRAIL_DISTANCE_ATR_MULT},
            "early_adverse_exit": {"adverse_move_atr_multiple": EARLY_ADVERSE_ATR_MULT},
            "momentum_failure_exit": {"minimum_age_cycles": MOMENTUM_FAILURE_MIN_AGE_CYCLES, "minimum_move_atr": MOMENTUM_FAILURE_MIN_MOVE_ATR},
            "profit_lock": {"hwm_retrace_threshold": PROFIT_LOCK_RETRACE_THRESHOLD},
            "session_circuit_breaker": {"session_loss_limit_by_regime": SESSION_LOSS_LIMIT_BY_REGIME, "consecutive_losses_limit": 5},
        },
        "review_only": True,
        **governance_locks(),
    }


def build_scenarios() -> Dict[str, object]:
    portfolio = _read_json(PORTFOLIO_RISK_PATH)
    blockers = []
    if not portfolio:
        blockers.append("SOURCE_R60_5_PORTFOLIO_RISK_MISSING")
    if not portfolio.get("r60_5_passed"):
        blockers.append("SOURCE_R60_5_NOT_PASSED")

    regime = portfolio.get("resolved_regime", "EXTREME_BULL")
    scenarios = [
        PositionState("BTCUSDT", "LONG", 100.0, 98.9, 1.0, 1.0, 1, 100.0, 100.2, 98.9, False, -1.1, 0.0, 0, regime),
        PositionState("BTCUSDT", "LONG", 100.0, 101.1, 1.0, 1.0, 2, 100.0, 101.1, 100.0, False, 1.1, 1.1, 0, regime),
        PositionState("BTCUSDT", "LONG", 100.0, 102.8, 1.0, 1.0, 6, 100.0, 103.0, 100.0, True, 2.8, 3.0, 0, regime),
        PositionState("BTCUSDT", "LONG", 100.0, 100.1, 1.0, 1.0, 7, 100.0, 100.2, 99.9, False, 0.1, 0.2, 0, regime),
        PositionState("BTCUSDT", "LONG", 100.0, 101.0, 1.0, 1.0, 8, 100.0, 102.2, 100.0, False, 1.0, 2.2, 0, regime),
        PositionState("ETHUSDT", "SHORT", 100.0, 101.0, 1.0, 1.0, 1, 100.0, 100.0, 99.8, False, -1.0, 0.0, 0, regime),
    ]
    scenario_results = [evaluate_position_exit(s) for s in scenarios]
    profit_lock = profit_lock_check(session_pnl_usd=45.0, session_hwm_pnl_usd=100.0)
    circuit_breaker = circuit_breaker_check(regime=regime, session_pnl_usd=-20.0, account_size_usd=REFERENCE_ACCOUNT_SIZE_USD, consecutive_losses=2)
    loss_streak_breaker = circuit_breaker_check(regime=regime, session_pnl_usd=-1.0, account_size_usd=REFERENCE_ACCOUNT_SIZE_USD, consecutive_losses=5)

    return {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_5_portfolio_risk_loaded": bool(portfolio),
        "source_r60_5_passed": bool(portfolio.get("r60_5_passed")),
        "source_portfolio_approved_review_only_count": portfolio.get("portfolio_approved_review_only_count", 0),
        "position_manager_status": "POSITION_MANAGER_V2_DYNAMIC_EXIT_CONTRACT_COMPLETED",
        "position_manager_decision": "POSITION_MANAGER_V2_READY_FOR_R60_7_DRY_CYCLE_INTEGRATION_NO_RUNTIME",
        "scenario_count": len(scenario_results),
        "scenario_results": scenario_results,
        "profit_lock_scenario": profit_lock,
        "circuit_breaker_scenario": circuit_breaker,
        "loss_streak_circuit_breaker_scenario": loss_streak_breaker,
        "position_manager_contract_created": True,
        "position_manager_review_only": True,
        "runtime_position_update_executed": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.7_DRY_CYCLE_INTEGRATION_NO_POSITION_OPENING",
        "blocker_summary": blockers,
        "r60_6_passed": len(blockers) == 0,
        **governance_locks(),
    }


def write_outputs(contract: Dict[str, object], scenarios: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(POSITION_CONTRACT_JSON_PATH, contract)
    _write_json(POSITION_SCENARIOS_JSON_PATH, scenarios)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.6 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "POSITION_MANAGER_LAYER_ONLY_NO_RUNTIME",
        "position_contract_path": str(POSITION_CONTRACT_JSON_PATH),
        "position_scenarios_path": str(POSITION_SCENARIOS_JSON_PATH),
        "source_portfolio_risk_path": str(PORTFOLIO_RISK_PATH),
        "next_implementation_step": "r60.7 Dry Cycle Integration / No Position Opening",
        "r60_6_passed": scenarios.get("r60_6_passed"),
        **governance_locks(),
    })

    fields = ["timestamp_utc", "symbol", "direction", "entry_price", "current_price", "atr_at_entry", "current_atr", "age_cycles", "partial_exit_done", "initial_stop_price", "dynamic_stop_price", "tp1_price", "tp2_price", "breakeven_armed", "trailing_armed", "move_atr", "exit_action", "exit_fraction", "exit_reason_codes", "paper_position_closed", "paper_order_request_created", "real_order_submitted", "review_only"]
    with POSITION_SCENARIOS_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in scenarios.get("scenario_results", []):
            out = {k: row.get(k) for k in fields}
            out["timestamp_utc"] = scenarios.get("timestamp_utc")
            out["exit_reason_codes"] = "|".join(row.get("exit_reason_codes", []))
            writer.writerow(out)


def run_position_manager_contract(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    contract = contract_payload()
    scenarios = build_scenarios()
    write_outputs(contract, scenarios)
    if progress:
        print(f"r60.6 position_manager_status={scenarios['position_manager_status']}")
        print(f"r60.6 scenario_count={scenarios['scenario_count']}")
        for row in scenarios.get("scenario_results", []):
            print(f"r60.6 {row['symbol']} {row['direction']} action={row['exit_action']} reasons={row['exit_reason_codes']}")
        print(f"r60.6 profit_lock_triggered={scenarios['profit_lock_scenario']['profit_lock_triggered']}")
        print(f"r60.6 circuit_breaker_triggered={scenarios['circuit_breaker_scenario']['circuit_breaker_triggered']}")
        print(f"r60.6 next_step_allowed={scenarios['next_step_allowed']}")
    return scenarios


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_position_manager_contract(overwrite=args.overwrite, progress=args.progress)

    for key in ["position_manager_status", "position_manager_decision", "version", "source_r60_5_portfolio_risk_loaded", "source_r60_5_passed", "source_portfolio_approved_review_only_count", "scenario_count", "position_manager_contract_created", "position_manager_review_only", "runtime_position_update_executed", "dashboard_compatible", "dashboard_rebuild_required", "runner_execution_started", "paper_runtime_started", "paper_position_created", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "private_endpoint_used", "signed_request_used", "order_endpoint_used", "live_trading", "network_used", "r60_6_passed", "next_step_allowed", "blocker_summary"]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_6_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
