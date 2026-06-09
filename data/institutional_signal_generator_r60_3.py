
from __future__ import annotations

"""
r60.3 — Signal Generator v2 + Edge Signal Scoring

No Runtime / No Orders

Purpose:
- Consume r60.1 market snapshot and r60.2 regime snapshot.
- Score the r60 reference edges without activating them.
- Produce per-edge signal_score 0..10, signal_tier, reason codes and blocker codes.
- Keep all runtime/order boundaries closed.

Edges scored:
- Edge #1 BTCUSDT TREND_BULL_LONG
- Edge #1 BNBUSDT TREND_BULL_LONG
- Edge #2 ETHUSDT FUNDING_SHORT
- Edge #3 SOLUSDT VOLATILITY_PULLBACK
"""

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

VERSION = "0.45.7.60-r60.3"
STEP_NAME = "Signal Generator v2 + Edge Signal Scoring"

R60_ROOT = Path("memory/institutional_runner_v2")
MARKET_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
REGIME_SNAPSHOT_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
SIGNAL_SCORES_JSON_PATH = R60_ROOT / "r60_3_signal_scores_latest.json"
SIGNAL_SCORES_CSV_PATH = R60_ROOT / "r60_3_signal_scores_latest.csv"
SIGNAL_HISTORY_CSV_PATH = R60_ROOT / "r60_3_signal_score_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_3_source_of_truth.json"

EDGE_CATALOG_R60 = [
    {
        "edge_id": "Edge #1",
        "edge_name": "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "edge_type": "TREND_BULL_LONG",
        "symbol": "BTCUSDT",
        "direction": "LONG",
    },
    {
        "edge_id": "Edge #1",
        "edge_name": "TREND_BULL_LONG_PUBLIC_OBSERVATION",
        "edge_type": "TREND_BULL_LONG",
        "symbol": "BNBUSDT",
        "direction": "LONG",
    },
    {
        "edge_id": "Edge #2",
        "edge_name": "FUNDING_UNWIND_SHORT_PUBLIC_OBSERVATION",
        "edge_type": "FUNDING_SHORT",
        "symbol": "ETHUSDT",
        "direction": "SHORT",
    },
    {
        "edge_id": "Edge #3",
        "edge_name": "VOLATILITY_PULLBACK_LONG_PUBLIC_OBSERVATION",
        "edge_type": "VOLATILITY_PULLBACK",
        "symbol": "SOLUSDT",
        "direction": "LONG",
    },
]

BULL_REGIMES = {"BULL", "EXTREME_BULL"}
BEAR_REGIMES = {"BEAR", "EXTREME_BEAR"}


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


def _f(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _timeframe_candles(market_snapshot: dict, symbol: str, interval: str) -> dict:
    return (
        market_snapshot.get("symbol_snapshots", {})
        .get(symbol, {})
        .get("timeframes", {})
        .get(interval, {})
    )


def _feature_summary(market_snapshot: dict, symbol: str) -> dict:
    return (
        market_snapshot.get("symbol_snapshots", {})
        .get(symbol, {})
        .get("feature_summary", {})
    )


def _symbol_regime_metrics(regime_snapshot: dict, symbol: str) -> dict:
    return regime_snapshot.get("symbol_metrics", {}).get(symbol, {})


def _ema_series(values: List[float], period: int) -> List[float]:
    if not values:
        return []
    k = 2.0 / (period + 1.0)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1.0 - k))
    return out


def rsi_from_returns(short_return_percent: float, mid_return_percent: float, long_return_percent: float) -> float:
    """
    Approximate RSI proxy from available r60.1 aggregate returns.
    r60.4+ can replace this with full close arrays if needed.
    """
    weighted = 0.50 * short_return_percent + 0.30 * mid_return_percent + 0.20 * long_return_percent
    # Smooth logistic transformation into RSI-like 0..100.
    return 100.0 / (1.0 + math.exp(-weighted * 2.0))


def macd_hist_proxy(return_5m: float, return_15m: float, return_1h: float) -> float:
    return (return_5m * 0.50) + (return_15m * 0.30) + (return_1h * 0.20)


def bollinger_position_proxy(return_15m: float, natr_5m: float, natr_1h: float) -> float:
    vol = max((abs(natr_5m) + abs(natr_1h)) / 2.0, 0.01)
    raw = 0.5 + (return_15m / (vol * 4.0))
    return max(0.0, min(1.0, raw))


