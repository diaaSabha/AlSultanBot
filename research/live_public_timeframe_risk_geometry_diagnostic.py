"""
Mega Step r48.9-r5
Live Public Timeframe Risk Geometry Diagnostic — 5m vs 15m vs 1h
No Repair / No Parameter Changes / No Tuning / No Orders / No Paper Start

This module fetches Binance public klines only (/api/v3/klines) and compares
Cost-R / risk geometry across timeframes. It does not change runtime parameters,
does not tune thresholds, does not create orders, and does not approve paper start.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.48-r48.9-r5"
STEP_NAME = "Live Public Timeframe Risk Geometry Diagnostic"
DEFAULT_OUTPUT_DIR = Path("memory/live_public_timeframe_risk_geometry_diagnostic")
DEFAULT_SOURCE_DIR_R1 = Path("memory/live_public_pre_paper_profitability_replay_gate")
DEFAULT_SOURCE_DIR_R3 = Path("memory/live_public_cost_r_risk_geometry_diagnostic")
DEFAULT_SOURCE_DIR_R4 = Path("memory/institutional_volatility_cost_r_risk_model_diagnostic")

BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"
PUBLIC_KLINES_PATH = "/api/v3/klines"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "TRXUSDT"]
DEFAULT_INTERVALS = ["5m", "15m", "1h"]
DEFAULT_LIMIT = 1000
REQUEST_SLEEP_SECONDS = 0.05

ROUND_TRIP_FEE_BPS = 20.0
SLIPPAGE_BPS_PER_SIDE = 2.0
TOTAL_COST_BPS = ROUND_TRIP_FEE_BPS + (SLIPPAGE_BPS_PER_SIDE * 2.0)
CURRENT_MIN_STOP_PCT = 0.0025
DIAGNOSTIC_SAFETY_FLOOR_PCT = 0.0100
STOP_ATR_MULTIPLIER = 1.10
ATR_LOOKBACK = 14
TARGET_R = 1.35

FORBIDDEN_RUNTIME_FLAGS = {
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "sizing_modified": False,
    "xgb_retrained": False,
    "parameter_tuning_during_replay": False,
}


@dataclass(frozen=True)
class Candle:
    symbol: str
    interval: str
    open_time: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    close_time: int


def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        x = float(value)
        if math.isfinite(x):
            return x
    except Exception:
        pass
    return default


def _median(values: List[float]) -> float:
    return float(statistics.median(values)) if values else 0.0


def _mean(values: List[float]) -> float:
    return float(sum(values) / len(values)) if values else 0.0


def _pct(part: int | float, total: int | float) -> float:
    return round((float(part) / float(total) * 100.0), 6) if total else 0.0


def fetch_public_klines(symbol: str, interval: str, limit: int, base_url: str, timeout: int = 20) -> List[Candle]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": int(limit)})
    url = base_url.rstrip("/") + PUBLIC_KLINES_PATH + "?" + params
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r48.9-r5-public-diagnostic"}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as response:
        payload = response.read().decode("utf-8")
    raw = json.loads(payload)
    candles: List[Candle] = []
    for row in raw:
        candles.append(Candle(
            symbol=symbol,
            interval=interval,
            open_time=int(row[0]),
            open=_safe_float(row[1]),
            high=_safe_float(row[2]),
            low=_safe_float(row[3]),
            close=_safe_float(row[4]),
            volume=_safe_float(row[5]),
            close_time=int(row[6]),
        ))
    return candles


def true_ranges(candles: List[Candle]) -> List[float]:
    ranges: List[float] = []
    prev_close: Optional[float] = None
    for c in candles:
        tr = max(c.high - c.low, 0.0)
        if prev_close is not None:
            tr = max(tr, abs(c.high - prev_close), abs(c.low - prev_close))
        ranges.append(tr)
        prev_close = c.close
    return ranges


def sma_atr_series(candles: List[Candle], lookback: int = ATR_LOOKBACK) -> List[Optional[float]]:
    trs = true_ranges(candles)
    out: List[Optional[float]] = []
    for idx, _tr in enumerate(trs):
        if idx + 1 < lookback:
            out.append(None)
        else:
            out.append(sum(trs[idx + 1 - lookback: idx + 1]) / lookback)
    return out


def breakeven_required(cost_r: float, target_r: float = TARGET_R) -> float:
    win_net = target_r - cost_r
    loss_net = 1.0 + cost_r
    if win_net <= 0:
        return 1.0
    return loss_net / (loss_net + win_net)


def geometry_rows_for_candles(candles: List[Candle], min_stop_pct: float, profile_name: str) -> List[Dict[str, object]]:
    atrs = sma_atr_series(candles, ATR_LOOKBACK)
    rows: List[Dict[str, object]] = []
    for c, atr in zip(candles, atrs):
        if atr is None or c.close <= 0:
            continue
        atr_pct = atr / c.close
        atr_risk_pct = atr_pct * STOP_ATR_MULTIPLIER
        floor_risk_pct = min_stop_pct
        risk_pct = max(atr_risk_pct, floor_risk_pct)
        risk_source = "ATR_BASED" if atr_risk_pct >= floor_risk_pct else "FLOOR_BASED"
        cost_r = (TOTAL_COST_BPS / 10000.0) / risk_pct if risk_pct > 0 else 999.0
        rows.append({
            "symbol": c.symbol,
            "interval": c.interval,
            "min_stop_profile": profile_name,
            "open_time": c.open_time,
            "close_time": c.close_time,
            "close": round(c.close, 10),
            "atr_value": round(atr, 10),
            "atr_pct_of_price": round(atr_pct, 10),
            "atr_risk_pct": round(atr_risk_pct, 10),
            "floor_risk_pct": round(floor_risk_pct, 10),
            "risk_pct_of_price": round(risk_pct, 10),
            "risk_source": risk_source,
            "cost_bps": TOTAL_COST_BPS,
            "cost_r": round(cost_r, 10),
            "required_break_even_win_rate": round(breakeven_required(cost_r), 10),
        })
    return rows


def summarize_group(rows: List[Dict[str, object]], keys: Tuple[str, ...]) -> List[Dict[str, object]]:
    groups: Dict[Tuple[object, ...], List[Dict[str, object]]] = {}
    for row in rows:
        k = tuple(row[key] for key in keys)
        groups.setdefault(k, []).append(row)
    out: List[Dict[str, object]] = []
    for k, rs in sorted(groups.items(), key=lambda item: tuple(str(x) for x in item[0])):
        cost = [_safe_float(r["cost_r"]) for r in rs]
        be = [_safe_float(r["required_break_even_win_rate"]) for r in rs]
        atr_pct = [_safe_float(r["atr_pct_of_price"]) for r in rs]
        risk_pct = [_safe_float(r["risk_pct_of_price"]) for r in rs]
        floor_count = sum(1 for r in rs if r.get("risk_source") == "FLOOR_BASED")
        item = {keys[i]: k[i] for i in range(len(keys))}
        item.update({
            "diagnostic_sample_count": len(rs),
            "avg_cost_r": round(_mean(cost), 10),
            "median_cost_r": round(_median(cost), 10),
            "p75_cost_r": round(sorted(cost)[int(0.75 * (len(cost)-1))] if cost else 0.0, 10),
            "p90_cost_r": round(sorted(cost)[int(0.90 * (len(cost)-1))] if cost else 0.0, 10),
            "cost_r_above_0_25_percent": _pct(sum(1 for x in cost if x > 0.25), len(cost)),
            "cost_r_above_0_50_percent": _pct(sum(1 for x in cost if x > 0.50), len(cost)),
            "cost_r_above_0_75_percent": _pct(sum(1 for x in cost if x > 0.75), len(cost)),
            "cost_r_above_0_90_percent": _pct(sum(1 for x in cost if x > 0.90), len(cost)),
            "avg_required_break_even_win_rate": round(_mean(be), 10),
            "median_required_break_even_win_rate": round(_median(be), 10),
            "be_above_0_60_percent": _pct(sum(1 for x in be if x > 0.60), len(be)),
            "be_above_0_70_percent": _pct(sum(1 for x in be if x > 0.70), len(be)),
            "be_above_0_80_percent": _pct(sum(1 for x in be if x > 0.80), len(be)),
            "avg_atr_pct_of_price": round(_mean(atr_pct), 10),
            "median_atr_pct_of_price": round(_median(atr_pct), 10),
            "avg_risk_pct_of_price": round(_mean(risk_pct), 10),
            "median_risk_pct_of_price": round(_median(risk_pct), 10),
            "floor_activated_percent": _pct(floor_count, len(rs)),
            "atr_based_percent": _pct(len(rs) - floor_count, len(rs)),
        })
        out.append(item)
    return out


def write_csv(path: Path, rows: List[Dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: List[str] = []
    for r in rows:
        for k in r.keys():
            if k not in fields:
                fields.append(k)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def load_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def run_diagnostic(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    source_dir_r1: Path = DEFAULT_SOURCE_DIR_R1,
    source_dir_r3: Path = DEFAULT_SOURCE_DIR_R3,
    source_dir_r4: Path = DEFAULT_SOURCE_DIR_R4,
    symbols: Optional[List[str]] = None,
    intervals: Optional[List[str]] = None,
    limit: int = DEFAULT_LIMIT,
    base_url: str = BINANCE_PUBLIC_BASE_URL,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, object]:
    symbols = symbols or list(DEFAULT_SYMBOLS)
    intervals = intervals or list(DEFAULT_INTERVALS)
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "r48_9_r5_timeframe_risk_geometry_report.json"
    if report_path.exists() and not overwrite_output:
        return json.loads(report_path.read_text(encoding="utf-8"))

    source_r1 = load_json(source_dir_r1 / "r48_9_r1_live_public_replay_report.json")
    source_r3 = load_json(source_dir_r3 / "r48_9_r3_cost_r_risk_geometry_report.json")
    source_r4 = load_json(source_dir_r4 / "r48_9_r4_institutional_volatility_cost_r_report.json")

    all_candles: List[Candle] = []
    fetch_failures: List[str] = []
    successful_public_response_count = 0
    request_count = 0
    for interval in intervals:
        for symbol in symbols:
            request_count += 1
            try:
                if progress:
                    print(f"fetching_public_klines symbol={symbol} interval={interval} limit={limit}")
                candles = fetch_public_klines(symbol, interval, limit, base_url)
                if candles:
                    successful_public_response_count += 1
                    all_candles.extend(candles)
                else:
                    fetch_failures.append(f"EMPTY_RESPONSE:{symbol}:{interval}")
            except Exception as exc:
                fetch_failures.append(f"FETCH_FAILED:{symbol}:{interval}:{type(exc).__name__}:{exc}")
            time.sleep(REQUEST_SLEEP_SECONDS)

    if not all_candles:
        report = {
            "r48_9_r5_status": "LIVE_PUBLIC_TIMEFRAME_RISK_GEOMETRY_DIAGNOSTIC_HELD_PUBLIC_DATA_REQUIRED",
            "r48_9_r5_decision": "LIVE_PUBLIC_TIMEFRAME_RISK_GEOMETRY_DIAGNOSTIC_HELD_NO_PUBLIC_KLINES",
            "version": VERSION,
            "step_name": STEP_NAME,
            "public_data_only": True,
            "live_public_market_data_used": False,
            "historical_file_replay_only": False,
            "no_repair_applied": True,
            "no_parameter_changes": True,
            "no_parameter_tuning_during_diagnostic": True,
            "runtime_parameters_published": False,
            "next_controlled_paper_pilot_start_package_allowed": False,
            "next_repair_step_allowed": False,
            "request_count": request_count,
            "successful_public_response_count": successful_public_response_count,
            "fetch_failure_count": len(fetch_failures),
            "fetch_failures": fetch_failures[:30],
            "blocker_summary": ["LIVE_PUBLIC_KLINES_NOT_AVAILABLE"],
            **FORBIDDEN_RUNTIME_FLAGS,
        }
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        return report

    current_rows: List[Dict[str, object]] = []
    diagnostic_rows: List[Dict[str, object]] = []
    candles_by_symbol_interval: Dict[Tuple[str, str], List[Candle]] = {}
    for c in all_candles:
        candles_by_symbol_interval.setdefault((c.symbol, c.interval), []).append(c)
    for key, candles in candles_by_symbol_interval.items():
        candles = sorted(candles, key=lambda x: x.open_time)
        rows_current = geometry_rows_for_candles(candles, CURRENT_MIN_STOP_PCT, "CURRENT_0_25_PCT")
        rows_diag = geometry_rows_for_candles(candles, DIAGNOSTIC_SAFETY_FLOOR_PCT, "DIAGNOSTIC_1_00_PCT")
        current_rows.extend(rows_current)
        diagnostic_rows.extend(rows_current)
        diagnostic_rows.extend(rows_diag)

    timeframe_summary = summarize_group(diagnostic_rows, ("interval", "min_stop_profile"))
    symbol_timeframe_summary = summarize_group(diagnostic_rows, ("symbol", "interval", "min_stop_profile"))
    risk_source_summary = summarize_group(diagnostic_rows, ("interval", "min_stop_profile", "risk_source"))

    ranking = sorted(
        [r for r in timeframe_summary],
        key=lambda r: (_safe_float(r.get("median_cost_r")), _safe_float(r.get("median_required_break_even_win_rate")), _safe_float(r.get("floor_activated_percent")))
    )
    ranking_rows: List[Dict[str, object]] = []
    for i, r in enumerate(ranking, 1):
        ranking_rows.append({
            "rank": i,
            "rank_basis": "median_cost_r_then_break_even_then_floor_percent",
            "interval": r.get("interval"),
            "min_stop_profile": r.get("min_stop_profile"),
            "diagnostic_sample_count": r.get("diagnostic_sample_count"),
            "median_cost_r": r.get("median_cost_r"),
            "avg_cost_r": r.get("avg_cost_r"),
            "median_required_break_even_win_rate": r.get("median_required_break_even_win_rate"),
            "floor_activated_percent": r.get("floor_activated_percent"),
            "avg_atr_pct_of_price": r.get("avg_atr_pct_of_price"),
            "median_atr_pct_of_price": r.get("median_atr_pct_of_price"),
            "diagnostic_only_not_runtime_approval": True,
        })

    current_summary = summarize_group(current_rows, ("interval", "min_stop_profile"))
    best_current = sorted(current_summary, key=lambda r: (_safe_float(r.get("median_cost_r")), _safe_float(r.get("floor_activated_percent"))))[0] if current_summary else {}
    best_diag = ranking_rows[0] if ranking_rows else {}

    # Find current 1h row for direct answer.
    current_1h = next((r for r in current_summary if r.get("interval") == "1h"), {})
    current_5m = next((r for r in current_summary if r.get("interval") == "5m"), {})
    current_15m = next((r for r in current_summary if r.get("interval") == "15m"), {})

    one_hour_cost_geometry_improved_vs_5m = bool(current_1h and current_5m and _safe_float(current_1h.get("median_cost_r")) < _safe_float(current_5m.get("median_cost_r")))
    one_hour_floor_reduction_vs_5m = bool(current_1h and current_5m and _safe_float(current_1h.get("floor_activated_percent")) < _safe_float(current_5m.get("floor_activated_percent")))

    primary_diagnostic = "TIMEFRAME_GEOMETRY_DIAGNOSTIC_COMPLETED"
    if current_1h:
        if _safe_float(current_1h.get("median_cost_r")) <= 0.25 and _safe_float(current_1h.get("floor_activated_percent")) <= 20.0:
            primary_diagnostic = "ONE_HOUR_TIMEFRAME_COST_R_GEOMETRY_STRONGLY_IMPROVES_CURRENT_FLOOR_DOMINANCE"
        elif one_hour_cost_geometry_improved_vs_5m:
            primary_diagnostic = "ONE_HOUR_TIMEFRAME_COST_R_GEOMETRY_IMPROVES_BUT_REQUIRES_REPLAY_VALIDATION"
        else:
            primary_diagnostic = "TIMEFRAME_CHANGE_ALONE_NOT_CONFIRMED_AS_COST_R_GEOMETRY_FIX"

    write_csv(output_dir / "r48_9_r5_trade_timeframe_cost_r_geometry.csv", diagnostic_rows)
    write_csv(output_dir / "r48_9_r5_timeframe_summary.csv", timeframe_summary)
    write_csv(output_dir / "r48_9_r5_symbol_timeframe_summary.csv", symbol_timeframe_summary)
    write_csv(output_dir / "r48_9_r5_risk_source_summary.csv", risk_source_summary)
    write_csv(output_dir / "r48_9_r5_timeframe_model_ranking.csv", ranking_rows)

    report = {
        "r48_9_r5_status": "LIVE_PUBLIC_TIMEFRAME_RISK_GEOMETRY_DIAGNOSTIC_COMPLETED",
        "r48_9_r5_decision": "LIVE_PUBLIC_TIMEFRAME_RISK_GEOMETRY_DIAGNOSTIC_READY_FOR_REVIEW_NO_REPAIR_APPLIED",
        "version": VERSION,
        "step_name": STEP_NAME,
        "primary_diagnostic": primary_diagnostic,
        "source_r48_9_r1_report_loaded": bool(source_r1),
        "source_r48_9_r1_replay_gate_passed": bool(source_r1.get("replay_gate_passed", False)),
        "source_r48_9_r1_blocker_count": len(source_r1.get("blocker_summary", []) or []),
        "source_r48_9_r1_blocker_summary": source_r1.get("blocker_summary", []),
        "source_r48_9_r3_report_loaded": bool(source_r3),
        "source_r48_9_r3_primary_diagnostic": source_r3.get("primary_diagnostic"),
        "source_r48_9_r4_report_loaded": bool(source_r4),
        "source_r48_9_r4_primary_diagnostic": source_r4.get("primary_diagnostic"),
        "public_data_only": True,
        "live_public_market_data_used": True,
        "historical_file_replay_only": False,
        "binance_public_klines_only": True,
        "public_endpoint_used": PUBLIC_KLINES_PATH,
        "request_count": request_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": len(fetch_failures),
        "fetch_failures": fetch_failures[:30],
        "symbol_count": len(set(c.symbol for c in all_candles)),
        "interval_count": len(set(c.interval for c in all_candles)),
        "intervals_compared": sorted(set(c.interval for c in all_candles), key=lambda x: DEFAULT_INTERVALS.index(x) if x in DEFAULT_INTERVALS else 99),
        "candle_count": len(all_candles),
        "diagnostic_rows_created": len(diagnostic_rows),
        "timeframe_summary_created": True,
        "symbol_timeframe_summary_created": True,
        "risk_source_summary_created": True,
        "timeframe_model_ranking_created": True,
        "current_min_stop_pct": CURRENT_MIN_STOP_PCT,
        "diagnostic_safety_floor_pct": DIAGNOSTIC_SAFETY_FLOOR_PCT,
        "total_cost_bps": TOTAL_COST_BPS,
        "stop_atr_multiplier": STOP_ATR_MULTIPLIER,
        "target_r": TARGET_R,
        "current_5m_median_cost_r": current_5m.get("median_cost_r"),
        "current_5m_floor_activated_percent": current_5m.get("floor_activated_percent"),
        "current_5m_median_required_break_even_win_rate": current_5m.get("median_required_break_even_win_rate"),
        "current_15m_median_cost_r": current_15m.get("median_cost_r"),
        "current_15m_floor_activated_percent": current_15m.get("floor_activated_percent"),
        "current_15m_median_required_break_even_win_rate": current_15m.get("median_required_break_even_win_rate"),
        "current_1h_median_cost_r": current_1h.get("median_cost_r"),
        "current_1h_floor_activated_percent": current_1h.get("floor_activated_percent"),
        "current_1h_median_required_break_even_win_rate": current_1h.get("median_required_break_even_win_rate"),
        "one_hour_cost_geometry_improved_vs_5m": one_hour_cost_geometry_improved_vs_5m,
        "one_hour_floor_reduction_vs_5m": one_hour_floor_reduction_vs_5m,
        "best_current_profile_interval": best_current.get("interval"),
        "best_current_profile_median_cost_r": best_current.get("median_cost_r"),
        "best_current_profile_floor_activated_percent": best_current.get("floor_activated_percent"),
        "best_diagnostic_profile_interval": best_diag.get("interval"),
        "best_diagnostic_profile_min_stop_profile": best_diag.get("min_stop_profile"),
        "best_diagnostic_profile_median_cost_r": best_diag.get("median_cost_r"),
        "best_diagnostic_profile_floor_activated_percent": best_diag.get("floor_activated_percent"),
        "no_repair_applied": True,
        "no_parameter_changes": True,
        "no_parameter_tuning_during_diagnostic": True,
        "runtime_parameters_published": False,
        "next_controlled_paper_pilot_start_package_allowed": False,
        "next_repair_step_allowed": True,
        "blocker_summary": [],
        "output_dir": str(output_dir),
        "r48_9_r5_report_path": str(report_path),
        **FORBIDDEN_RUNTIME_FLAGS,
    }
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def print_report(report: Dict[str, object]) -> None:
    ordered = [
        "r48_9_r5_status", "r48_9_r5_decision", "version", "primary_diagnostic",
        "public_data_only", "live_public_market_data_used", "historical_file_replay_only",
        "binance_public_klines_only", "request_count", "successful_public_response_count", "fetch_failure_count",
        "symbol_count", "interval_count", "intervals_compared", "candle_count",
        "current_5m_median_cost_r", "current_5m_floor_activated_percent", "current_5m_median_required_break_even_win_rate",
        "current_15m_median_cost_r", "current_15m_floor_activated_percent", "current_15m_median_required_break_even_win_rate",
        "current_1h_median_cost_r", "current_1h_floor_activated_percent", "current_1h_median_required_break_even_win_rate",
        "one_hour_cost_geometry_improved_vs_5m", "one_hour_floor_reduction_vs_5m",
        "no_repair_applied", "no_parameter_changes", "runtime_parameters_published", "next_controlled_paper_pilot_start_package_allowed",
        "next_repair_step_allowed", "blocker_summary", "output_dir", "r48_9_r5_report_path"
    ]
    for k in ordered:
        if k in report:
            print(f"{k}={report[k]}")


def main(argv: Optional[List[str]] = None) -> Dict[str, object]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--source-dir-r1", default=str(DEFAULT_SOURCE_DIR_R1))
    parser.add_argument("--source-dir-r3", default=str(DEFAULT_SOURCE_DIR_R3))
    parser.add_argument("--source-dir-r4", default=str(DEFAULT_SOURCE_DIR_R4))
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--intervals", default=",".join(DEFAULT_INTERVALS))
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    parser.add_argument("--base-url", default=BINANCE_PUBLIC_BASE_URL)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    intervals = [s.strip() for s in args.intervals.split(",") if s.strip()]
    report = run_diagnostic(
        output_dir=Path(args.output_dir),
        source_dir_r1=Path(args.source_dir_r1),
        source_dir_r3=Path(args.source_dir_r3),
        source_dir_r4=Path(args.source_dir_r4),
        symbols=symbols,
        intervals=intervals,
        limit=args.limit,
        base_url=args.base_url,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    print_report(report)
    return report


if __name__ == "__main__":
    main()
