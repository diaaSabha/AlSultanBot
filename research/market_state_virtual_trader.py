from __future__ import annotations

from dataclasses import dataclass
import pandas as pd


@dataclass
class VirtualPosition:
    state: str
    strategy: str
    direction: str
    entry_price: float
    size_multiplier: float
    opened_at: object


def _strategy_direction(strategy: str, state: str) -> str:
    if "SHORT" in strategy or "BEAR" in state or "BREAKDOWN" in strategy:
        return "SHORT"
    if strategy == "MEAN_REVERSION":
        return "MEAN_REVERSION_CONTEXTUAL"
    return "LONG"


def run_market_state_virtual_trader(
    timeline: pd.DataFrame,
    permissions: pd.DataFrame,
    exits: pd.DataFrame,
    sizing: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    position: VirtualPosition | None = None
    for idx in range(len(timeline)):
        t = timeline.iloc[idx]
        p = permissions.iloc[idx]
        e = exits.iloc[idx]
        s = sizing.iloc[idx]
        close = float(t.get("close", 0.0))
        state = t["engine_market_state"]
        kill = bool(p["kill_switch"])
        allowed = [x for x in str(p["allowed_strategies"]).split("|") if x]
        size_multiplier = float(s["risk_size_multiplier"])
        decision = "VIRTUAL_SKIP"
        reason = "no_allowed_strategy_or_zero_size"
        strategy = allowed[0] if allowed else "NONE"
        pnl = 0.0
        if position and (kill or bool(e["emergency_exit_signal"]) or state != position.state):
            if position.direction == "SHORT":
                pnl = (position.entry_price - close) * position.size_multiplier
            else:
                pnl = (close - position.entry_price) * position.size_multiplier
            decision = "VIRTUAL_EXIT"
            reason = f"exit_directive={e['exit_directive']} state_change={position.state}->{state}"
            position = None
        elif position:
            decision = "VIRTUAL_HOLD"
            reason = f"position_active strategy={position.strategy}"
        elif not kill and size_multiplier > 0.0 and allowed:
            direction = _strategy_direction(strategy, state)
            position = VirtualPosition(state=state, strategy=strategy, direction=direction, entry_price=close, size_multiplier=size_multiplier, opened_at=t.get("timestamp"))
            decision = "VIRTUAL_ENTER"
            reason = f"permission_matrix_allowed={strategy}; sizing_policy={s['position_sizing_policy']}"
        elif kill:
            decision = "VIRTUAL_KILL_SWITCH_SKIP"
            reason = "CHOPPY_RANDOM_WALK kill_switch blocks all strategies and size=0"
        rows.append({
            "symbol": t.get("symbol", "UNKNOWN"),
            "timeframe": t.get("timeframe", "UNKNOWN"),
            "timestamp": t.get("timestamp"),
            "engine_market_state": state,
            "virtual_decision": decision,
            "decision_reason": reason,
            "selected_strategy": strategy,
            "risk_size_multiplier": size_multiplier,
            "exit_directive": e["exit_directive"],
            "virtual_realized_pnl_points": pnl,
            "virtual_position_open": position is not None,
        })
    return pd.DataFrame(rows)
