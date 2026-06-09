from __future__ import annotations

import pandas as pd


def build_position_sizing_directives(timeline: pd.DataFrame) -> pd.DataFrame:
    mapping = {
        "QUIET_BULL": (1.00, "NORMAL_TREND_SIZE", 1.0),
        "VOLATILE_BULL": (0.60, "REDUCED_BREAKOUT_SIZE_WIDER_TARGETS", 1.0),
        "QUIET_BEAR": (0.75, "CONTROLLED_SHORT_SIZE", 1.0),
        "VOLATILE_BEAR": (0.35, "DEFENSIVE_SMALL_SIZE_HIGH_SLIPPAGE_RISK", 1.0),
        "QUIET_RANGE": (0.50, "MEAN_REVERSION_SMALL_SIZE", 1.0),
        "CHOPPY_RANDOM_WALK": (0.00, "KILL_SWITCH_ZERO_SIZE", 0.0),
    }
    rows = []
    for _, row in timeline.iterrows():
        state = row["engine_market_state"]
        multiplier, policy, max_leverage = mapping[state]
        rows.append({
            "symbol": row.get("symbol", "UNKNOWN"),
            "timeframe": row.get("timeframe", "UNKNOWN"),
            "timestamp": row.get("timestamp"),
            "engine_market_state": state,
            "risk_size_multiplier": multiplier,
            "max_virtual_leverage_allowed": max_leverage,
            "position_sizing_policy": policy,
            "size_blocked": multiplier == 0.0,
        })
    return pd.DataFrame(rows)