def signal_tier(score: int) -> str:
    if score >= 7:
        return "STRONG"
    if score >= 5:
        return "MODERATE"
    return "WEAK"


def _add(condition: bool, points: int, reason: str, reasons: List[str]) -> int:
    if condition:
        reasons.append(reason)
        return points
    return 0


def _block(condition: bool, reason: str, blockers: List[str]) -> None:
    if condition:
        blockers.append(reason)


def score_trend_bull_long(edge: dict, market: dict, regime: dict) -> dict:
    symbol = edge["symbol"]
    fs = _feature_summary(market, symbol)
    sm = _symbol_regime_metrics(regime, symbol)
    resolved_regime = str(regime.get("resolved_regime", "UNKNOWN"))

    r1m = _f(fs.get("return_1m_window_percent"))
    r5m = _f(fs.get("return_5m_window_percent"))
    r15m = _f(fs.get("return_15m_window_percent"))
    r1h = _f(fs.get("return_1h_window_percent"))
    natr_5m = _f(fs.get("natr_5m_percent"))
    natr_1h = _f(fs.get("natr_1h_percent"))
    spread_bps = _f(fs.get("spread_bps"), 999.0)
    book_imbalance = _f(fs.get("book_imbalance"), 0.5)
    taker_buy_ratio = _f(fs.get("taker_buy_ratio"), 0.5)
    rs_btc = _f(sm.get("relative_strength_vs_btc_24h"), 0.0)

    rsi_proxy = rsi_from_returns(r1m, r5m, r15m)
    macd_proxy = macd_hist_proxy(r5m, r15m, r1h)
    bb_proxy = bollinger_position_proxy(r15m, natr_5m, natr_1h)

    reasons: List[str] = []
    blockers: List[str] = []
    score = 0
    score += _add(resolved_regime in BULL_REGIMES, 2, "REGIME_SUPPORTS_TREND_LONG", reasons)
    score += _add(45.0 <= rsi_proxy <= 75.0, 1, "RSI_PROXY_HEALTHY_NOT_OVERBOUGHT", reasons)
    score += _add(macd_proxy > 0.0, 2, "MACD_PROXY_POSITIVE", reasons)
    score += _add(bb_proxy >= 0.45, 1, "BOLLINGER_POSITION_ABOVE_MID_PROXY", reasons)
    score += _add(book_imbalance > 0.55, 2, "BOOK_IMBALANCE_SUPPORTS_LONG", reasons)
    score += _add(taker_buy_ratio > 0.55, 1, "TAKER_BUY_PRESSURE_SUPPORTS_LONG", reasons)
    score += _add(r1h > 0.0 and r15m > 0.0, 1, "MTF_RETURN_SUPPORTS_LONG", reasons)
    score += _add(rs_btc >= 0.60, 1, "RELATIVE_STRENGTH_ACCEPTABLE_VS_BTC", reasons)
    score += _add(spread_bps <= 2.0, 1, "SPREAD_ACCEPTABLE", reasons)

    _block(resolved_regime not in BULL_REGIMES, "REGIME_NOT_BULL_FOR_TREND_LONG", blockers)
    _block(taker_buy_ratio < 0.45, "TAKER_PRESSURE_AGAINST_LONG", blockers)
    _block(book_imbalance < 0.45, "BOOK_FAVORS_SELL", blockers)
    _block(r5m < -0.50 and r1m < 0.0, "SHORT_TERM_PULLBACK_STILL_FALLING", blockers)
    _block(spread_bps > 5.0, "SPREAD_TOO_HIGH", blockers)

    return {
        "signal_score": min(score, 10),
        "signal_tier": signal_tier(min(score, 10)),
        "signal_reason_codes": reasons,
        "signal_blocker_codes": blockers,
        "indicator_snapshot": {
            "rsi_proxy": round(rsi_proxy, 6),
            "macd_hist_proxy": round(macd_proxy, 6),
            "bollinger_position_proxy": round(bb_proxy, 6),
            "return_1m_window_percent": r1m,
            "return_5m_window_percent": r5m,
            "return_15m_window_percent": r15m,
            "return_1h_window_percent": r1h,
            "natr_5m_percent": natr_5m,
            "natr_1h_percent": natr_1h,
            "book_imbalance": book_imbalance,
            "taker_buy_ratio": taker_buy_ratio,
            "spread_bps": spread_bps,
            "relative_strength_vs_btc_24h": rs_btc,
        },
    }


