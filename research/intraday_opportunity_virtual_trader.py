from __future__ import annotations

from typing import Dict, Optional

import pandas as pd


def _direction_sign(direction: str) -> int:
    if str(direction).upper() == "LONG":
        return 1
    if str(direction).upper() == "SHORT":
        return -1
    return 0


def _exit_rule_for_score(row: pd.Series) -> str:
    state = str(row.get("engine_market_state", ""))
    score = float(row.get("opportunity_score", 0.0))
    false_risk = float(row.get("false_entry_risk_score", 100.0))
    if state == "CHOPPY_RANDOM_WALK":
        return "EMERGENCY_NO_TRADE_EXIT"
    if false_risk >= 60.0:
        return "FAST_INVALIDATION_EXIT"
    if score >= 82.0:
        return "ALLOW_STAGED_TRAILING_EXIT"
    if state in {"VOLATILE_BULL", "VOLATILE_BEAR"}:
        return "VOLATILITY_REDUCED_SIZE_FAST_EXIT"
    if state == "QUIET_RANGE":
        return "MEAN_REVERSION_TARGET_EXIT"
    return "STANDARD_INTRADAY_EXIT"


def _size_from_score(row: pd.Series) -> float:
    base = float(row.get("virtual_size_multiplier", 0.0))
    score = float(row.get("opportunity_score", 0.0))
    false_risk = float(row.get("false_entry_risk_score", 100.0))
    if score < 58.0 or false_risk >= 65.0:
        return 0.0
    score_scale = min(1.25, max(0.25, score / 80.0))
    risk_scale = max(0.20, 1.0 - false_risk / 140.0)
    return round(float(base * score_scale * risk_scale), 6)


def run_intraday_opportunity_virtual_trader(decisions: pd.DataFrame, max_holding_bars: int = 6) -> pd.DataFrame:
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
        decision = str(row.get("opportunity_decision", ""))
        opportunity_score = float(row.get("opportunity_score", 0.0))
        false_risk = float(row.get("false_entry_risk_score", 100.0))
        size = _size_from_score(row)
        exit_rule = _exit_rule_for_score(row)
        realized = 0.0

        if position is not None:
            position["bars_held"] = int(position["bars_held"]) + 1
            should_exit = False
            reason = ""
            if state == "CHOPPY_RANDOM_WALK":
                should_exit = True
                reason = "exit because market state moved to CHOPPY_RANDOM_WALK"
            elif strategy != position["strategy"] or direction != position["direction"]:
                should_exit = True
                reason = "exit because opportunity/selector changed strategy or direction"
            elif false_risk >= 60.0:
                should_exit = True
                reason = "exit because false-entry risk became elevated"
            elif int(position["bars_held"]) >= max_holding_bars:
                should_exit = True
                reason = "exit because opportunity max_holding_bars reached"

            if should_exit:
                sign = _direction_sign(str(position["direction"]))
                realized = (close - float(position["entry_price"])) * sign * float(position["size_multiplier"])
                rows.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "timestamp": timestamp,
                    "engine_market_state": state,
                    "selected_strategy": position["strategy"],
                    "strategy_direction": position["direction"],
                    "opportunity_decision": decision,
                    "virtual_decision": "OPPORTUNITY_VIRTUAL_EXIT",
                    "virtual_reason": reason,
                    "virtual_entry_price": float(position["entry_price"]),
                    "virtual_exit_price": close,
                    "virtual_size_multiplier": float(position["size_multiplier"]),
                    "exit_rule": exit_rule,
                    "opportunity_score": opportunity_score,
                    "false_entry_risk_score": false_risk,
                    "virtual_realized_pnl_points": round(float(realized), 10),
                    "virtual_position_open": False,
                })
                position = None
                continue

        if position is None:
            if decision == "OPPORTUNITY_VIRTUAL_CANDIDATE_APPROVED" and size > 0.0 and _direction_sign(direction) != 0:
                position = {
                    "entry_price": close,
                    "strategy": strategy,
                    "direction": direction,
                    "size_multiplier": size,
                    "bars_held": 0,
                }
                rows.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "timestamp": timestamp,
                    "engine_market_state": state,
                    "selected_strategy": strategy,
                    "strategy_direction": direction,
                    "opportunity_decision": decision,
                    "virtual_decision": "OPPORTUNITY_VIRTUAL_ENTER",
                    "virtual_reason": "opportunity score approved virtual entry",
                    "virtual_entry_price": close,
                    "virtual_exit_price": 0.0,
                    "virtual_size_multiplier": size,
                    "exit_rule": exit_rule,
                    "opportunity_score": opportunity_score,
                    "false_entry_risk_score": false_risk,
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
                    "opportunity_decision": decision,
                    "virtual_decision": "OPPORTUNITY_VIRTUAL_SKIP",
                    "virtual_reason": decision,
                    "virtual_entry_price": 0.0,
                    "virtual_exit_price": 0.0,
                    "virtual_size_multiplier": 0.0,
                    "exit_rule": exit_rule,
                    "opportunity_score": opportunity_score,
                    "false_entry_risk_score": false_risk,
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
                "opportunity_decision": decision,
                "virtual_decision": "OPPORTUNITY_VIRTUAL_HOLD",
                "virtual_reason": "current opportunity virtual position remains valid",
                "virtual_entry_price": float(position["entry_price"]),
                "virtual_exit_price": 0.0,
                "virtual_size_multiplier": float(position["size_multiplier"]),
                "exit_rule": exit_rule,
                "opportunity_score": opportunity_score,
                "false_entry_risk_score": false_risk,
                "virtual_realized_pnl_points": 0.0,
                "virtual_position_open": True,
            })
    return pd.DataFrame(rows)
