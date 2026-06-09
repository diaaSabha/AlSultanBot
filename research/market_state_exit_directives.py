from __future__ import annotations

import pandas as pd


def build_exit_intelligence_directives(timeline: pd.DataFrame) -> pd.DataFrame:
    rows = []
    prev_state = None
    for _, row in timeline.iterrows():
        state = row["engine_market_state"]
        directive = "HOLD_STANDARD_EXIT_POLICY"
        trailing_action = "STANDARD_TRAILING_STOP"
        partial_close_action = "NO_PARTIAL_CLOSE"
        emergency = False
        if state == "CHOPPY_RANDOM_WALK":
            directive = "EMERGENCY_EXIT_RISK_REDUCTION"
            trailing_action = "TIGHTEN_TRAILING_STOPS_IMMEDIATELY"
            partial_close_action = "ENABLE_PARTIAL_CLOSE_TO_ESCAPE_RANDOM_WALK"
            emergency = True
        elif state == "VOLATILE_BEAR":
            directive = "FAST_DEFENSIVE_EXIT_POLICY"
            trailing_action = "TIGHT_FAST_TRAILING_STOP"
            partial_close_action = "ALLOW_PARTIAL_CLOSE_ON_LIQUIDITY_WEAKNESS"
        elif state == "VOLATILE_BULL":
            directive = "WIDE_BREAKOUT_EXIT_WITH_VOLATILITY_BUFFER"
            trailing_action = "WIDER_VOLATILITY_ADJUSTED_TRAILING_STOP"
        elif state in {"QUIET_BULL", "QUIET_BEAR"}:
            directive = "TREND_FOLLOWING_EXIT_POLICY"
            trailing_action = "ALLOW_TREND_TRAILING_STOP"
        elif state == "QUIET_RANGE":
            directive = "MEAN_REVERSION_EXIT_POLICY"
            trailing_action = "TIGHT_RANGE_REVERSION_EXIT"
        if prev_state and prev_state != state and state == "CHOPPY_RANDOM_WALK":
            directive = "REGIME_SHIFT_TO_CHOPPY_EMERGENCY_EXIT"
            emergency = True
        rows.append({
            "symbol": row.get("symbol", "UNKNOWN"),
            "timeframe": row.get("timeframe", "UNKNOWN"),
            "timestamp": row.get("timestamp"),
            "previous_market_state": prev_state or state,
            "engine_market_state": state,
            "exit_directive": directive,
            "trailing_stop_action": trailing_action,
            "partial_close_action": partial_close_action,
            "emergency_exit_signal": emergency,
        })
        prev_state = state
    return pd.DataFrame(rows)
