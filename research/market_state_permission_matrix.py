from __future__ import annotations

import pandas as pd
from research.market_state_constants import PERMISSION_MATRIX


def apply_permission_matrix(timeline: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in timeline.iterrows():
        state = row["engine_market_state"]
        permission = PERMISSION_MATRIX[state]
        rows.append({
            "symbol": row.get("symbol", "UNKNOWN"),
            "timeframe": row.get("timeframe", "UNKNOWN"),
            "timestamp": row.get("timestamp"),
            "engine_market_state": state,
            "allowed_strategies": "|".join(permission["allowed_strategies"]),
            "blocked_strategies": "|".join(permission["blocked_strategies"]),
            "kill_switch": bool(permission["kill_switch"]),
            "permission_decision": "KILL_SWITCH" if permission["kill_switch"] else "STRATEGY_FILTER_ACTIVE",
        })
    return pd.DataFrame(rows)