def score_volatility_pullback(edge: dict, market: dict, regime: dict) -> dict:
    symbol = edge["symbol"]
    fs = _feature_summary(market, symbol)
    sm = _symbol_regime_metrics(regime, symbol)
    resolved_regime = str(regime.get("resolved_regime", "UNKNOWN"))

    r1m = _f(fs.get("return_1m_window_percent"))
    r5m = _f(fs.get("return_5m_window_percent"))
    r15m = _f(fs.get("return_15m_window_percent"))
    r1h = _f(fs.get("return_1h_window_percent"))
    natr_5m = _f(fs.get("natr_5m_percent"))
    natr_1h = _f(fs.get("natr_1h_percent"))
    spread_bps = _f(fs.get("spread_bps"), 999.0)
    book_imbalance = _f(fs.get("book_imbalance"), 0.5)
    taker_buy_ratio = _f(fs.get("taker_buy_ratio"), 0.5)
    rs_btc = _f(sm.get("relative_strength_vs_btc_24h"), 0.0)

    rsi_proxy = rsi_from_returns(r1m, r5m, r15m)
    macd_proxy = macd_hist_proxy(r5m, r15m, r1h)
    bb_proxy = bollinger_position_proxy(r15m, natr_5m, natr_1h)
    pullback_then_recovery = r1h > 0.0 and r15m > 0.0 and r5m < 0.0 and r1m > 0.0

    reasons: List[str] = []
    blockers: List[str] = []
    score = 0
    score += _add(resolved_regime in BULL_REGIMES or resolved_regime == "HIGH_VOLATILITY", 2, "REGIME_SUPPORTS_VOLATILITY_PULLBACK", reasons)
    score += _add(pullback_then_recovery, 3, "PULLBACK_RECOVERY_STRUCTURE_PRESENT", reasons)
    score += _add(40.0 <= rsi_proxy <= 72.0, 1, "RSI_PROXY_PULLBACK_HEALTHY", reasons)
    score += _add(macd_proxy > 0.0, 1, "MACD_PROXY_POSITIVE_AFTER_PULLBACK", reasons)
    score += _add(book_imbalance > 0.45, 1, "BOOK_NOT_AGAINST_LONG", reasons)
    score += _add(taker_buy_ratio > 0.55, 1, "TAKER_BUY_PRESSURE_SUPPORTS_PULLBACK", reasons)
    score += _add(rs_btc >= 0.70, 1, "RELATIVE_STRENGTH_SOLID_VS_BTC", reasons)
    score += _add(spread_bps <= 3.0, 1, "SPREAD_ACCEPTABLE_FOR_PULLBACK", reasons)

    _block(resolved_regime == "SIDEWAYS", "SIDEWAYS_NOT_ENOUGH_FOR_VOLATILITY_PULLBACK", blockers)
    _block(book_imbalance < 0.35, "BOOK_STRONGLY_FAVORS_SELL", blockers)
    _block(taker_buy_ratio < 0.45, "TAKER_PRESSURE_AGAINST_PULLBACK_LONG", blockers)
    _block(not pullback_then_recovery, "PULLBACK_RECOVERY_NOT_CONFIRMED", blockers)
    _block(spread_bps > 5.0, "SPREAD_TOO_HIGH", blockers)

    return {
        "signal_score": min(score, 10),
        "signal_tier": signal_tier(min(score, 10)),
        "signal_reason_codes": reasons,
        "signal_blocker_codes": blockers,
        "indicator_snapshot": {
            "rsi_proxy": round(rsi_proxy, 6),
            "macd_hist_proxy": round(macd_proxy, 6),
            "bollinger_position_proxy": round(bb_proxy, 6),
            "pullback_then_recovery": pullback_then_recovery,
            "return_1m_window_percent": r1m,
            "return_5m_window_percent": r5m,
            "return_15m_window_percent": r15m,
            "return_1h_window_percent": r1h,
            "natr_5m_percent": natr_5m,
            "natr_1h_percent": natr_1h,
            "book_imbalance": book_imbalance,
            "taker_buy_ratio": taker_buy_ratio,
            "spread_bps": spread_bps,
            "relative_strength_vs_btc_24h": rs_btc,
        },
    }


