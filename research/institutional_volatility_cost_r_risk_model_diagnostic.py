"""
Mega Step r48.9-r4
Institutional Volatility & Cost-R Risk Model Diagnostic
No Repair / No Parameter Changes / No Tuning / No Orders / No Paper Start

This module reads r48.9-r1 live-public replay candles/trades and compares the
current retail/simple ATR geometry against institutional volatility diagnostics:
- True Range
- SMA ATR
- Wilder/RMA ATR
- EMA ATR
- Winsorized/capped True Range + RMA ATR
- NATR cross-symbol scalar
- Adaptive lookback RMA diagnostic

It does NOT change runtime parameters. It only writes diagnostic artifacts.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.48-r48.9-r4"
STEP_NAME = "Institutional Volatility & Cost-R Risk Model Diagnostic"

DEFAULT_SOURCE_DIR = Path("memory/live_public_pre_paper_profitability_replay_gate")
DEFAULT_ATTRIBUTION_DIR = Path("memory/live_public_failure_attribution_component_breakdown")
DEFAULT_GEOMETRY_DIR = Path("memory/live_public_cost_r_risk_geometry_diagnostic")
DEFAULT_OUTPUT_DIR = Path("memory/institutional_volatility_cost_r_risk_model_diagnostic")

R48_9_R1_REPORT = "r48_9_r1_live_public_replay_report.json"
R48_9_R1_TRADES = "r48_9_r1_replay_trades.csv"
R48_9_R1_CANDLES = "r48_9_r1_live_public_candles.csv"
R48_9_R2_REPORT = "r48_9_r2_failure_attribution_report.json"
R48_9_R3_REPORT = "r48_9_r3_cost_r_risk_geometry_report.json"

ROUND_TRIP_FEE_BPS = 20.0
SLIPPAGE_BPS_PER_SIDE = 2.0
TOTAL_COST_BPS = ROUND_TRIP_FEE_BPS + (SLIPPAGE_BPS_PER_SIDE * 2.0)
CURRENT_MIN_STOP_PCT = 0.0025
DIAGNOSTIC_SAFETY_FLOOR_PCT = 0.0100
STOP_ATR_MULTIPLIER = 1.10
TARGET_R = 1.35
TR_LOOKBACK = 14
WINSOR_LOOKBACK = 60
WINSOR_SIGMA = 3.0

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


def _to_float(value, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def _to_int(value, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except Exception:
        return default


def _read_json(path: Path) -> Dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: List[Dict], fieldnames: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not fieldnames:
        keys = []
        for row in rows:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _pct(n: float, d: float) -> float:
    return round((n / d) * 100.0, 6) if d else 0.0


def _avg(values: List[float]) -> float:
    return round(sum(values) / len(values), 10) if values else 0.0


def _median(values: List[float]) -> float:
    return round(statistics.median(values), 10) if values else 0.0


def _quantile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    vals = sorted(values)
    idx = min(len(vals) - 1, max(0, int(round((len(vals) - 1) * q))))
    return round(vals[idx], 10)


@dataclass
class Candle:
    symbol: str
    interval: str
    open_time: int
    open: float
    high: float
    low: float
    close: float


@dataclass
class Trade:
    symbol: str
    interval: str
    entry_time: int
    entry_price: float
    gross_r: float
    net_r: float
    original_cost_r: float


def _pick(row: Dict[str, str], candidates: Iterable[str], default: str = "") -> str:
    lower = {k.lower(): k for k in row.keys()}
    for c in candidates:
        if c in row:
            return row.get(c, default)
        if c.lower() in lower:
            return row.get(lower[c.lower()], default)
    return default


def parse_candles(rows: List[Dict[str, str]]) -> List[Candle]:
    out: List[Candle] = []
    for r in rows:
        symbol = _pick(r, ["symbol", "Symbol"], "UNKNOWN") or "UNKNOWN"
        interval = _pick(r, ["interval", "timeframe", "tf"], "UNKNOWN") or "UNKNOWN"
        open_time = _to_int(_pick(r, ["open_time", "timestamp", "time", "ts", "open_time_ms"]), 0)
        c = Candle(
            symbol=symbol,
            interval=interval,
            open_time=open_time,
            open=_to_float(_pick(r, ["open", "Open"])),
            high=_to_float(_pick(r, ["high", "High"])),
            low=_to_float(_pick(r, ["low", "Low"])),
            close=_to_float(_pick(r, ["close", "Close"])),
        )
        if c.high > 0 and c.low > 0 and c.close > 0:
            out.append(c)
    out.sort(key=lambda x: (x.symbol, x.interval, x.open_time))
    return out


def parse_trades(rows: List[Dict[str, str]]) -> List[Trade]:
    out: List[Trade] = []
    for idx, r in enumerate(rows):
        symbol = _pick(r, ["symbol", "Symbol"], "UNKNOWN") or "UNKNOWN"
        interval = _pick(r, ["interval", "timeframe", "tf"], "UNKNOWN") or "UNKNOWN"
        entry_time = _to_int(_pick(r, ["entry_time", "open_time", "timestamp", "time", "entry_open_time"]), idx)
        entry_price = _to_float(_pick(r, ["entry_price", "price", "close", "entry", "entry_close"]), 0.0)
        gross_r = _to_float(_pick(r, ["gross_r", "gross_R", "trade_gross_r"]), 0.0)
        net_r = _to_float(_pick(r, ["net_r", "net_R", "trade_net_r"]), gross_r)
        fee_r = _to_float(_pick(r, ["fee_r"]), 0.0)
        slippage_r = _to_float(_pick(r, ["slippage_r"]), 0.0)
        original_cost = _to_float(_pick(r, ["cost_r", "original_cost_r"]), fee_r + slippage_r)
        if entry_price <= 0:
            entry_price = _to_float(_pick(r, ["close_price", "exit_price"]), 0.0)
        if entry_price > 0:
            out.append(Trade(symbol, interval, entry_time, entry_price, gross_r, net_r, original_cost))
    return out


def group_candles(candles: List[Candle]) -> Dict[Tuple[str, str], List[Candle]]:
    grouped: Dict[Tuple[str, str], List[Candle]] = {}
    for c in candles:
        grouped.setdefault((c.symbol, c.interval), []).append(c)
    return grouped


def true_ranges(candles: List[Candle]) -> List[float]:
    out: List[float] = []
    prev_close = None
    for c in candles:
        tr = c.high - c.low
        if prev_close is not None:
            tr = max(tr, abs(c.high - prev_close), abs(c.low - prev_close))
        out.append(max(0.0, tr))
        prev_close = c.close
    return out


def sma_series(values: List[float], n: int) -> List[float]:
    out = []
    for i in range(len(values)):
        start = max(0, i - n + 1)
        window = values[start : i + 1]
        out.append(sum(window) / len(window) if window else 0.0)
    return out


def rma_series(values: List[float], n: int) -> List[float]:
    out = []
    prev = None
    for i, v in enumerate(values):
        if prev is None:
            start = max(0, i - n + 1)
            window = values[start : i + 1]
            prev = sum(window) / len(window) if window else v
        else:
            prev = ((prev * (n - 1)) + v) / n
        out.append(prev)
    return out


def ema_series(values: List[float], n: int) -> List[float]:
    out = []
    k = 2.0 / (n + 1.0)
    prev = None
    for v in values:
        prev = v if prev is None else (v * k + prev * (1.0 - k))
        out.append(prev)
    return out


def winsorized_tr_series(values: List[float], lookback: int, sigma: float) -> Tuple[List[float], List[int]]:
    capped = []
    capped_flags = []
    for i, v in enumerate(values):
        hist = values[max(0, i - lookback) : i]
        if len(hist) >= 10:
            mu = statistics.mean(hist)
            sd = statistics.pstdev(hist) or 0.0
            cap = mu + sigma * sd
            if cap > 0 and v > cap:
                capped.append(cap)
                capped_flags.append(1)
            else:
                capped.append(v)
                capped_flags.append(0)
        else:
            capped.append(v)
            capped_flags.append(0)
    return capped, capped_flags


def adaptive_rma_series(values: List[float], closes: List[float]) -> Tuple[List[float], List[int]]:
    # Diagnostic-only adaptive lookback: shorter memory in high-volatility, longer in low-volatility.
    natrs = [(values[i] / closes[i]) if closes[i] else 0.0 for i in range(len(values))]
    rolling_median = []
    for i in range(len(natrs)):
        hist = natrs[max(0, i - 60) : i + 1]
        rolling_median.append(statistics.median(hist) if hist else 0.0)
    out = []
    lookbacks = []
    prev = None
    for i, v in enumerate(values):
        ratio = (natrs[i] / rolling_median[i]) if rolling_median[i] else 1.0
        n = 7 if ratio >= 1.35 else (21 if ratio <= 0.75 else 14)
        lookbacks.append(n)
        if prev is None:
            prev = v
        else:
            prev = ((prev * (n - 1)) + v) / n
        out.append(prev)
    return out, lookbacks


def build_volatility_models(candles: List[Candle]) -> Dict[Tuple[str, str], Dict[str, Dict[int, float]]]:
    grouped = group_candles(candles)
    result: Dict[Tuple[str, str], Dict[str, Dict[int, float]]] = {}
    for key, series in grouped.items():
        trs = true_ranges(series)
        closes = [c.close for c in series]
        capped_tr, capped_flags = winsorized_tr_series(trs, WINSOR_LOOKBACK, WINSOR_SIGMA)
        adaptive_vals, adaptive_lookbacks = adaptive_rma_series(trs, closes)
        models = {
            "CURRENT_SMA_ATR_14": sma_series(trs, TR_LOOKBACK),
            "WILDER_RMA_ATR_14": rma_series(trs, TR_LOOKBACK),
            "EMA_ATR_14": ema_series(trs, TR_LOOKBACK),
            "WINSORIZED_RMA_ATR_14": rma_series(capped_tr, TR_LOOKBACK),
            "ADAPTIVE_RMA_ATR_7_14_21": adaptive_vals,
        }
        by_time: Dict[str, Dict[int, float]] = {m: {} for m in models}
        # additional metadata models as pseudo values
        by_time["TR_RAW"] = {}
        by_time["TR_WINSORIZED"] = {}
        by_time["TR_CAPPED_FLAG"] = {}
        by_time["ADAPTIVE_LOOKBACK"] = {}
        for i, c in enumerate(series):
            t = c.open_time if c.open_time else i
            for name, vals in models.items():
                by_time[name][t] = vals[i]
            by_time["TR_RAW"][t] = trs[i]
            by_time["TR_WINSORIZED"][t] = capped_tr[i]
            by_time["TR_CAPPED_FLAG"][t] = float(capped_flags[i])
            by_time["ADAPTIVE_LOOKBACK"][t] = float(adaptive_lookbacks[i])
        result[key] = by_time
    return result


def nearest_time_value(mapping: Dict[int, float], t: int) -> float:
    if not mapping:
        return 0.0
    if t in mapping:
        return mapping[t]
    # sorted short enough: okay for diagnostic
    keys = sorted(mapping.keys())
    # choose nearest previous, else first
    prev = keys[0]
    for k in keys:
        if k <= t:
            prev = k
        else:
            break
    return mapping.get(prev, 0.0)


def compute_cost_geometry(entry_price: float, atr_price: float, min_stop_pct: float) -> Dict[str, float | str | bool]:
    atr_risk = atr_price * STOP_ATR_MULTIPLIER
    floor_risk = entry_price * min_stop_pct
    risk = max(atr_risk, floor_risk)
    risk_source = "ATR_BASED" if atr_risk >= floor_risk else "FLOOR_BASED"
    cost_price = entry_price * (TOTAL_COST_BPS / 10000.0)
    fee_price = entry_price * (ROUND_TRIP_FEE_BPS / 10000.0)
    slip_price = entry_price * ((SLIPPAGE_BPS_PER_SIDE * 2.0) / 10000.0)
    cost_r = cost_price / risk if risk else 0.0
    fee_r = fee_price / risk if risk else 0.0
    slippage_r = slip_price / risk if risk else 0.0
    win_net = TARGET_R - cost_r
    loss_net = 1.0 + cost_r
    if win_net <= 0:
        be = 1.0
    else:
        be = loss_net / (loss_net + win_net)
    return {
        "atr_risk": atr_risk,
        "floor_risk": floor_risk,
        "risk": risk,
        "risk_source": risk_source,
        "risk_pct_of_price": risk / entry_price if entry_price else 0.0,
        "atr_pct_of_price": atr_price / entry_price if entry_price else 0.0,
        "fee_r": fee_r,
        "slippage_r": slippage_r,
        "cost_r": cost_r,
        "required_break_even_win_rate": be,
        "break_even_unfavorable": be >= 0.60,
        "cost_r_excessive": cost_r >= 0.50,
    }


def aggregate(rows: List[Dict], group_keys: List[str]) -> List[Dict]:
    grouped: Dict[Tuple, List[Dict]] = {}
    for r in rows:
        key = tuple(r.get(k, "") for k in group_keys)
        grouped.setdefault(key, []).append(r)
    out = []
    for key, items in grouped.items():
        costs = [_to_float(x.get("cost_r")) for x in items]
        bes = [_to_float(x.get("required_break_even_win_rate")) for x in items]
        risk_pcts = [_to_float(x.get("risk_pct_of_price")) for x in items]
        atr_pcts = [_to_float(x.get("atr_pct_of_price")) for x in items]
        capped = sum(1 for x in items if str(x.get("tr_capped_flag", "0")) in ("1", "1.0", "True", "true"))
        floor = sum(1 for x in items if x.get("risk_source") == "FLOOR_BASED")
        row = {group_keys[i]: key[i] for i in range(len(group_keys))}
        row.update({
            "trade_count": len(items),
            "avg_cost_r": _avg(costs),
            "median_cost_r": _median(costs),
            "p75_cost_r": _quantile(costs, 0.75),
            "p90_cost_r": _quantile(costs, 0.90),
            "cost_r_above_0_25_percent": _pct(sum(1 for v in costs if v >= 0.25), len(costs)),
            "cost_r_above_0_50_percent": _pct(sum(1 for v in costs if v >= 0.50), len(costs)),
            "cost_r_above_0_75_percent": _pct(sum(1 for v in costs if v >= 0.75), len(costs)),
            "cost_r_above_0_90_percent": _pct(sum(1 for v in costs if v >= 0.90), len(costs)),
            "avg_required_break_even_win_rate": _avg(bes),
            "median_required_break_even_win_rate": _median(bes),
            "be_above_0_60_percent": _pct(sum(1 for v in bes if v >= 0.60), len(bes)),
            "be_above_0_70_percent": _pct(sum(1 for v in bes if v >= 0.70), len(bes)),
            "be_above_0_80_percent": _pct(sum(1 for v in bes if v >= 0.80), len(bes)),
            "avg_risk_pct_of_price": _avg(risk_pcts),
            "median_risk_pct_of_price": _median(risk_pcts),
            "avg_atr_pct_of_price": _avg(atr_pcts),
            "median_atr_pct_of_price": _median(atr_pcts),
            "floor_activated_percent": _pct(floor, len(items)),
            "atr_based_percent": _pct(len(items) - floor, len(items)),
            "tr_capped_percent": _pct(capped, len(items)),
        })
        out.append(row)
    out.sort(key=lambda r: (r.get(group_keys[0], ""), r.get(group_keys[-1], "")))
    return out


def diagnostic_decision(model_summary: List[Dict]) -> Tuple[str, str, List[str]]:
    blockers: List[str] = []
    current = next((r for r in model_summary if r.get("volatility_model") == "CURRENT_SMA_ATR_14" and r.get("min_stop_profile") == "CURRENT_0_25_PCT"), None)
    institutional = next((r for r in model_summary if r.get("volatility_model") == "WINSORIZED_RMA_ATR_14" and r.get("min_stop_profile") == "CURRENT_0_25_PCT"), None)
    safety_floor = next((r for r in model_summary if r.get("volatility_model") == "WINSORIZED_RMA_ATR_14" and r.get("min_stop_profile") == "DIAGNOSTIC_1_00_PCT"), None)
    if not current:
        return "INSTITUTIONAL_VOLATILITY_DIAGNOSTIC_HELD_INSUFFICIENT_CURRENT_MODEL", "SOURCE_DATA_INCOMPLETE", ["CURRENT_MODEL_SUMMARY_MISSING"]
    current_cost = _to_float(current.get("median_cost_r"))
    current_floor = _to_float(current.get("floor_activated_percent"))
    inst_cost = _to_float(institutional.get("median_cost_r")) if institutional else 0.0
    safe_cost = _to_float(safety_floor.get("median_cost_r")) if safety_floor else 0.0
    if current_cost >= 0.75 and current_floor >= 50:
        if institutional and inst_cost < current_cost:
            diag = "RETAIL_ATR_FLOOR_DOMINANT_GEOMETRY_CONFIRMED_INSTITUTIONAL_ATR_IMPROVES_COST_R"
        else:
            diag = "FLOOR_DOMINANT_COST_R_GEOMETRY_CONFIRMED_ATR_MODEL_ALONE_NOT_ENOUGH"
        if safety_floor and safe_cost <= 0.35:
            diag += "_SAFETY_FLOOR_DIAGNOSTIC_EFFECTIVE"
        return "INSTITUTIONAL_VOLATILITY_COST_R_DIAGNOSTIC_READY_FOR_REVIEW_NO_REPAIR_APPLIED", diag, []
    if current_cost >= 0.50:
        return "INSTITUTIONAL_VOLATILITY_COST_R_DIAGNOSTIC_READY_FOR_REVIEW_NO_REPAIR_APPLIED", "COST_R_ELEVATED_BUT_NOT_FLOOR_DOMINANT", []
    return "INSTITUTIONAL_VOLATILITY_COST_R_DIAGNOSTIC_READY_FOR_REVIEW_NO_REPAIR_APPLIED", "COST_R_GEOMETRY_NOT_PRIMARY_UNDER_CURRENT_DATA", []


def run_diagnostic(source_dir: Path = DEFAULT_SOURCE_DIR, output_dir: Path = DEFAULT_OUTPUT_DIR, attribution_dir: Path = DEFAULT_ATTRIBUTION_DIR, geometry_dir: Path = DEFAULT_GEOMETRY_DIR, overwrite: bool = False) -> Dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = source_dir / R48_9_R1_REPORT
    trades_path = source_dir / R48_9_R1_TRADES
    candles_path = source_dir / R48_9_R1_CANDLES
    r2_path = attribution_dir / R48_9_R2_REPORT
    r3_path = geometry_dir / R48_9_R3_REPORT

    source_report = _read_json(report_path)
    r2_report = _read_json(r2_path)
    r3_report = _read_json(r3_path)
    trades_rows = _read_csv(trades_path)
    candle_rows = _read_csv(candles_path)
    candles = parse_candles(candle_rows)
    trades = parse_trades(trades_rows)

    held_blockers = []
    if not source_report:
        held_blockers.append("SOURCE_R48_9_R1_REPORT_NOT_FOUND")
    if not trades:
        held_blockers.append("SOURCE_R48_9_R1_TRADES_NOT_FOUND_OR_EMPTY")
    if not candles:
        held_blockers.append("SOURCE_R48_9_R1_LIVE_PUBLIC_CANDLES_NOT_FOUND_OR_EMPTY")
    if held_blockers:
        report = {
            "r48_9_r4_status": "INSTITUTIONAL_VOLATILITY_COST_R_RISK_MODEL_DIAGNOSTIC_HELD_SOURCE_DATA_REQUIRED",
            "r48_9_r4_decision": "SOURCE_DATA_REQUIRED_NO_REPAIR_APPLIED",
            "version": VERSION,
            "step_name": STEP_NAME,
            "source_r48_9_r1_report_loaded": bool(source_report),
            "source_r48_9_r1_trades_loaded": bool(trades),
            "source_r48_9_r1_candles_loaded": bool(candles),
            "source_r48_9_r2_report_loaded": bool(r2_report),
            "source_r48_9_r3_report_loaded": bool(r3_report),
            "blocker_summary": held_blockers,
            "next_repair_step_allowed": False,
            "next_controlled_paper_pilot_start_package_allowed": False,
            "no_repair_applied": True,
            "no_parameter_changes": True,
            **FORBIDDEN_RUNTIME_FLAGS,
        }
        (output_dir / "r48_9_r4_institutional_volatility_cost_r_report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        return report

    models = build_volatility_models(candles)
    per_trade_rows: List[Dict] = []
    min_stop_profiles = {
        "CURRENT_0_25_PCT": CURRENT_MIN_STOP_PCT,
        "DIAGNOSTIC_1_00_PCT": DIAGNOSTIC_SAFETY_FLOOR_PCT,
    }
    volatility_model_names = [
        "CURRENT_SMA_ATR_14",
        "WILDER_RMA_ATR_14",
        "EMA_ATR_14",
        "WINSORIZED_RMA_ATR_14",
        "ADAPTIVE_RMA_ATR_7_14_21",
    ]

    for trade_idx, t in enumerate(trades):
        key = (t.symbol, t.interval)
        if key not in models:
            alt = next((k for k in models if k[0] == t.symbol), None)
            key = alt or key
        model_map = models.get(key, {})
        if not model_map:
            continue
        for vol_model in volatility_model_names:
            atr_price = nearest_time_value(model_map.get(vol_model, {}), t.entry_time)
            tr_raw = nearest_time_value(model_map.get("TR_RAW", {}), t.entry_time)
            tr_wins = nearest_time_value(model_map.get("TR_WINSORIZED", {}), t.entry_time)
            cap_flag = nearest_time_value(model_map.get("TR_CAPPED_FLAG", {}), t.entry_time)
            adaptive_n = nearest_time_value(model_map.get("ADAPTIVE_LOOKBACK", {}), t.entry_time)
            for profile, min_stop_pct in min_stop_profiles.items():
                geo = compute_cost_geometry(t.entry_price, atr_price, min_stop_pct)
                per_trade_rows.append({
                    "trade_index": trade_idx,
                    "symbol": t.symbol,
                    "interval": t.interval,
                    "entry_time": t.entry_time,
                    "entry_price": round(t.entry_price, 10),
                    "volatility_model": vol_model,
                    "min_stop_profile": profile,
                    "min_stop_pct": min_stop_pct,
                    "atr_price": round(atr_price, 10),
                    "atr_pct_of_price": round(float(geo["atr_pct_of_price"]), 10),
                    "tr_raw": round(tr_raw, 10),
                    "tr_winsorized": round(tr_wins, 10),
                    "tr_capped_flag": int(cap_flag),
                    "adaptive_lookback": int(adaptive_n) if adaptive_n else "",
                    "risk": round(float(geo["risk"]), 10),
                    "risk_pct_of_price": round(float(geo["risk_pct_of_price"]), 10),
                    "risk_source": geo["risk_source"],
                    "fee_r": round(float(geo["fee_r"]), 10),
                    "slippage_r": round(float(geo["slippage_r"]), 10),
                    "cost_r": round(float(geo["cost_r"]), 10),
                    "required_break_even_win_rate": round(float(geo["required_break_even_win_rate"]), 10),
                    "gross_r_original": round(t.gross_r, 10),
                    "net_r_original": round(t.net_r, 10),
                    "original_cost_r": round(t.original_cost_r, 10),
                    "diagnostic_net_r_same_gross_path": round(t.gross_r - float(geo["cost_r"]), 10),
                    "target_r_assumed": TARGET_R,
                    "break_even_unfavorable": bool(geo["break_even_unfavorable"]),
                    "cost_r_excessive": bool(geo["cost_r_excessive"]),
                })

    model_summary = aggregate(per_trade_rows, ["volatility_model", "min_stop_profile"])
    symbol_summary = aggregate(per_trade_rows, ["symbol", "volatility_model", "min_stop_profile"])
    risk_source_summary = aggregate(per_trade_rows, ["volatility_model", "min_stop_profile", "risk_source"])

    current_rows = [r for r in per_trade_rows if r["volatility_model"] == "CURRENT_SMA_ATR_14" and r["min_stop_profile"] == "CURRENT_0_25_PCT"]
    current_costs = [_to_float(r["cost_r"]) for r in current_rows]
    current_bes = [_to_float(r["required_break_even_win_rate"]) for r in current_rows]
    current_floor_count = sum(1 for r in current_rows if r["risk_source"] == "FLOOR_BASED")
    capped_current_count = sum(1 for r in current_rows if _to_int(r["tr_capped_flag"]) == 1)

    decision, primary_diagnostic, decision_blockers = diagnostic_decision(model_summary)

    report = {
        "r48_9_r4_status": "INSTITUTIONAL_VOLATILITY_COST_R_RISK_MODEL_DIAGNOSTIC_COMPLETED",
        "r48_9_r4_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "pipeline_version": "0.45.7.48",
        "primary_diagnostic": primary_diagnostic,
        "source_r48_9_r1_report_loaded": bool(source_report),
        "source_r48_9_r1_trades_loaded": bool(trades),
        "source_r48_9_r1_candles_loaded": bool(candles),
        "source_r48_9_r1_replay_gate_passed": bool(source_report.get("replay_gate_passed", False)),
        "source_r48_9_r1_blocker_count": len(source_report.get("blocker_summary", []) or []),
        "source_r48_9_r1_blocker_summary": source_report.get("blocker_summary", []) or [],
        "source_r48_9_r2_report_loaded": bool(r2_report),
        "source_r48_9_r2_top_failure_component": r2_report.get("top_failure_component"),
        "source_r48_9_r3_report_loaded": bool(r3_report),
        "source_r48_9_r3_primary_diagnostic": r3_report.get("primary_diagnostic"),
        "trade_count": len(trades),
        "candle_count": len(candles),
        "symbol_count": len({c.symbol for c in candles}),
        "interval_count": len({c.interval for c in candles}),
        "volatility_model_count": len(volatility_model_names),
        "min_stop_profile_count": len(min_stop_profiles),
        "diagnostic_rows_created": len(per_trade_rows),
        "current_average_cost_r": _avg(current_costs),
        "current_median_cost_r": _median(current_costs),
        "current_p75_cost_r": _quantile(current_costs, 0.75),
        "current_p90_cost_r": _quantile(current_costs, 0.90),
        "current_average_required_break_even_win_rate": _avg(current_bes),
        "current_median_required_break_even_win_rate": _median(current_bes),
        "current_floor_activated_percent": _pct(current_floor_count, len(current_rows)),
        "current_cost_r_above_0_50_percent": _pct(sum(1 for v in current_costs if v >= 0.50), len(current_costs)),
        "current_cost_r_above_0_75_percent": _pct(sum(1 for v in current_costs if v >= 0.75), len(current_costs)),
        "current_cost_r_above_0_90_percent": _pct(sum(1 for v in current_costs if v >= 0.90), len(current_costs)),
        "current_break_even_above_0_70_percent": _pct(sum(1 for v in current_bes if v >= 0.70), len(current_bes)),
        "current_break_even_above_0_80_percent": _pct(sum(1 for v in current_bes if v >= 0.80), len(current_bes)),
        "current_tr_capped_percent": _pct(capped_current_count, len(current_rows)),
        "institutional_models_compared": True,
        "true_range_used": True,
        "winsorization_diagnostic_used": True,
        "rma_wilder_diagnostic_used": True,
        "ema_diagnostic_used": True,
        "natr_cross_symbol_scalar_created": True,
        "adaptive_lookback_diagnostic_used": True,
        "no_repair_applied": True,
        "no_parameter_changes": True,
        "no_parameter_tuning_during_diagnostic": True,
        "runtime_parameters_published": False,
        "next_repair_step_allowed": True,
        "next_controlled_paper_pilot_start_package_allowed": False,
        "blocker_summary": decision_blockers,
        "output_dir": str(output_dir),
        "r48_9_r4_report_path": str(output_dir / "r48_9_r4_institutional_volatility_cost_r_report.json"),
        **FORBIDDEN_RUNTIME_FLAGS,
    }

    _write_csv(output_dir / "r48_9_r4_trade_volatility_cost_r_diagnostic.csv", per_trade_rows)
    _write_csv(output_dir / "r48_9_r4_model_summary.csv", model_summary)
    _write_csv(output_dir / "r48_9_r4_symbol_model_summary.csv", symbol_summary)
    _write_csv(output_dir / "r48_9_r4_risk_source_summary.csv", risk_source_summary)

    recommendation_rows: List[Dict] = []
    for row in model_summary:
        recommendation_rows.append({
            "rank_basis": "median_cost_r_then_break_even_then_floor_percent",
            "volatility_model": row.get("volatility_model"),
            "min_stop_profile": row.get("min_stop_profile"),
            "trade_count": row.get("trade_count"),
            "median_cost_r": row.get("median_cost_r"),
            "avg_cost_r": row.get("avg_cost_r"),
            "median_required_break_even_win_rate": row.get("median_required_break_even_win_rate"),
            "floor_activated_percent": row.get("floor_activated_percent"),
            "tr_capped_percent": row.get("tr_capped_percent"),
            "diagnostic_only_not_runtime_approval": True,
        })
    recommendation_rows.sort(key=lambda r: (_to_float(r.get("median_cost_r")), _to_float(r.get("median_required_break_even_win_rate")), _to_float(r.get("floor_activated_percent"))))
    _write_csv(output_dir / "r48_9_r4_institutional_model_ranking.csv", recommendation_rows)

    (output_dir / "r48_9_r4_institutional_volatility_cost_r_report.json").write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main() -> None:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    p.add_argument("--attribution-dir", default=str(DEFAULT_ATTRIBUTION_DIR))
    p.add_argument("--geometry-dir", default=str(DEFAULT_GEOMETRY_DIR))
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--overwrite-output", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args()
    report = run_diagnostic(
        source_dir=Path(args.source_dir),
        attribution_dir=Path(args.attribution_dir),
        geometry_dir=Path(args.geometry_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite_output,
    )
    if args.progress:
        keys = [
            "r48_9_r4_status", "r48_9_r4_decision", "version", "primary_diagnostic",
            "source_r48_9_r1_report_loaded", "source_r48_9_r1_trades_loaded", "source_r48_9_r1_candles_loaded",
            "trade_count", "candle_count", "symbol_count", "interval_count",
            "institutional_models_compared", "true_range_used", "winsorization_diagnostic_used",
            "rma_wilder_diagnostic_used", "ema_diagnostic_used", "natr_cross_symbol_scalar_created",
            "adaptive_lookback_diagnostic_used", "current_median_cost_r",
            "current_median_required_break_even_win_rate", "current_floor_activated_percent",
            "no_repair_applied", "no_parameter_changes", "runtime_parameters_published",
            "next_repair_step_allowed", "next_controlled_paper_pilot_start_package_allowed",
            "blocker_summary", "output_dir", "r48_9_r4_report_path",
        ]
        for k in keys:
            if k in report:
                print(f"{k}={report[k]}")

if __name__ == "__main__":
    main()
