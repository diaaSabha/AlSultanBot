from __future__ import annotations

import pandas as pd

from research.adaptive_strategy_selector_constants import (
    STATE_TO_ALLOWED_STRATEGIES,
    STATE_TO_PRIMARY_STRATEGY,
    STRATEGY_NONE,
)


def build_strategy_permission_matrix() -> pd.DataFrame:
    rows = []
    for state, allowed in STATE_TO_ALLOWED_STRATEGIES.items():
        rows.append({
            "engine_market_state": state,
            "primary_strategy": STATE_TO_PRIMARY_STRATEGY[state],
            "allowed_strategies": "|".join(allowed) if allowed else "NONE",
            "kill_switch": state == "CHOPPY_RANDOM_WALK",
            "trend_following_allowed": "TREND_FOLLOWING_LONG" in allowed,
            "breakout_allowed": "BREAKOUT_MOMENTUM_LONG" in allowed,
            "short_bias_allowed": "SHORT_TREND_FOLLOWING" in allowed,
            "panic_short_defense_allowed": "PANIC_SHORT_DEFENSE" in allowed,
            "mean_reversion_allowed": "MEAN_REVERSION" in allowed,
            "selection_rule": _selection_rule_for_state(state),
        })
    return pd.DataFrame(rows)


def _selection_rule_for_state(state: str) -> str:
    if state == "QUIET_BULL":
        return "Allow trend-following long only when trend slope and confidence confirm quiet bullish persistence."
    if state == "VOLATILE_BULL":
        return "Allow breakout/momentum long only when volatility expansion confirms constructive upside pressure."
    if state == "QUIET_BEAR":
        return "Allow virtual short trend-following only when trend slope confirms quiet bearish pressure."
    if state == "VOLATILE_BEAR":
        return "Allow panic short defense with reduced sizing and fast-exit rules only."
    if state == "QUIET_RANGE":
        return "Allow mean-reversion only when Hurst/range compression supports range behavior."
    if state == "CHOPPY_RANDOM_WALK":
        return "Kill switch: block all strategies and set virtual size to zero."
    return "Unknown state: block strategy selection."


def is_strategy_allowed(state: str, strategy: str) -> bool:
    if strategy == STRATEGY_NONE:
        return False
    return strategy in STATE_TO_ALLOWED_STRATEGIES.get(state, [])