def score_funding_short(edge: dict, market: dict, regime: dict) -> dict:
    symbol = edge["symbol"]
    fs = _feature_summary(market, symbol)
    sm = _symbol_regime_metrics(regime, symbol)
    resolved_regime = str(regime.get("resolved_regime", "UNKNOWN"))

    r1m = _f(fs.get("return_1m_window_percent"))
    r5m = _f(fs.get("return_5m_window_percent"))
    r15m = _f(fs.get("return_15m_window_percent"))
    r1h = _f(fs.get("return_1h_window_percent"))
    natr_5m = _f(fs.get("natr_5m_percent"))
    natr_1h = _f(fs.get("natr_1h_percent"))
    spread_bps = _f(fs.get("spread_bps"), 999.0)
    book_imbalance = _f(fs.get("book_imbalance"), 0.5)
    taker_buy_ratio = _f(fs.get("taker_buy_ratio"), 0.5)
    rs_btc = _f(sm.get("relative_strength_vs_btc_24h"), 0.0)

    rsi_proxy = rsi_from_returns(r1m, r5m, r15m)
    macd_proxy = macd_hist_proxy(r5m, r15m, r1h)
    short_pressure = (book_imbalance < 0.45) or (taker_buy_ratio < 0.45) or (r5m < 0 and r1m < 0)

    reasons: List[str] = []
    blockers: List[str] = []
    score = 0
    score += _add(resolved_regime == "SIDEWAYS", 3, "SIDEWAYS_SUPPORTS_FUNDING_SHORT_REFERENCE_EDGE", reasons)
    score += _add(resolved_regime in BEAR_REGIMES, 2, "BEAR_REGIME_SUPPORTS_SHORT", reasons)
    score += _add(resolved_regime not in BULL_REGIMES, 1, "NOT_BULL_FOR_SHORT", reasons)
    score += _add(short_pressure, 2, "SHORT_PRESSURE_PRESENT", reasons)
    score += _add(rsi_proxy <= 55.0, 1, "RSI_PROXY_NOT_OVERBULLISH", reasons)
    score += _add(macd_proxy < 0.0, 1, "MACD_PROXY_NEGATIVE", reasons)
    score += _add(spread_bps <= 2.0, 1, "SPREAD_ACCEPTABLE_FOR_SHORT", reasons)
    score += _add(rs_btc < 1.25, 1, "ETH_NOT_OVERLY_STRONG_VS_BTC", reasons)

    _block(resolved_regime in BULL_REGIMES, "FUNDING_SHORT_BLOCKED_IN_BULL_REGIME", blockers)
    _block(book_imbalance > 0.60, "BOOK_FAVORS_BUY_AGAINST_SHORT", blockers)
    _block(taker_buy_ratio > 0.60, "TAKER_BUY_PRESSURE_AGAINST_SHORT", blockers)
    _block(r1h > 3.0 and r15m > 1.0, "ETH_STRONG_UPTREND_AGAINST_SHORT", blockers)
    _block(spread_bps > 5.0, "SPREAD_TOO_HIGH", blockers)

    return {
        "signal_score": min(score, 10),
        "signal_tier": signal_tier(min(score, 10)),
        "signal_reason_codes": reasons,
        "signal_blocker_codes": blockers,
        "indicator_snapshot": {
            "rsi_proxy": round(rsi_proxy, 6),
            "macd_hist_proxy": round(macd_proxy, 6),
            "short_pressure": short_pressure,
            "return_1m_window_percent": r1m,
            "return_5m_window_percent": r5m,
            "return_15m_window_percent": r15m,
            "return_1h_window_percent": r1h,
            "natr_5m_percent": natr_5m,
            "natr_1h_percent": natr_1h,
            "book_imbalance": book_imbalance,
            "taker_buy_ratio": taker_buy_ratio,
            "spread_bps": spread_bps,
            "relative_strength_vs_btc_24h": rs_btc,
        },
    }


