
from __future__ import annotations

"""
r60.1 — Market Data Engine v2 / Multi-Timeframe Public Snapshot

Public Data Only / No Runtime / No Orders

Purpose:
- Build the first data layer for the clean r60 Institutional Runner v2.
- Collect multi-timeframe public market snapshots.
- Collect public bookTicker / depth / recent trades / 24hr ticker.
- Compute spread, depth, book imbalance, taker pressure, ATR/NATR, return, freshness.
- Write r60.1 artifacts under memory/institutional_runner_v2.
- Do NOT start a runner.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.
"""

import argparse
import csv
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Tuple
from urllib.parse import urlencode
from urllib.request import urlopen

VERSION = "0.45.7.60-r60.1"
STEP_NAME = "Market Data Engine v2 / Multi-Timeframe Public Snapshot"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_0_CONTRACT_PATH = R60_ROOT / "r60_0_institutional_runner_v2_contract.json"
SNAPSHOT_LATEST_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
SYMBOL_FEATURES_CSV_PATH = R60_ROOT / "r60_1_symbol_features_latest.csv"
FETCH_AUDIT_CSV_PATH = R60_ROOT / "r60_1_market_snapshot_audit.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_1_source_of_truth.json"

DEFAULT_SYMBOLS = ["BTCUSDT", "BNBUSDT", "ETHUSDT", "SOLUSDT"]
DEFAULT_TIMEFRAMES = {
    "1m": 60,
    "5m": 60,
    "15m": 48,
    "1h": 48,
    "4h": 30,
    "1d": 14,
}
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

PUBLIC_ROUTE_DEFINITIONS = {
    "klines": "/api/v3/klines",
    "ticker_24hr": "/api/v3/ticker/24hr",
    "book_ticker": "/api/v3/ticker/bookTicker",
    "depth": "/api/v3/depth",
    "recent_trades": "/api/v3/trades",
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


def _safe_float(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _safe_int(value, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(value))
    except Exception:
        return default


def _public_get(route: str, params: Dict[str, object], timeout: int = 15):
    url = BINANCE_PUBLIC_BASE_URL + route
    if params:
        url += "?" + urlencode(params)
    with urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_klines(symbol: str, interval: str, limit: int) -> list:
    return _public_get(PUBLIC_ROUTE_DEFINITIONS["klines"], {"symbol": symbol, "interval": interval, "limit": limit})


def fetch_24hr(symbol: str) -> dict:
    return _public_get(PUBLIC_ROUTE_DEFINITIONS["ticker_24hr"], {"symbol": symbol})


def fetch_book_ticker(symbol: str) -> dict:
    return _public_get(PUBLIC_ROUTE_DEFINITIONS["book_ticker"], {"symbol": symbol})


def fetch_depth(symbol: str, limit: int = 20) -> dict:
    return _public_get(PUBLIC_ROUTE_DEFINITIONS["depth"], {"symbol": symbol, "limit": limit})


def fetch_recent_trades(symbol: str, limit: int = 100) -> list:
    return _public_get(PUBLIC_ROUTE_DEFINITIONS["recent_trades"], {"symbol": symbol, "limit": limit})


def parse_klines(raw_klines: list) -> List[Dict[str, float]]:
    out = []
    for row in raw_klines or []:
        if len(row) < 7:
            continue
        out.append({
            "open_time_ms": _safe_int(row[0]),
            "open": _safe_float(row[1]),
            "high": _safe_float(row[2]),
            "low": _safe_float(row[3]),
            "close": _safe_float(row[4]),
            "volume": _safe_float(row[5]),
            "close_time_ms": _safe_int(row[6]),
            "quote_asset_volume": _safe_float(row[7]) if len(row) > 7 else 0.0,
            "trade_count": _safe_int(row[8]) if len(row) > 8 else 0,
            "taker_buy_base_volume": _safe_float(row[9]) if len(row) > 9 else 0.0,
            "taker_buy_quote_volume": _safe_float(row[10]) if len(row) > 10 else 0.0,
        })
    return out


def average_true_range(candles: List[Dict[str, float]], period: int = 14) -> float:
    if len(candles) < 2:
        return 0.0
    trs = []
    prev_close = candles[0]["close"]
    for c in candles[1:]:
        high = c["high"]
        low = c["low"]
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        trs.append(tr)
        prev_close = c["close"]
    if not trs:
        return 0.0
    tail = trs[-period:] if len(trs) >= period else trs
    return sum(tail) / len(tail)


def percent_return(candles: List[Dict[str, float]]) -> float:
    if len(candles) < 2:
        return 0.0
    first = candles[0]["close"]
    last = candles[-1]["close"]
    if first <= 0:
        return 0.0
    return ((last - first) / first) * 100.0


def realized_volatility_percent(candles: List[Dict[str, float]]) -> float:
    if len(candles) < 3:
        return 0.0
    returns = []
    for prev, cur in zip(candles[:-1], candles[1:]):
        if prev["close"] > 0 and cur["close"] > 0:
            returns.append(math.log(cur["close"] / prev["close"]))
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    var = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
    return (var ** 0.5) * 100.0


def kline_features(raw_klines: list) -> Dict[str, object]:
    candles = parse_klines(raw_klines)
    if not candles:
        return {
            "valid": False,
            "candle_count": 0,
            "last_close": None,
            "return_percent": None,
            "atr": None,
            "natr_percent": None,
            "realized_volatility_percent": None,
            "last_close_time_ms": None,
            "freshness_lag_seconds": None,
        }
    last_close = candles[-1]["close"]
    atr = average_true_range(candles, 14)
    now_ms = int(time.time() * 1000)
    last_close_time_ms = candles[-1]["close_time_ms"]
    freshness_lag_seconds = max(0.0, (now_ms - last_close_time_ms) / 1000.0)
    return {
        "valid": True,
        "candle_count": len(candles),
        "last_close": last_close,
        "return_percent": round(percent_return(candles), 8),
        "atr": round(atr, 12),
        "natr_percent": round((atr / last_close) * 100.0, 8) if last_close > 0 else 0.0,
        "realized_volatility_percent": round(realized_volatility_percent(candles), 8),
        "last_close_time_ms": last_close_time_ms,
        "freshness_lag_seconds": round(freshness_lag_seconds, 3),
        "last_quote_asset_volume": candles[-1].get("quote_asset_volume", 0.0),
        "last_trade_count": candles[-1].get("trade_count", 0),
    }


def book_features(book_ticker: dict, depth: dict) -> Dict[str, object]:
    bid = _safe_float(book_ticker.get("bidPrice"))
    ask = _safe_float(book_ticker.get("askPrice"))
    bid_qty = _safe_float(book_ticker.get("bidQty"))
    ask_qty = _safe_float(book_ticker.get("askQty"))
    mid = (bid + ask) / 2.0 if bid > 0 and ask > 0 else 0.0
    spread_bps = ((ask - bid) / mid) * 10000.0 if mid > 0 and ask >= bid else None

    bids = depth.get("bids", []) if isinstance(depth, dict) else []
    asks = depth.get("asks", []) if isinstance(depth, dict) else []
    bid_depth_usd_top5 = 0.0
    ask_depth_usd_top5 = 0.0
    for price, qty, *_ in bids[:5]:
        bid_depth_usd_top5 += _safe_float(price) * _safe_float(qty)
    for price, qty, *_ in asks[:5]:
        ask_depth_usd_top5 += _safe_float(price) * _safe_float(qty)
    denom = bid_depth_usd_top5 + ask_depth_usd_top5
    book_imbalance = (bid_depth_usd_top5 / denom) if denom > 0 else None

    return {
        "best_bid": bid,
        "best_ask": ask,
        "mid_price": mid,
        "bid_qty": bid_qty,
        "ask_qty": ask_qty,
        "spread_bps": None if spread_bps is None else round(spread_bps, 8),
        "bid_depth_usd_top5": round(bid_depth_usd_top5, 4),
        "ask_depth_usd_top5": round(ask_depth_usd_top5, 4),
        "book_imbalance": None if book_imbalance is None else round(book_imbalance, 8),
        "depth_bid_levels": len(bids),
        "depth_ask_levels": len(asks),
    }


def trade_features(trades: list) -> Dict[str, object]:
    buy_volume = 0.0
    sell_volume = 0.0
    buy_quote_volume = 0.0
    sell_quote_volume = 0.0
    for t in trades or []:
        qty = _safe_float(t.get("qty"))
        price = _safe_float(t.get("price"))
        # Binance public recent trades: isBuyerMaker=True means buyer is maker, so taker was seller.
        if bool(t.get("isBuyerMaker")):
            sell_volume += qty
            sell_quote_volume += qty * price
        else:
            buy_volume += qty
            buy_quote_volume += qty * price
    total = buy_volume + sell_volume
    quote_total = buy_quote_volume + sell_quote_volume
    return {
        "recent_trade_count": len(trades or []),
        "taker_buy_base_volume": round(buy_volume, 12),
        "taker_sell_base_volume": round(sell_volume, 12),
        "taker_buy_quote_volume": round(buy_quote_volume, 4),
        "taker_sell_quote_volume": round(sell_quote_volume, 4),
        "taker_buy_ratio": round(buy_volume / total, 8) if total > 0 else None,
        "taker_buy_quote_ratio": round(buy_quote_volume / quote_total, 8) if quote_total > 0 else None,
    }


def ticker_features(ticker_24hr: dict) -> Dict[str, object]:
    return {
        "last_price": _safe_float(ticker_24hr.get("lastPrice")),
        "price_change_percent_24h": _safe_float(ticker_24hr.get("priceChangePercent")),
        "high_price_24h": _safe_float(ticker_24hr.get("highPrice")),
        "low_price_24h": _safe_float(ticker_24hr.get("lowPrice")),
        "quote_volume_24h": _safe_float(ticker_24hr.get("quoteVolume")),
        "trade_count_24h": _safe_int(ticker_24hr.get("count")),
    }


def empty_symbol_snapshot(symbol: str, reason: str) -> Dict[str, object]:
    return {
        "symbol": symbol,
        "snapshot_status": "FAILED",
        "failure_reason": reason,
        "timeframes": {},
        "ticker_24hr": {},
        "book": {},
        "trades": {},
        "feature_summary": {},
    }


def build_symbol_snapshot(symbol: str, allow_public_network: bool, timeframes: Dict[str, int]) -> Tuple[Dict[str, object], List[Dict[str, object]]]:
    audit_rows: List[Dict[str, object]] = []
    if not allow_public_network:
        return empty_symbol_snapshot(symbol, "PUBLIC_NETWORK_NOT_ALLOWED"), audit_rows

    symbol_snapshot: Dict[str, object] = {
        "symbol": symbol,
        "snapshot_status": "PARTIAL",
        "failure_reason": None,
        "timeframes": {},
        "ticker_24hr": {},
        "book": {},
        "trades": {},
        "feature_summary": {},
    }

    route_success = 0
    route_failure = 0

    for interval, limit in timeframes.items():
        route = f"klines_{interval}"
        try:
            raw = fetch_klines(symbol, interval, limit)
            features = kline_features(raw)
            symbol_snapshot["timeframes"][interval] = features
            route_success += 1 if features.get("valid") else 0
            route_failure += 0 if features.get("valid") else 1
            audit_rows.append({"symbol": symbol, "route": route, "success": bool(features.get("valid")), "record_count": features.get("candle_count", 0), "failure": "" if features.get("valid") else "INVALID_KLINES"})
        except Exception as exc:
            route_failure += 1
            symbol_snapshot["timeframes"][interval] = {"valid": False, "failure": str(exc)}
            audit_rows.append({"symbol": symbol, "route": route, "success": False, "record_count": 0, "failure": str(exc)})

    try:
        ticker = fetch_24hr(symbol)
        symbol_snapshot["ticker_24hr"] = ticker_features(ticker)
        route_success += 1
        audit_rows.append({"symbol": symbol, "route": "ticker_24hr", "success": True, "record_count": 1, "failure": ""})
    except Exception as exc:
        route_failure += 1
        audit_rows.append({"symbol": symbol, "route": "ticker_24hr", "success": False, "record_count": 0, "failure": str(exc)})

    try:
        book_ticker = fetch_book_ticker(symbol)
        depth = fetch_depth(symbol, limit=20)
        symbol_snapshot["book"] = book_features(book_ticker, depth)
        route_success += 2
        audit_rows.append({"symbol": symbol, "route": "book_ticker", "success": True, "record_count": 1, "failure": ""})
        audit_rows.append({"symbol": symbol, "route": "depth_20", "success": True, "record_count": len(depth.get("bids", [])) + len(depth.get("asks", [])), "failure": ""})
    except Exception as exc:
        route_failure += 1
        audit_rows.append({"symbol": symbol, "route": "book_depth", "success": False, "record_count": 0, "failure": str(exc)})

    try:
        trades = fetch_recent_trades(symbol, limit=100)
        symbol_snapshot["trades"] = trade_features(trades)
        route_success += 1
        audit_rows.append({"symbol": symbol, "route": "recent_trades_100", "success": True, "record_count": len(trades), "failure": ""})
    except Exception as exc:
        route_failure += 1
        audit_rows.append({"symbol": symbol, "route": "recent_trades_100", "success": False, "record_count": 0, "failure": str(exc)})

    tf = symbol_snapshot["timeframes"]
    ticker = symbol_snapshot.get("ticker_24hr", {})
    book = symbol_snapshot.get("book", {})
    trades = symbol_snapshot.get("trades", {})
    valid_timeframe_count = sum(1 for x in tf.values() if x.get("valid"))

    symbol_snapshot["feature_summary"] = {
        "valid_timeframe_count": valid_timeframe_count,
        "required_timeframe_count": len(timeframes),
        "all_timeframes_valid": valid_timeframe_count == len(timeframes),
        "last_price": ticker.get("last_price") or (tf.get("1m", {}) or {}).get("last_close"),
        "price_change_percent_24h": ticker.get("price_change_percent_24h"),
        "quote_volume_24h": ticker.get("quote_volume_24h"),
        "spread_bps": book.get("spread_bps"),
        "book_imbalance": book.get("book_imbalance"),
        "bid_depth_usd_top5": book.get("bid_depth_usd_top5"),
        "ask_depth_usd_top5": book.get("ask_depth_usd_top5"),
        "taker_buy_ratio": trades.get("taker_buy_ratio"),
        "taker_buy_quote_ratio": trades.get("taker_buy_quote_ratio"),
        "atr_1m": (tf.get("1m", {}) or {}).get("atr"),
        "natr_1m_percent": (tf.get("1m", {}) or {}).get("natr_percent"),
        "atr_5m": (tf.get("5m", {}) or {}).get("atr"),
        "natr_5m_percent": (tf.get("5m", {}) or {}).get("natr_percent"),
        "natr_1h_percent": (tf.get("1h", {}) or {}).get("natr_percent"),
        "return_1m_window_percent": (tf.get("1m", {}) or {}).get("return_percent"),
        "return_5m_window_percent": (tf.get("5m", {}) or {}).get("return_percent"),
        "return_15m_window_percent": (tf.get("15m", {}) or {}).get("return_percent"),
        "return_1h_window_percent": (tf.get("1h", {}) or {}).get("return_percent"),
        "max_freshness_lag_seconds": max([x.get("freshness_lag_seconds", 0.0) for x in tf.values() if isinstance(x, dict)] or [0.0]),
        "route_success_count": route_success,
        "route_failure_count": route_failure,
    }
    symbol_snapshot["snapshot_status"] = "OK" if route_failure == 0 and valid_timeframe_count == len(timeframes) else "PARTIAL"
    return symbol_snapshot, audit_rows


def build_market_snapshot(
    symbols: Iterable[str] = DEFAULT_SYMBOLS,
    timeframes: Dict[str, int] | None = None,
    allow_public_network: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    symbols = [s.upper().strip() for s in symbols if s and s.strip()]
    timeframes = timeframes or DEFAULT_TIMEFRAMES

    source_contract = _read_json(R60_0_CONTRACT_PATH)
    source_r60_0_passed = bool(source_contract.get("r60_0_passed"))
    all_audit_rows: List[Dict[str, object]] = []
    symbol_snapshots = {}

    for symbol in symbols:
        if progress:
            print(f"r60.1 fetching_public_snapshot symbol={symbol}", flush=True)
        snap, audit_rows = build_symbol_snapshot(symbol, allow_public_network, timeframes)
        symbol_snapshots[symbol] = snap
        all_audit_rows.extend(audit_rows)

    successful_symbol_count = sum(1 for s in symbol_snapshots.values() if s.get("snapshot_status") == "OK")
    partial_symbol_count = sum(1 for s in symbol_snapshots.values() if s.get("snapshot_status") == "PARTIAL")
    failed_symbol_count = sum(1 for s in symbol_snapshots.values() if s.get("snapshot_status") == "FAILED")
    successful_public_response_count = sum(1 for r in all_audit_rows if r.get("success"))
    fetch_failure_count = sum(1 for r in all_audit_rows if not r.get("success"))

    snapshot = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_0_contract_loaded": bool(source_contract),
        "source_r60_0_passed": source_r60_0_passed,
        "market_data_engine_status": "MARKET_DATA_ENGINE_V2_PUBLIC_SNAPSHOT_COMPLETED",
        "market_data_engine_decision": "MARKET_DATA_ENGINE_V2_READY_FOR_R60_2_REGIME_CLASSIFIER_REVIEW_NO_RUNTIME",
        "symbols": symbols,
        "symbol_count": len(symbols),
        "timeframes": timeframes,
        "timeframe_count": len(timeframes),
        "public_network_permission_recorded": bool(allow_public_network),
        "network_used": bool(allow_public_network),
        "provider": "binance",
        "public_route_definitions": PUBLIC_ROUTE_DEFINITIONS,
        "successful_symbol_count": successful_symbol_count,
        "partial_symbol_count": partial_symbol_count,
        "failed_symbol_count": failed_symbol_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "symbol_snapshots": symbol_snapshots,
        "audit_row_count": len(all_audit_rows),
        "artifact_paths": {
            "snapshot_latest": str(SNAPSHOT_LATEST_PATH),
            "symbol_features_csv": str(SYMBOL_FEATURES_CSV_PATH),
            "fetch_audit_csv": str(FETCH_AUDIT_CSV_PATH),
            "source_of_truth": str(SOURCE_OF_TRUTH_PATH),
        },
        "next_step_allowed": "r60.2_MULTI_TIMEFRAME_REGIME_CLASSIFIER_V2_REVIEW_ONLY",
        "r60_1_passed": bool(source_r60_0_passed and allow_public_network and failed_symbol_count == 0 and successful_public_response_count > 0),
        "blocker_summary": [],
        **governance_locks(),
    }

    if not source_r60_0_passed:
        snapshot["blocker_summary"].append("SOURCE_R60_0_CONTRACT_MISSING_OR_NOT_PASSED")
    if not allow_public_network:
        snapshot["blocker_summary"].append("PUBLIC_NETWORK_NOT_ALLOWED_FOR_MARKET_SNAPSHOT")
    if failed_symbol_count > 0:
        snapshot["blocker_summary"].append("ONE_OR_MORE_SYMBOL_SNAPSHOTS_FAILED")
    if successful_public_response_count == 0:
        snapshot["blocker_summary"].append("NO_SUCCESSFUL_PUBLIC_RESPONSES")
    snapshot["r60_1_passed"] = len(snapshot["blocker_summary"]) == 0
    return snapshot


def write_artifacts(snapshot: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(SNAPSHOT_LATEST_PATH, snapshot)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.1 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "MARKET_DATA_LAYER_ONLY_NO_RUNTIME",
        "market_snapshot_path": str(SNAPSHOT_LATEST_PATH),
        "next_implementation_step": "r60.2 Multi-Timeframe Regime Classifier v2",
        "r60_1_passed": snapshot.get("r60_1_passed"),
        **governance_locks(),
    })

    # Symbol features CSV
    feature_fields = [
        "symbol", "snapshot_status", "last_price", "price_change_percent_24h", "quote_volume_24h",
        "spread_bps", "book_imbalance", "bid_depth_usd_top5", "ask_depth_usd_top5",
        "taker_buy_ratio", "taker_buy_quote_ratio",
        "natr_1m_percent", "natr_5m_percent", "natr_1h_percent",
        "return_1m_window_percent", "return_5m_window_percent", "return_15m_window_percent", "return_1h_window_percent",
        "max_freshness_lag_seconds", "route_success_count", "route_failure_count",
    ]
    with SYMBOL_FEATURES_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=feature_fields)
        writer.writeheader()
        for symbol, snap in snapshot.get("symbol_snapshots", {}).items():
            fs = snap.get("feature_summary", {})
            row = {"symbol": symbol, "snapshot_status": snap.get("snapshot_status")}
            row.update({k: fs.get(k) for k in feature_fields if k not in row})
            writer.writerow(row)

    # Audit CSV reconstructed from nested snapshot indicators
    audit_fields = ["timestamp_utc", "symbol", "route", "success", "record_count", "failure"]
    with FETCH_AUDIT_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=audit_fields)
        writer.writeheader()
        ts = snapshot.get("timestamp_utc")
        for symbol, snap in snapshot.get("symbol_snapshots", {}).items():
            for interval, feat in snap.get("timeframes", {}).items():
                writer.writerow({
                    "timestamp_utc": ts,
                    "symbol": symbol,
                    "route": f"klines_{interval}",
                    "success": bool(feat.get("valid")),
                    "record_count": feat.get("candle_count", 0),
                    "failure": feat.get("failure", "" if feat.get("valid") else "INVALID_KLINES"),
                })
            fs = snap.get("feature_summary", {})
            writer.writerow({"timestamp_utc": ts, "symbol": symbol, "route": "feature_summary", "success": snap.get("snapshot_status") in {"OK", "PARTIAL"}, "record_count": fs.get("route_success_count", 0), "failure": snap.get("failure_reason") or ""})


def run_market_data_engine(
    allow_public_network: bool = False,
    overwrite: bool = False,
    progress: bool = False,
    symbols: List[str] | None = None,
) -> Dict[str, object]:
    snapshot = build_market_snapshot(
        symbols=symbols or DEFAULT_SYMBOLS,
        timeframes=DEFAULT_TIMEFRAMES,
        allow_public_network=allow_public_network,
        progress=progress,
    )
    write_artifacts(snapshot)
    return snapshot


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS), help="Comma-separated symbols")
    args = p.parse_args(argv)

    symbols = [x.strip().upper() for x in args.symbols.split(",") if x.strip()]
    snapshot = run_market_data_engine(
        allow_public_network=args.allow_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
        symbols=symbols,
    )

    for key in [
        "market_data_engine_status",
        "market_data_engine_decision",
        "version",
        "source_r60_0_contract_loaded",
        "source_r60_0_passed",
        "symbol_count",
        "timeframe_count",
        "public_network_permission_recorded",
        "network_used",
        "provider",
        "successful_symbol_count",
        "partial_symbol_count",
        "failed_symbol_count",
        "successful_public_response_count",
        "fetch_failure_count",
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
        "r60_1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={snapshot[key]}")
    return 0 if snapshot.get("r60_1_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
