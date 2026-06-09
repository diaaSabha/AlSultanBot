from __future__ import annotations

from typing import Dict, Optional

import pandas as pd


def _direction_sign(direction: str) -> int:
    if direction == "LONG":
        return 1
    if direction == "SHORT":
        return -1
    return 0


def _size_multiplier_for_state(state: str) -> float:
    if state == "QUIET_BULL":
        return 1.0
    if state == "VOLATILE_BULL":
        return 0.65
    if state == "QUIET_BEAR":
        return 0.75
    if state == "VOLATILE_BEAR":
        return 0.35
    if state == "QUIET_RANGE":
        return 0.55
    return 0.0


def _exit_rule_for_state(state: str) -> str:
    if state == "QUIET_BULL":
        return "TREND_TRAILING_EXIT"
    if state == "VOLATILE_BULL":
        return "WIDE_TP_FAST_INVALIDATION_EXIT"
    if state == "QUIET_BEAR":
        return "SHORT_TREND_TRAILING_EXIT"
    if state == "VOLATILE_BEAR":
        return "PANIC_FAST_EXIT_REDUCED_SIZE"
    if state == "QUIET_RANGE":
        return "MEAN_REVERSION_TARGET_EXIT"
    return "EMERGENCY_EXIT_RISK_REDUCTION"


def run_adaptive_strategy_virtual_trader(decisions: pd.DataFrame, max_holding_bars: int = 8) -> pd.DataFrame:
    rows = []
    position: Optional[Dict[str, object]] = None
    max_holding_bars = max(1, int(max_holding_bars))

    for _, row in decisions.iterrows():
        symbol = row.get("symbol", "UNKNOWN")
        timeframe = row.get("timeframe", "UNKNOWN")
        timestamp = row.get("timestamp", 0)
        close = float(row.get("close", 0.0))
        state = str(row.get("engine_market_state", ""))
        strategy = str(row.get("selected_strategy", "NONE"))
        direction = str(row.get("strategy_direction", "NONE"))
        selector_decision = str(row.get("selector_decision", ""))
        score = float(row.get("strategy_score", 0.0))
        size_multiplier = _size_multiplier_for_state(state)
        exit_rule = _exit_rule_for_state(state)
        pnl = 0.0

        if position is not None:
            position["bars_held"] = int(position["bars_held"]) + 1
            should_exit = False
            reason = ""
            if state == "CHOPPY_RANDOM_WALK":
                should_exit = True
                reason = "exit because MSE moved to CHOPPY_RANDOM_WALK kill switch"
            elif strategy != position["strategy"] or direction != position["direction"]:
                should_exit = True
                reason = "exit because selector changed strategy or direction"
            elif int(position["bars_held"]) >= max_holding_bars:
                should_exit = True
                reason = "exit because max_holding_bars reached"
            if should_exit:
                sign = _direction_sign(str(position["direction"]))
                pnl = (close - float(position["entry_price"])) * sign * float(position["size_multiplier"])
                rows.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "timestamp": timestamp,
                    "engine_market_state": state,
                    "selected_strategy": position["strategy"],
                    "strategy_direction": position["direction"],
                    "virtual_decision": "ADAPTIVE_VIRTUAL_EXIT",
                    "virtual_reason": reason,
                    "virtual_entry_price": float(position["entry_price"]),
                    "virtual_exit_price": close,
                    "virtual_size_multiplier": float(position["size_multiplier"]),
                    "exit_rule": exit_rule,
                    "strategy_score": score,
                    "virtual_realized_pnl_points": round(float(pnl), 10),
                    "virtual_position_open": False,
                })
                position = None
                continue

        if position is None:
            if selector_decision == "SELECTOR_VIRTUAL_CANDIDATE" and size_multiplier > 0.0 and _direction_sign(direction) != 0:
                position = {
                    "entry_price": close,
                    "strategy": strategy,
                    "direction": direction,
                    "size_multiplier": size_multiplier,
                    "bars_held": 0,
                }
                rows.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "timestamp": timestamp,
                    "engine_market_state": state,
                    "selected_strategy": strategy,
                    "strategy_direction": direction,
                    "virtual_decision": "ADAPTIVE_VIRTUAL_ENTER",
                    "virtual_reason": "selector candidate accepted by virtual trader",
                    "virtual_entry_price": close,
                    "virtual_exit_price": 0.0,
                    "virtual_size_multiplier": size_multiplier,
                    "exit_rule": exit_rule,
                    "strategy_score": score,
                    "virtual_realized_pnl_points": 0.0,
                    "virtual_position_open": True,
                })
            else:
                rows.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "timestamp": timestamp,
                    "engine_market_state": state,
                    "selected_strategy": strategy,
                    "strategy_direction": direction,
                    "virtual_decision": "ADAPTIVE_VIRTUAL_SKIP",
                    "virtual_reason": selector_decision,
                    "virtual_entry_price": 0.0,
                    "virtual_exit_price": 0.0,
                    "virtual_size_multiplier": 0.0,
                    "exit_rule": exit_rule,
                    "strategy_score": score,
                    "virtual_realized_pnl_points": 0.0,
                    "virtual_position_open": False,
                })
        else:
            rows.append({
                "symbol": symbol,
                "timeframe": timeframe,
                "timestamp": timestamp,
                "engine_market_state": state,
                "selected_strategy": strategy,
                "strategy_direction": direction,
                "virtual_decision": "ADAPTIVE_VIRTUAL_HOLD",
                "virtual_reason": "current virtual position remains valid",
                "virtual_entry_price": float(position["entry_price"]),
                "virtual_exit_price": 0.0,
                "virtual_size_multiplier": float(position["size_multiplier"]),
                "exit_rule": exit_rule,
                "strategy_score": score,
                "virtual_realized_pnl_points": 0.0,
                "virtual_position_open": True,
            })
    return pd.DataFrame(rows)