def score_edge(edge: dict, market: dict, regime: dict) -> dict:
    if edge["edge_type"] == "TREND_BULL_LONG":
        scored = score_trend_bull_long(edge, market, regime)
    elif edge["edge_type"] == "VOLATILITY_PULLBACK":
        scored = score_volatility_pullback(edge, market, regime)
    elif edge["edge_type"] == "FUNDING_SHORT":
        scored = score_funding_short(edge, market, regime)
    else:
        scored = {
            "signal_score": 0,
            "signal_tier": "WEAK",
            "signal_reason_codes": [],
            "signal_blocker_codes": ["UNKNOWN_EDGE_TYPE"],
            "indicator_snapshot": {},
        }
    out = dict(edge)
    out.update(scored)
    out["signal_generation_only"] = True
    out["entry_approved"] = False
    out["paper_position_created"] = False
    out["paper_order_request_created"] = False
    out["real_order_submitted"] = False
    return out


def build_signal_scores() -> Dict[str, object]:
    market = _read_json(MARKET_SNAPSHOT_PATH)
    regime = _read_json(REGIME_SNAPSHOT_PATH)

    blockers = []
    if not market:
        blockers.append("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING")
    if not market.get("r60_1_passed"):
        blockers.append("SOURCE_R60_1_NOT_PASSED")
    if not regime:
        blockers.append("SOURCE_R60_2_REGIME_SNAPSHOT_MISSING")
    if not regime.get("r60_2_passed"):
        blockers.append("SOURCE_R60_2_NOT_PASSED")

    edge_scores = [score_edge(edge, market, regime) for edge in EDGE_CATALOG_R60] if not blockers else []
    strong_count = sum(1 for e in edge_scores if e.get("signal_tier") == "STRONG")
    moderate_count = sum(1 for e in edge_scores if e.get("signal_tier") == "MODERATE")
    weak_count = sum(1 for e in edge_scores if e.get("signal_tier") == "WEAK")

    top_edge = None
    if edge_scores:
        top_edge = sorted(edge_scores, key=lambda x: (x.get("signal_score", 0), -len(x.get("signal_blocker_codes", []))), reverse=True)[0]

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_1_market_snapshot_loaded": bool(market),
        "source_r60_1_passed": bool(market.get("r60_1_passed")),
        "source_r60_2_regime_snapshot_loaded": bool(regime),
        "source_r60_2_passed": bool(regime.get("r60_2_passed")),
        "resolved_regime": regime.get("resolved_regime", "UNKNOWN"),
        "regime_confidence": regime.get("regime_confidence"),
        "signal_generator_status": "SIGNAL_GENERATOR_V2_EDGE_SIGNAL_SCORING_COMPLETED",
        "signal_generator_decision": "SIGNAL_GENERATOR_V2_READY_FOR_R60_4_ENTRY_QUALITY_GATE_NO_RUNTIME",
        "edge_signal_count": len(edge_scores),
        "strong_signal_count": strong_count,
        "moderate_signal_count": moderate_count,
        "weak_signal_count": weak_count,
        "top_edge": top_edge,
        "edge_scores": edge_scores,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "signal_generation_only": True,
        "entry_gate_executed": False,
        "portfolio_risk_executed": False,
        "position_manager_executed": False,
        "next_step_allowed": "r60.4_ENTRY_QUALITY_GATE_V2_NO_RUNTIME",
        "blocker_summary": blockers,
        "r60_3_passed": len(blockers) == 0 and len(edge_scores) == len(EDGE_CATALOG_R60),
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(SIGNAL_SCORES_JSON_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.3 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "SIGNAL_LAYER_ONLY_NO_RUNTIME",
        "signal_scores_path": str(SIGNAL_SCORES_JSON_PATH),
        "signal_scores_csv_path": str(SIGNAL_SCORES_CSV_PATH),
        "source_regime_snapshot_path": str(REGIME_SNAPSHOT_PATH),
        "source_market_snapshot_path": str(MARKET_SNAPSHOT_PATH),
        "next_implementation_step": "r60.4 Entry Quality Gate v2 / Institutional Entry Approval",
        "resolved_regime": payload.get("resolved_regime"),
        "edge_signal_count": payload.get("edge_signal_count"),
        "strong_signal_count": payload.get("strong_signal_count"),
        "r60_3_passed": payload.get("r60_3_passed"),
        **governance_locks(),
    })

    fields = [
        "timestamp_utc", "edge_id", "edge_name", "edge_type", "symbol", "direction",
        "resolved_regime", "regime_confidence", "signal_score", "signal_tier",
        "signal_reason_codes", "signal_blocker_codes",
        "rsi_proxy", "macd_hist_proxy", "bollinger_position_proxy",
        "return_1m_window_percent", "return_5m_window_percent", "return_15m_window_percent", "return_1h_window_percent",
        "natr_5m_percent", "natr_1h_percent", "book_imbalance", "taker_buy_ratio",
        "spread_bps", "relative_strength_vs_btc_24h",
    ]
    with SIGNAL_SCORES_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("edge_scores", []):
            ind = row.get("indicator_snapshot", {})
            writer.writerow({
                "timestamp_utc": payload.get("timestamp_utc"),
                "edge_id": row.get("edge_id"),
                "edge_name": row.get("edge_name"),
                "edge_type": row.get("edge_type"),
                "symbol": row.get("symbol"),
                "direction": row.get("direction"),
                "resolved_regime": payload.get("resolved_regime"),
                "regime_confidence": payload.get("regime_confidence"),
                "signal_score": row.get("signal_score"),
                "signal_tier": row.get("signal_tier"),
                "signal_reason_codes": "|".join(row.get("signal_reason_codes", [])),
                "signal_blocker_codes": "|".join(row.get("signal_blocker_codes", [])),
                "rsi_proxy": ind.get("rsi_proxy"),
                "macd_hist_proxy": ind.get("macd_hist_proxy"),
                "bollinger_position_proxy": ind.get("bollinger_position_proxy"),
                "return_1m_window_percent": ind.get("return_1m_window_percent"),
                "return_5m_window_percent": ind.get("return_5m_window_percent"),
                "return_15m_window_percent": ind.get("return_15m_window_percent"),
                "return_1h_window_percent": ind.get("return_1h_window_percent"),
                "natr_5m_percent": ind.get("natr_5m_percent"),
                "natr_1h_percent": ind.get("natr_1h_percent"),
                "book_imbalance": ind.get("book_imbalance"),
                "taker_buy_ratio": ind.get("taker_buy_ratio"),
                "spread_bps": ind.get("spread_bps"),
                "relative_strength_vs_btc_24h": ind.get("relative_strength_vs_btc_24h"),
            })

    hist_exists = SIGNAL_HISTORY_CSV_PATH.exists()
    with SIGNAL_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields_hist = ["timestamp_utc", "resolved_regime", "edge_signal_count", "strong_signal_count", "moderate_signal_count", "weak_signal_count", "top_symbol", "top_edge_type", "top_signal_score", "r60_3_passed"]
        writer = csv.DictWriter(f, fieldnames=fields_hist)
        if not hist_exists:
            writer.writeheader()
        top = payload.get("top_edge") or {}
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "edge_signal_count": payload.get("edge_signal_count"),
            "strong_signal_count": payload.get("strong_signal_count"),
            "moderate_signal_count": payload.get("moderate_signal_count"),
            "weak_signal_count": payload.get("weak_signal_count"),
            "top_symbol": top.get("symbol"),
            "top_edge_type": top.get("edge_type"),
            "top_signal_score": top.get("signal_score"),
            "r60_3_passed": payload.get("r60_3_passed"),
        })


def run_signal_generator(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_signal_scores()
    write_outputs(payload)
    if progress:
        print(f"r60.3 resolved_regime={payload['resolved_regime']} edge_signal_count={payload['edge_signal_count']} strong={payload['strong_signal_count']} moderate={payload['moderate_signal_count']} weak={payload['weak_signal_count']}")
        for row in payload.get("edge_scores", []):
            print(f"r60.3 {row['symbol']} {row['edge_type']} score={row['signal_score']} tier={row['signal_tier']} blockers={row['signal_blocker_codes']}", flush=True)
        print(f"r60.3 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_signal_generator(overwrite=args.overwrite, progress=args.progress)
    for key in [
        "signal_generator_status",
        "signal_generator_decision",
        "version",
        "source_r60_1_market_snapshot_loaded",
        "source_r60_1_passed",
        "source_r60_2_regime_snapshot_loaded",
        "source_r60_2_passed",
        "resolved_regime",
        "regime_confidence",
        "edge_signal_count",
        "strong_signal_count",
        "moderate_signal_count",
        "weak_signal_count",
        "dashboard_compatible",
        "dashboard_rebuild_required",
        "signal_generation_only",
        "entry_gate_executed",
        "portfolio_risk_executed",
        "position_manager_executed",
        "runner_execution_started",
        "paper_runtime_started",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "network_used",
        "r60_3_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_3_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
