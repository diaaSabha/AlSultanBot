from __future__ import annotations

from typing import Dict, Any

VERSION = "0.45.7.60-r60.14-FS3-r59-contract-compat"


def _f(value, default=0.0) -> float:
    try:
        return float(value)
    except Exception:
        return float(default)


def _payload_value(payload: dict, *keys, default=0.0):
    for key in keys:
        if key in payload:
            return payload[key]
    return default


def evaluate_symbol_timing(payload: dict, edge_type: str = "TREND_BULL_LONG", pullback_threshold_pct: float = 11, overextended_pct: float = 25) -> dict:
    payload = payload or {}
    symbol = str(payload.get("symbol") or "UNKNOWN")
    last_price = _f(_payload_value(payload, "last_price", "lastPrice", default=0.0))
    high_price = _f(_payload_value(payload, "high_price", "highPrice", default=last_price))
    low_price = _f(_payload_value(payload, "low_price", "lowPrice", default=last_price))
    change_pct = _f(_payload_value(payload, "price_change_percent", "priceChangePercent", default=0.0))

    price_range = max(0.000001, high_price - low_price)
    pullback_pct_of_range = max(0.0, (high_price - last_price) / price_range * 100.0)

    if change_pct >= float(overextended_pct):
        allowed = False
        reason = "BULL_ENTRY_24H_MOVE_OVEREXTENDED"
        decision = "BLOCKED"
        risk = 0.0
    elif pullback_pct_of_range >= float(pullback_threshold_pct):
        allowed = True
        reason = "BULL_PULLBACK_ENTRY_ALLOWED"
        decision = "ALLOWED"
        risk = 0.75
    else:
        allowed = False
        reason = "BULL_ENTRY_WAITING_FOR_PULLBACK"
        decision = "BLOCKED"
        risk = 0.0

    return {
        "symbol": symbol,
        "edge_type": edge_type,
        "entry_allowed": bool(allowed),
        "decision": decision,
        "reason": reason,
        "risk_multiplier": risk,
        "pullback_pct_of_range": round(pullback_pct_of_range, 6),
        "price_change_percent": change_pct,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "runner_logic_changed": False,
        "router_logic_changed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }


def evaluate_bull_timing(regime: str, payloads: Dict[str, Dict[str, Any]] | None, pullback_threshold_pct: float = 11, overextended_pct: float = 25) -> dict:
    resolved = str(regime or "UNKNOWN").upper()
    payloads = payloads or {}
    active = resolved in {"BULL", "EXTREME_BULL"}

    symbol_timing = {}
    if active:
        for symbol, payload in payloads.items():
            row = dict(payload or {})
            row.setdefault("symbol", symbol)
            symbol_timing[symbol] = evaluate_symbol_timing(row, "TREND_BULL_LONG", pullback_threshold_pct, overextended_pct)
    else:
        for symbol in payloads:
            symbol_timing[symbol] = {
                "symbol": symbol,
                "entry_allowed": False,
                "decision": "BLOCKED",
                "reason": "BULL_ENTRY_TIMING_DISABLED_NOT_BULL_REGIME",
                "risk_multiplier": 0.0,
            }

    allowed_count = sum(1 for item in symbol_timing.values() if item.get("entry_allowed"))

    return {
        "regime": resolved,
        "bull_entry_timing_active": bool(active),
        "allowed_symbol_count": int(allowed_count),
        "symbol_timing": symbol_timing,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "runner_logic_changed": False,
        "router_logic_changed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }


def build_timing(enabled=True, *args, **kwargs) -> dict:
    if isinstance(enabled, bool):
        return {
            "bull_entry_timing_active": bool(enabled),
            "dashboard_compatible": True,
            "dashboard_rebuild_required": False,
            "runner_logic_changed": False,
            "router_logic_changed": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_submitted": False,
            "live_trading": False,
        }
    return evaluate_bull_timing(str(enabled), *args, **kwargs)

# === R60_14_FS4_REMAINING_COMPAT ===
# r59-r10 bull pullback recovery entry gate compatibility.
# No r60.14 change / no orders / no live trading.

def evaluate_bull_entry_quality(regime, payloads, previous_snapshot, btc_24h_change_percent=0.0):
    resolved = str(regime or "UNKNOWN").upper()
    payloads = payloads or {}
    previous_snapshot = previous_snapshot or {}
    previous_timing = previous_snapshot.get("symbol_timing", {}) if isinstance(previous_snapshot, dict) else {}
    active = resolved in {"BULL", "EXTREME_BULL"}
    symbol_timing = {}

    def _num(value, default=0.0):
        try:
            return float(value)
        except Exception:
            return float(default)

    if not active:
        for symbol in payloads:
            symbol_timing[symbol] = {
                "symbol": symbol,
                "last_price": _num(payloads.get(symbol, {}).get("lastPrice", 0.0)),
                "entry_allowed": False,
                "decision": "BLOCKED",
                "reason": "BULL_ENTRY_TIMING_DISABLED_NOT_BULL_REGIME",
                "risk_multiplier": 0.0,
            }
        return {
            "regime": resolved,
            "bull_entry_timing_active": False,
            "allowed_symbol_count": 0,
            "symbol_timing": symbol_timing,
            "dashboard_compatible": True,
            "dashboard_rebuild_required": False,
            "runner_logic_changed": False,
            "router_logic_changed": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_submitted": False,
            "live_trading": False,
        }

    btc_change = _num(btc_24h_change_percent, 0.0)

    for symbol, payload in payloads.items():
        payload = payload or {}
        last_price = _num(payload.get("lastPrice", payload.get("last_price", 0.0)))
        high_price = _num(payload.get("highPrice", payload.get("high_price", last_price)))
        low_price = _num(payload.get("lowPrice", payload.get("low_price", last_price)))
        change_pct = _num(payload.get("priceChangePercent", payload.get("price_change_percent", 0.0)))
        quote_volume = _num(payload.get("quoteVolume", payload.get("quote_volume", 0.0)))
        trade_count = _num(payload.get("count", 0.0))

        prev_row = previous_timing.get(symbol) if isinstance(previous_timing, dict) else None
        allowed = False
        reason = "BULL_RECOVERY_SNAPSHOT_PENDING"
        risk = 0.0

        if quote_volume < 1_000_000:
            reason = "BULL_LIQUIDITY_TOO_LOW"
        elif not isinstance(prev_row, dict) or "last_price" not in prev_row:
            reason = "BULL_RECOVERY_SNAPSHOT_PENDING"
        else:
            prev_price = _num(prev_row.get("last_price"), last_price)
            if last_price <= prev_price:
                reason = "BULL_PULLBACK_STILL_FALLING_WAIT"
            elif symbol != "BTCUSDT" and change_pct < (btc_change - 0.75):
                reason = "BULL_RELATIVE_STRENGTH_TOO_WEAK"
            else:
                allowed = True
                reason = "BULL_PULLBACK_RECOVERY_CONFIRMED"
                risk = 0.75

        price_range = max(0.000001, high_price - low_price)
        pullback_pct_of_range = max(0.0, (high_price - last_price) / price_range * 100.0)

        symbol_timing[symbol] = {
            "symbol": symbol,
            "last_price": last_price,
            "entry_allowed": bool(allowed),
            "decision": "ALLOWED" if allowed else "BLOCKED",
            "reason": reason,
            "risk_multiplier": risk,
            "quote_volume": quote_volume,
            "trade_count": trade_count,
            "price_change_percent": change_pct,
            "pullback_pct_of_range": round(pullback_pct_of_range, 6),
        }

    allowed_count = sum(1 for row in symbol_timing.values() if row.get("entry_allowed"))
    return {
        "regime": resolved,
        "bull_entry_timing_active": True,
        "allowed_symbol_count": int(allowed_count),
        "symbol_timing": symbol_timing,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "runner_logic_changed": False,
        "router_logic_changed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }
