
from __future__ import annotations

"""
r60.8-r1 — True RSI / Indicator Engine Hardening Patch

Public Data Artifacts Only / No Runtime / No Orders

Purpose:
- Replace rsi_proxy as a final hard blocker with true RSI(14) from public klines.
- Build true indicator artifacts for symbols in r60.4 entry gate.
- Re-review r60.4 entry blocks caused by RSI proxy.
- Do NOT start a runner.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.

Important:
- r60.1 original artifacts store feature summaries, not full close series.
- Therefore this patch can fetch public klines only when --allow-public-network is explicitly provided.
- The output is an artifact review only; it does not overwrite r60.4.
"""

import argparse
import csv
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import urlencode
from urllib.request import urlopen

VERSION = "0.45.7.60-r60.8-r1"
STEP_NAME = "True RSI / Indicator Engine Hardening Patch"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_1_MARKET_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
R60_4_ENTRY_GATE_PATH = R60_ROOT / "r60_4_entry_gate_latest.json"
R60_8_SMOKE_REVIEW_PATH = R60_ROOT / "r60_8_controlled_5_cycle_smoke_review_latest.json"

TRUE_INDICATOR_JSON_PATH = R60_ROOT / "r60_8_r1_true_indicator_snapshot_latest.json"
TRUE_INDICATOR_CSV_PATH = R60_ROOT / "r60_8_r1_true_indicator_snapshot_latest.csv"
ENTRY_REREVIEW_JSON_PATH = R60_ROOT / "r60_8_r1_entry_gate_true_rsi_review_latest.json"
ENTRY_REREVIEW_CSV_PATH = R60_ROOT / "r60_8_r1_entry_gate_true_rsi_review_latest.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_8_r1_source_of_truth.json"

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
TRUE_RSI_PERIOD = 14
DEFAULT_INTERVAL = "5m"
DEFAULT_LIMIT = 80

TREND_LONG_TRUE_RSI_HARD_BLOCK = 82.0
PULLBACK_TRUE_RSI_HARD_BLOCK = 85.0
SHORT_TRUE_RSI_MIN = 20.0
SHORT_TRUE_RSI_MAX = 60.0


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
        "position_opening_enabled": False,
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


def _public_get(route: str, params: Dict[str, object], timeout: int = 15):
    url = BINANCE_PUBLIC_BASE_URL + route
    if params:
        url += "?" + urlencode(params)
    with urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_public_klines(symbol: str, interval: str = DEFAULT_INTERVAL, limit: int = DEFAULT_LIMIT) -> list:
    return _public_get("/api/v3/klines", {"symbol": symbol, "interval": interval, "limit": limit})


def closes_from_klines(raw: list) -> List[float]:
    closes = []
    for row in raw or []:
        if len(row) >= 5:
            try:
                closes.append(float(row[4]))
            except Exception:
                pass
    return closes


def compute_rsi(closes: List[float], period: int = TRUE_RSI_PERIOD) -> float | None:
    if len(closes) < period + 1:
        return None
    gains = []
    losses = []
    for prev, cur in zip(closes[-period-1:-1], closes[-period:]):
        change = cur - prev
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0 and avg_gain == 0:
        return 50.0
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def ema(values: List[float], period: int) -> float | None:
    if len(values) < period:
        return None
    k = 2.0 / (period + 1.0)
    current = values[0]
    for v in values[1:]:
        current = v * k + current * (1.0 - k)
    return current


def compute_macd(closes: List[float]) -> Dict[str, float | None]:
    if len(closes) < 35:
        return {"macd_line": None, "macd_signal": None, "macd_hist": None}
    ema12_series = []
    ema26_series = []
    for i in range(26, len(closes) + 1):
        window = closes[:i]
        e12 = ema(window, 12)
        e26 = ema(window, 26)
        if e12 is not None and e26 is not None:
            ema12_series.append(e12)
            ema26_series.append(e26)
    macd_series = [a - b for a, b in zip(ema12_series, ema26_series)]
    if len(macd_series) < 9:
        return {"macd_line": None, "macd_signal": None, "macd_hist": None}
    signal = ema(macd_series, 9)
    macd_line = macd_series[-1]
    return {
        "macd_line": macd_line,
        "macd_signal": signal,
        "macd_hist": macd_line - signal if signal is not None else None,
    }


def compute_indicator_row(symbol: str, raw_klines: list, interval: str) -> Dict[str, object]:
    closes = closes_from_klines(raw_klines)
    true_rsi = compute_rsi(closes, TRUE_RSI_PERIOD)
    macd = compute_macd(closes)
    ema9 = ema(closes, 9)
    ema21 = ema(closes, 21)
    ema50 = ema(closes, 50)
    last_close = closes[-1] if closes else None
    return {
        "symbol": symbol,
        "interval": interval,
        "close_count": len(closes),
        "last_close": last_close,
        "true_rsi_14": None if true_rsi is None else round(true_rsi, 6),
        "ema_9": None if ema9 is None else round(ema9, 12),
        "ema_21": None if ema21 is None else round(ema21, 12),
        "ema_50": None if ema50 is None else round(ema50, 12),
        "ema_9_gt_21": bool(ema9 is not None and ema21 is not None and ema9 > ema21),
        "ema_21_gt_50": bool(ema21 is not None and ema50 is not None and ema21 > ema50),
        "macd_line": None if macd["macd_line"] is None else round(macd["macd_line"], 12),
        "macd_signal": None if macd["macd_signal"] is None else round(macd["macd_signal"], 12),
        "macd_hist": None if macd["macd_hist"] is None else round(macd["macd_hist"], 12),
        "indicator_ready": true_rsi is not None and ema21 is not None and macd["macd_hist"] is not None,
    }


def symbols_from_entry_gate(entry_gate: dict) -> List[str]:
    symbols = []
    for row in entry_gate.get("entry_gate_results", []):
        symbol = row.get("symbol")
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    return symbols


def build_true_indicators(allow_public_network: bool, interval: str, limit: int, progress: bool = False) -> Dict[str, object]:
    market = _read_json(R60_1_MARKET_SNAPSHOT_PATH)
    entry_gate = _read_json(R60_4_ENTRY_GATE_PATH)
    smoke = _read_json(R60_8_SMOKE_REVIEW_PATH)

    blockers: List[str] = []
    if not market:
        blockers.append("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING")
    if not market.get("r60_1_passed"):
        blockers.append("SOURCE_R60_1_NOT_PASSED")
    if not entry_gate:
        blockers.append("SOURCE_R60_4_ENTRY_GATE_MISSING")
    if not entry_gate.get("r60_4_passed"):
        blockers.append("SOURCE_R60_4_NOT_PASSED")
    if not smoke:
        blockers.append("SOURCE_R60_8_SMOKE_REVIEW_MISSING")
    if not smoke.get("r60_8_passed"):
        blockers.append("SOURCE_R60_8_NOT_PASSED")

    symbols = symbols_from_entry_gate(entry_gate)
    if not symbols:
        blockers.append("NO_ENTRY_GATE_SYMBOLS_FOUND")

    rows: List[Dict[str, object]] = []
    fetch_failure_count = 0
    successful_public_response_count = 0

    if not allow_public_network:
        blockers.append("PUBLIC_NETWORK_NOT_ALLOWED_FOR_TRUE_INDICATORS")
    else:
        for symbol in symbols:
            if progress:
                print(f"r60.8-r1 fetching_public_klines_for_true_rsi symbol={symbol} interval={interval} limit={limit}", flush=True)
            try:
                raw = fetch_public_klines(symbol, interval=interval, limit=limit)
                rows.append(compute_indicator_row(symbol, raw, interval))
                successful_public_response_count += 1
            except Exception as exc:
                fetch_failure_count += 1
                rows.append({
                    "symbol": symbol,
                    "interval": interval,
                    "close_count": 0,
                    "true_rsi_14": None,
                    "indicator_ready": False,
                    "failure": str(exc),
                })

    ready_count = sum(1 for r in rows if r.get("indicator_ready"))
    if allow_public_network and ready_count != len(symbols):
        blockers.append("ONE_OR_MORE_TRUE_INDICATORS_NOT_READY")
    if allow_public_network and fetch_failure_count > 0:
        blockers.append("PUBLIC_KLINE_FETCH_FAILURE")

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "indicator_engine_status": "TRUE_RSI_INDICATOR_ENGINE_COMPLETED",
        "indicator_engine_decision": "TRUE_RSI_READY_FOR_ENTRY_GATE_REVIEW_PATCH" if not blockers else "TRUE_RSI_HELD_FOR_SOURCE_REPAIR",
        "source_r60_1_market_snapshot_loaded": bool(market),
        "source_r60_1_passed": bool(market.get("r60_1_passed")),
        "source_r60_4_entry_gate_loaded": bool(entry_gate),
        "source_r60_4_passed": bool(entry_gate.get("r60_4_passed")),
        "source_r60_8_smoke_review_loaded": bool(smoke),
        "source_r60_8_passed": bool(smoke.get("r60_8_passed")),
        "public_network_permission_recorded": bool(allow_public_network),
        "network_used": bool(allow_public_network),
        "provider": "binance",
        "interval": interval,
        "limit": limit,
        "symbol_count": len(symbols),
        "symbols": symbols,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "indicator_ready_count": ready_count,
        "indicator_rows": rows,
        "blocker_summary": blockers,
        "true_indicator_engine_passed": len(blockers) == 0,
        **governance_locks(),
    }
    payload["network_used"] = bool(allow_public_network)
    return payload


def true_indicator_by_symbol(indicators: dict) -> Dict[str, dict]:
    return {row.get("symbol"): row for row in indicators.get("indicator_rows", []) if row.get("symbol")}


def re_review_entry_gate_with_true_rsi(indicators: dict) -> Dict[str, object]:
    entry_gate = _read_json(R60_4_ENTRY_GATE_PATH)
    by_symbol = true_indicator_by_symbol(indicators)
    blockers = []
    if not entry_gate:
        blockers.append("SOURCE_R60_4_ENTRY_GATE_MISSING")
    if not entry_gate.get("r60_4_passed"):
        blockers.append("SOURCE_R60_4_NOT_PASSED")
    if not indicators.get("true_indicator_engine_passed"):
        blockers.append("TRUE_INDICATOR_ENGINE_NOT_PASSED")

    rows: List[Dict[str, object]] = []
    for row in entry_gate.get("entry_gate_results", []):
        symbol = row.get("symbol")
        edge_type = row.get("edge_type")
        direction = row.get("direction")
        ind = by_symbol.get(symbol, {})
        true_rsi = ind.get("true_rsi_14")
        hard_blocks = list(row.get("entry_hard_block_codes", []) or [])
        soft_blocks = list(row.get("entry_soft_block_codes", []) or [])
        pass_codes = list(row.get("entry_pass_codes", []) or [])
        adjustment_codes = []

        if true_rsi is None:
            hard_blocks.append("TRUE_RSI_UNAVAILABLE")
            adjustment_codes.append("TRUE_RSI_UNAVAILABLE_KEEP_BLOCKED")
        else:
            if edge_type == "TREND_BULL_LONG":
                if "LONG_CHASING_OVERBOUGHT_RSI" in hard_blocks and float(true_rsi) <= TREND_LONG_TRUE_RSI_HARD_BLOCK:
                    hard_blocks = [x for x in hard_blocks if x != "LONG_CHASING_OVERBOUGHT_RSI"]
                    soft_blocks.append("RSI_PROXY_OVERBOUGHT_BUT_TRUE_RSI_ACCEPTABLE")
                    pass_codes.append("TRUE_RSI_TREND_LONG_RANGE_PASSED")
                    adjustment_codes.append("CONVERTED_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING")
                elif float(true_rsi) > TREND_LONG_TRUE_RSI_HARD_BLOCK:
                    if "TRUE_RSI_TREND_LONG_OVERBOUGHT" not in hard_blocks:
                        hard_blocks.append("TRUE_RSI_TREND_LONG_OVERBOUGHT")
                    adjustment_codes.append("TRUE_RSI_CONFIRMS_OVERBOUGHT_BLOCK")
            elif edge_type == "VOLATILITY_PULLBACK":
                if "PULLBACK_LONG_TOO_OVERBOUGHT" in hard_blocks and float(true_rsi) <= PULLBACK_TRUE_RSI_HARD_BLOCK:
                    hard_blocks = [x for x in hard_blocks if x != "PULLBACK_LONG_TOO_OVERBOUGHT"]
                    soft_blocks.append("RSI_PROXY_PULLBACK_WARNING_TRUE_RSI_ACCEPTABLE")
                    pass_codes.append("TRUE_RSI_PULLBACK_RANGE_PASSED")
                    adjustment_codes.append("CONVERTED_PULLBACK_PROXY_RSI_HARD_BLOCK_TO_SOFT_WARNING")
                elif float(true_rsi) > PULLBACK_TRUE_RSI_HARD_BLOCK:
                    if "TRUE_RSI_PULLBACK_OVERBOUGHT" not in hard_blocks:
                        hard_blocks.append("TRUE_RSI_PULLBACK_OVERBOUGHT")
                    adjustment_codes.append("TRUE_RSI_CONFIRMS_PULLBACK_OVERBOUGHT")
            elif edge_type == "FUNDING_SHORT":
                if float(true_rsi) > SHORT_TRUE_RSI_MAX:
                    if "TRUE_RSI_SHORT_TOO_BULLISH" not in hard_blocks:
                        hard_blocks.append("TRUE_RSI_SHORT_TOO_BULLISH")
                    adjustment_codes.append("TRUE_RSI_BLOCKS_SHORT")
                elif float(true_rsi) >= SHORT_TRUE_RSI_MIN:
                    pass_codes.append("TRUE_RSI_SHORT_RANGE_PASSED")
                    adjustment_codes.append("TRUE_RSI_SHORT_RANGE_OK")

        approved_after_true_rsi = len(hard_blocks) == 0
        out = dict(row)
        out.update({
            "true_rsi_14": true_rsi,
            "true_indicator_interval": ind.get("interval"),
            "true_indicator_ready": bool(ind.get("indicator_ready")),
            "entry_hard_block_codes_after_true_rsi": hard_blocks,
            "entry_soft_block_codes_after_true_rsi": soft_blocks,
            "entry_pass_codes_after_true_rsi": pass_codes,
            "true_rsi_adjustment_codes": adjustment_codes,
            "entry_approved_after_true_rsi_review_only": approved_after_true_rsi,
            "entry_decision_after_true_rsi": "ENTRY_APPROVED_AFTER_TRUE_RSI_REVIEW_ONLY" if approved_after_true_rsi else "ENTRY_BLOCKED_AFTER_TRUE_RSI_REVIEW_ONLY",
            "paper_position_created": False,
            "paper_order_request_created": False,
            "real_order_submitted": False,
        })
        rows.append(out)

    approved_count = sum(1 for r in rows if r.get("entry_approved_after_true_rsi_review_only"))
    payload = {
        "step_name": "r60.8-r1 Entry Gate True RSI Re-Review",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "entry_true_rsi_review_status": "ENTRY_GATE_TRUE_RSI_REVIEW_COMPLETED",
        "entry_true_rsi_review_decision": "ENTRY_GATE_TRUE_RSI_REVIEW_READY_FOR_R60_4_R1_PATCH" if not blockers else "ENTRY_GATE_TRUE_RSI_REVIEW_HELD",
        "entry_result_count": len(rows),
        "entry_approved_after_true_rsi_review_only_count": approved_count,
        "entry_blocked_after_true_rsi_review_only_count": len(rows) - approved_count,
        "review_rows": rows,
        "blocker_summary": blockers,
        "entry_true_rsi_review_passed": len(blockers) == 0,
        **governance_locks(),
    }
    payload["network_used"] = indicators.get("network_used", False)
    return payload


def write_outputs(indicators: Dict[str, object], rereview: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(TRUE_INDICATOR_JSON_PATH, indicators)
    _write_json(ENTRY_REREVIEW_JSON_PATH, rereview)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.8-r1 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "TRUE_INDICATOR_HARDENING_ONLY_NO_RUNTIME",
        "true_indicator_snapshot_path": str(TRUE_INDICATOR_JSON_PATH),
        "entry_true_rsi_review_path": str(ENTRY_REREVIEW_JSON_PATH),
        "next_implementation_step": "r60.4-r1 Entry Quality Gate True RSI Integration, then rerun r60.5-r60.8",
        "true_indicator_engine_passed": indicators.get("true_indicator_engine_passed"),
        "entry_true_rsi_review_passed": rereview.get("entry_true_rsi_review_passed"),
        "r60_8_r1_passed": indicators.get("true_indicator_engine_passed") and rereview.get("entry_true_rsi_review_passed"),
        **governance_locks(),
    })

    with TRUE_INDICATOR_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "symbol", "interval", "close_count", "last_close", "true_rsi_14", "ema_9", "ema_21", "ema_50", "ema_9_gt_21", "ema_21_gt_50", "macd_line", "macd_signal", "macd_hist", "indicator_ready"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in indicators.get("indicator_rows", []):
            out = {k: row.get(k) for k in fields}
            out["timestamp_utc"] = indicators.get("timestamp_utc")
            writer.writerow(out)

    with ENTRY_REREVIEW_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = ["timestamp_utc", "symbol", "edge_type", "direction", "signal_score", "entry_decision", "true_rsi_14", "entry_decision_after_true_rsi", "entry_approved_after_true_rsi_review_only", "true_rsi_adjustment_codes", "entry_hard_block_codes_after_true_rsi", "entry_soft_block_codes_after_true_rsi"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rereview.get("review_rows", []):
            writer.writerow({
                "timestamp_utc": rereview.get("timestamp_utc"),
                "symbol": row.get("symbol"),
                "edge_type": row.get("edge_type"),
                "direction": row.get("direction"),
                "signal_score": row.get("signal_score"),
                "entry_decision": row.get("entry_decision"),
                "true_rsi_14": row.get("true_rsi_14"),
                "entry_decision_after_true_rsi": row.get("entry_decision_after_true_rsi"),
                "entry_approved_after_true_rsi_review_only": row.get("entry_approved_after_true_rsi_review_only"),
                "true_rsi_adjustment_codes": "|".join(row.get("true_rsi_adjustment_codes", [])),
                "entry_hard_block_codes_after_true_rsi": "|".join(row.get("entry_hard_block_codes_after_true_rsi", [])),
                "entry_soft_block_codes_after_true_rsi": "|".join(row.get("entry_soft_block_codes_after_true_rsi", [])),
            })


def run_true_indicator_hardening(allow_public_network: bool = False, overwrite: bool = False, progress: bool = False, interval: str = DEFAULT_INTERVAL, limit: int = DEFAULT_LIMIT) -> Dict[str, object]:
    indicators = build_true_indicators(allow_public_network=allow_public_network, interval=interval, limit=limit, progress=progress)
    rereview = re_review_entry_gate_with_true_rsi(indicators)
    write_outputs(indicators, rereview)
    combined = {
        "r60_8_r1_status": "TRUE_RSI_INDICATOR_HARDENING_COMPLETED",
        "r60_8_r1_decision": "TRUE_RSI_HARDENING_READY_FOR_ENTRY_GATE_RERUN_REVIEW" if indicators.get("true_indicator_engine_passed") and rereview.get("entry_true_rsi_review_passed") else "TRUE_RSI_HARDENING_HELD",
        "version": VERSION,
        "true_indicator_engine_passed": indicators.get("true_indicator_engine_passed"),
        "entry_true_rsi_review_passed": rereview.get("entry_true_rsi_review_passed"),
        "r60_8_r1_passed": indicators.get("true_indicator_engine_passed") and rereview.get("entry_true_rsi_review_passed"),
        "symbol_count": indicators.get("symbol_count"),
        "indicator_ready_count": indicators.get("indicator_ready_count"),
        "entry_approved_after_true_rsi_review_only_count": rereview.get("entry_approved_after_true_rsi_review_only_count"),
        "entry_blocked_after_true_rsi_review_only_count": rereview.get("entry_blocked_after_true_rsi_review_only_count"),
        "network_used": indicators.get("network_used"),
        "public_network_permission_recorded": indicators.get("public_network_permission_recorded"),
        "blocker_summary": list(indicators.get("blocker_summary", [])) + list(rereview.get("blocker_summary", [])),
        "next_step_allowed": "r60.4-r1_ENTRY_QUALITY_GATE_TRUE_RSI_INTEGRATION_NO_RUNTIME",
        **governance_locks(),
    }
    combined["network_used"] = indicators.get("network_used")
    return combined


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--interval", default=DEFAULT_INTERVAL)
    p.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    args = p.parse_args(argv)

    payload = run_true_indicator_hardening(
        allow_public_network=args.allow_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
        interval=args.interval,
        limit=args.limit,
    )

    for key in [
        "r60_8_r1_status",
        "r60_8_r1_decision",
        "version",
        "true_indicator_engine_passed",
        "entry_true_rsi_review_passed",
        "symbol_count",
        "indicator_ready_count",
        "entry_approved_after_true_rsi_review_only_count",
        "entry_blocked_after_true_rsi_review_only_count",
        "public_network_permission_recorded",
        "network_used",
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
        "r60_8_r1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_8_r1_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
