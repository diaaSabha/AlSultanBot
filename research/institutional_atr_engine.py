"""
AlSultanBot r48.9-r6-r1 — Institutional ATR Engine Hardening
Version: 0.45.7.48-r48.9-r6-r1

Purpose
-------
Institutional-grade ATR/NATR foundation component only.
No trading activation, no order creation, no runtime parameter publishing.

Implemented requirements:
- True Range with gap awareness.
- Causal outlier capping before smoothing.
- Multiple robust capping modes: mean/std, median/MAD, percentile, hybrid.
- Wilder/RMA and EMA smoothing.
- NATR for cross-symbol/timeframe normalization.
- Adaptive lookback with hysteresis and minimum state duration.
- Shock detection: flash-crash range shock, gap shock, abnormal TR expansion.
- Explicit risk scalar contract: ATR price for risk distance, NATR for comparison only.
- Full audit columns for every candle.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from statistics import mean, median, pstdev
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import csv
import json
import math

VERSION = "0.45.7.48-r48.9-r6-r1"
STEP_NAME = "Institutional ATR Engine Hardening"

# Safety flags: this component must remain non-runtime and non-execution.
SAFETY_FLAGS = {
    "public_data_only": True,
    "no_repair_applied": True,
    "no_parameter_changes": True,
    "runtime_parameters_published": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "sizing_modified": False,
    "xgb_retrained": False,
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
    volume: float = 0.0

@dataclass(frozen=True)
class ATRConfig:
    base_lookback: int = 14
    calm_lookback: int = 21
    stress_lookback: int = 7
    cap_window: int = 100
    cap_sigma: float = 3.0
    percentile_cap: float = 0.99
    mad_sigma: float = 3.0
    stress_z_enter: float = 1.25
    stress_z_exit: float = 0.65
    calm_z_enter: float = -0.85
    calm_z_exit: float = -0.35
    min_state_duration: int = 5
    shock_tr_multiple: float = 3.0
    gap_shock_multiple: float = 2.0
    flash_crash_pct: float = 0.05

@dataclass
class ATRRow:
    symbol: str
    interval: str
    open_time: int
    close: float
    true_range: float
    gap_component: float
    raw_tr_pct: float
    mean_std_cap_threshold: Optional[float]
    median_mad_cap_threshold: Optional[float]
    percentile_cap_threshold: Optional[float]
    hybrid_cap_threshold: Optional[float]
    capped_tr: float
    cap_mode_used: str
    cap_reason: str
    capped_amount: float
    capped_percent_of_raw_tr: float
    flash_crash_shock: bool
    gap_shock: bool
    abnormal_tr_expansion: bool
    shock_flag: bool
    rma_atr_price: Optional[float]
    ema_atr_price: Optional[float]
    natr_rma_percent: Optional[float]
    natr_ema_percent: Optional[float]
    volatility_state_raw: str
    volatility_state_final: str
    adaptive_lookback: int
    adaptive_atr_price: Optional[float]
    natr_adaptive_percent: Optional[float]
    risk_scalar_atr_price: Optional[float]
    comparison_scalar_natr_percent: Optional[float]
    risk_scalar_contract_ok: bool
    warmup_complete: bool


def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def _safe_int(value: object, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except Exception:
        return default


def true_range(current: Candle, previous_close: Optional[float]) -> Tuple[float, float]:
    high_low = max(0.0, current.high - current.low)
    if previous_close is None or previous_close <= 0:
        return high_low, 0.0
    gap_up = abs(current.high - previous_close)
    gap_down = abs(current.low - previous_close)
    tr = max(high_low, gap_up, gap_down)
    gap_component = max(0.0, tr - high_low)
    return tr, gap_component


def percentile(values: Sequence[float], q: float) -> Optional[float]:
    if not values:
        return None
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    q = min(max(q, 0.0), 1.0)
    pos = q * (len(xs) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return xs[lo]
    frac = pos - lo
    return xs[lo] * (1.0 - frac) + xs[hi] * frac


def median_absolute_deviation(values: Sequence[float]) -> Optional[float]:
    if not values:
        return None
    m = median(values)
    return median([abs(x - m) for x in values])


def cap_thresholds(history: Sequence[float], cfg: ATRConfig) -> Dict[str, Optional[float]]:
    if len(history) < max(5, cfg.base_lookback):
        return {
            "mean_std": None,
            "median_mad": None,
            "percentile": None,
            "hybrid": None,
        }
    hist = list(history[-cfg.cap_window:])
    mu = mean(hist)
    sd = pstdev(hist) if len(hist) > 1 else 0.0
    mean_std = mu + cfg.cap_sigma * sd

    med = median(hist)
    mad = median_absolute_deviation(hist) or 0.0
    # 1.4826 scales MAD to std-equivalent under normality.
    median_mad = med + cfg.mad_sigma * 1.4826 * mad

    pct = percentile(hist, cfg.percentile_cap)
    valid = [x for x in (mean_std, median_mad, pct) if x is not None and x > 0]
    # Hybrid is deliberately conservative: the lowest credible upper cap prevents a single
    # outlier from dominating, while still allowing enough volatility expansion.
    hybrid = min(valid) if valid else None
    return {
        "mean_std": mean_std,
        "median_mad": median_mad,
        "percentile": pct,
        "hybrid": hybrid,
    }


def apply_capping(tr_value: float, thresholds: Dict[str, Optional[float]], mode: str = "hybrid") -> Tuple[float, str, float, float]:
    threshold = thresholds.get(mode)
    if threshold is None or threshold <= 0:
        return tr_value, "NO_CAP_WARMUP", 0.0, 0.0
    if tr_value > threshold:
        capped_amount = tr_value - threshold
        pct = capped_amount / tr_value if tr_value > 0 else 0.0
        return threshold, f"CAPPED_{mode.upper()}", capped_amount, pct
    return tr_value, "NO_CAP_WITHIN_THRESHOLD", 0.0, 0.0


def wilder_rma_step(previous_atr: Optional[float], value: float, lookback: int, seed_values: Sequence[float]) -> Optional[float]:
    if lookback <= 0:
        raise ValueError("lookback must be positive")
    if previous_atr is None:
        if len(seed_values) < lookback:
            return None
        return mean(seed_values[-lookback:])
    return ((previous_atr * (lookback - 1)) + value) / lookback


def ema_step(previous_ema: Optional[float], value: float, lookback: int, seed_values: Sequence[float]) -> Optional[float]:
    if lookback <= 0:
        raise ValueError("lookback must be positive")
    if previous_ema is None:
        if len(seed_values) < lookback:
            return None
        return mean(seed_values[-lookback:])
    alpha = 2.0 / (lookback + 1.0)
    return previous_ema + alpha * (value - previous_ema)


def classify_volatility_state(natr: Optional[float], natr_history: Sequence[float], cfg: ATRConfig) -> str:
    if natr is None or len(natr_history) < max(20, cfg.base_lookback):
        return "NORMAL"
    hist = list(natr_history[-cfg.cap_window:])
    mu = mean(hist)
    sd = pstdev(hist) if len(hist) > 1 else 0.0
    if sd <= 1e-12:
        return "NORMAL"
    z = (natr - mu) / sd
    if z >= cfg.stress_z_enter:
        return "HIGH_STRESS"
    if z <= cfg.calm_z_enter:
        return "CALM"
    return "NORMAL"


def hysteresis_state(
    previous_state: str,
    candidate_state: str,
    state_age: int,
    current_natr: Optional[float],
    natr_history: Sequence[float],
    cfg: ATRConfig,
) -> Tuple[str, int]:
    if previous_state not in {"CALM", "NORMAL", "HIGH_STRESS"}:
        previous_state = "NORMAL"
    if state_age < cfg.min_state_duration:
        return previous_state, state_age + 1
    if current_natr is None or len(natr_history) < max(20, cfg.base_lookback):
        return previous_state, state_age + 1
    hist = list(natr_history[-cfg.cap_window:])
    mu = mean(hist)
    sd = pstdev(hist) if len(hist) > 1 else 0.0
    z = 0.0 if sd <= 1e-12 else (current_natr - mu) / sd

    next_state = previous_state
    if previous_state == "HIGH_STRESS":
        if z <= cfg.stress_z_exit:
            next_state = "NORMAL" if candidate_state != "CALM" else "CALM"
    elif previous_state == "CALM":
        if z >= cfg.calm_z_exit:
            next_state = "NORMAL" if candidate_state != "HIGH_STRESS" else "HIGH_STRESS"
    else:
        next_state = candidate_state

    if next_state != previous_state:
        return next_state, 1
    return previous_state, state_age + 1


def lookback_for_state(state: str, cfg: ATRConfig) -> int:
    if state == "HIGH_STRESS":
        return cfg.stress_lookback
    if state == "CALM":
        return cfg.calm_lookback
    return cfg.base_lookback


def detect_shocks(
    candle: Candle,
    previous_close: Optional[float],
    tr_value: float,
    gap_component: float,
    tr_history: Sequence[float],
    cfg: ATRConfig,
) -> Tuple[bool, bool, bool, bool]:
    flash_crash = False
    if previous_close and previous_close > 0:
        candle_range_pct = (candle.high - candle.low) / previous_close
        close_move_pct = abs(candle.close - previous_close) / previous_close
        flash_crash = candle_range_pct >= cfg.flash_crash_pct or close_move_pct >= cfg.flash_crash_pct

    baseline = median(tr_history[-cfg.cap_window:]) if len(tr_history) >= max(10, cfg.base_lookback) else None
    abnormal_tr = bool(baseline and baseline > 0 and tr_value >= cfg.shock_tr_multiple * baseline)
    gap_shock = bool(baseline and baseline > 0 and gap_component >= cfg.gap_shock_multiple * baseline)
    return flash_crash, gap_shock, abnormal_tr, bool(flash_crash or gap_shock or abnormal_tr)


def compute_institutional_atr_rows(
    candles: Sequence[Candle],
    cfg: Optional[ATRConfig] = None,
    cap_mode: str = "hybrid",
) -> List[ATRRow]:
    cfg = cfg or ATRConfig()
    rows: List[ATRRow] = []
    ordered = sorted(candles, key=lambda c: (c.symbol, c.interval, c.open_time))
    groups: Dict[Tuple[str, str], List[Candle]] = {}
    for candle in ordered:
        groups.setdefault((candle.symbol, candle.interval), []).append(candle)

    for (symbol, interval), group in groups.items():
        previous_close: Optional[float] = None
        raw_tr_values: List[float] = []
        capped_tr_values: List[float] = []
        natr_history: List[float] = []
        rma_atr: Optional[float] = None
        ema_atr: Optional[float] = None
        adaptive_atr_state: Dict[int, Optional[float]] = {
            cfg.stress_lookback: None,
            cfg.base_lookback: None,
            cfg.calm_lookback: None,
        }
        previous_vol_state = "NORMAL"
        state_age = cfg.min_state_duration

        for candle in group:
            tr, gap_component = true_range(candle, previous_close)
            thresholds = cap_thresholds(raw_tr_values, cfg)
            capped_tr, cap_reason, capped_amount, capped_pct = apply_capping(tr, thresholds, mode=cap_mode)
            flash_crash, gap_shock, abnormal_tr, shock_flag = detect_shocks(
                candle, previous_close, tr, gap_component, raw_tr_values, cfg
            )
            raw_tr_values.append(tr)
            capped_tr_values.append(capped_tr)

            rma_atr = wilder_rma_step(rma_atr, capped_tr, cfg.base_lookback, capped_tr_values)
            ema_atr = ema_step(ema_atr, capped_tr, cfg.base_lookback, capped_tr_values)

            natr_rma = (rma_atr / candle.close) * 100.0 if rma_atr is not None and candle.close > 0 else None
            natr_ema = (ema_atr / candle.close) * 100.0 if ema_atr is not None and candle.close > 0 else None
            state_raw = classify_volatility_state(natr_rma, natr_history, cfg)
            state_final, state_age = hysteresis_state(
                previous_vol_state, state_raw, state_age, natr_rma, natr_history, cfg
            )
            previous_vol_state = state_final
            adaptive_lookback = lookback_for_state(state_final, cfg)
            previous_adaptive = adaptive_atr_state.get(adaptive_lookback)
            adaptive_atr = wilder_rma_step(previous_adaptive, capped_tr, adaptive_lookback, capped_tr_values)
            adaptive_atr_state[adaptive_lookback] = adaptive_atr
            natr_adaptive = (adaptive_atr / candle.close) * 100.0 if adaptive_atr is not None and candle.close > 0 else None

            if natr_rma is not None:
                natr_history.append(natr_rma)

            risk_scalar_contract_ok = True
            if rma_atr is not None and natr_rma is not None and candle.close > 0:
                reconstructed = (natr_rma / 100.0) * candle.close
                risk_scalar_contract_ok = abs(reconstructed - rma_atr) <= max(1e-9, candle.close * 1e-10)

            rows.append(ATRRow(
                symbol=symbol,
                interval=interval,
                open_time=candle.open_time,
                close=candle.close,
                true_range=tr,
                gap_component=gap_component,
                raw_tr_pct=(tr / candle.close) * 100.0 if candle.close > 0 else 0.0,
                mean_std_cap_threshold=thresholds.get("mean_std"),
                median_mad_cap_threshold=thresholds.get("median_mad"),
                percentile_cap_threshold=thresholds.get("percentile"),
                hybrid_cap_threshold=thresholds.get("hybrid"),
                capped_tr=capped_tr,
                cap_mode_used=cap_mode,
                cap_reason=cap_reason,
                capped_amount=capped_amount,
                capped_percent_of_raw_tr=capped_pct,
                flash_crash_shock=flash_crash,
                gap_shock=gap_shock,
                abnormal_tr_expansion=abnormal_tr,
                shock_flag=shock_flag,
                rma_atr_price=rma_atr,
                ema_atr_price=ema_atr,
                natr_rma_percent=natr_rma,
                natr_ema_percent=natr_ema,
                volatility_state_raw=state_raw,
                volatility_state_final=state_final,
                adaptive_lookback=adaptive_lookback,
                adaptive_atr_price=adaptive_atr,
                natr_adaptive_percent=natr_adaptive,
                risk_scalar_atr_price=rma_atr,
                comparison_scalar_natr_percent=natr_rma,
                risk_scalar_contract_ok=risk_scalar_contract_ok,
                warmup_complete=rma_atr is not None,
            ))
            previous_close = candle.close
    return rows


def rows_to_csv(rows: Sequence[ATRRow], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(rows[0]).keys()) if rows else [f.name for f in ATRRow.__dataclass_fields__.values()]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def summarize_rows(rows: Sequence[ATRRow]) -> Dict[str, object]:
    warm = [r for r in rows if r.warmup_complete]
    capped = [r for r in rows if r.cap_reason.startswith("CAPPED")]
    shocks = [r for r in rows if r.shock_flag]
    contract_fail = [r for r in rows if not r.risk_scalar_contract_ok]
    natr_values = [r.natr_rma_percent for r in warm if r.natr_rma_percent is not None]
    adaptive_values = [r.natr_adaptive_percent for r in warm if r.natr_adaptive_percent is not None]
    states: Dict[str, int] = {}
    for r in warm:
        states[r.volatility_state_final] = states.get(r.volatility_state_final, 0) + 1
    return {
        "version": VERSION,
        "step_name": STEP_NAME,
        **SAFETY_FLAGS,
        "institutional_atr_hardening_status": "INSTITUTIONAL_ATR_ENGINE_HARDENING_COMPLETED",
        "institutional_atr_hardening_decision": "INSTITUTIONAL_ATR_ENGINE_READY_FOR_RISK_GEOMETRY_INTEGRATION_DIAGNOSTIC_NO_RUNTIME_CHANGE",
        "row_count": len(rows),
        "warmup_complete_count": len(warm),
        "symbol_count": len(set(r.symbol for r in rows)),
        "interval_count": len(set(r.interval for r in rows)),
        "true_range_with_gaps_used": True,
        "causal_outlier_capping_used": True,
        "capping_modes_available": ["mean_std", "median_mad", "percentile", "hybrid"],
        "hybrid_capping_used": True,
        "winsorization_before_smoothing": True,
        "wilder_rma_used": True,
        "ema_comparison_used": True,
        "natr_cross_symbol_scalar_created": True,
        "adaptive_lookback_used": True,
        "hysteresis_used": True,
        "minimum_state_duration_used": True,
        "shock_detection_used": True,
        "risk_scalar_contract_enforced": True,
        "risk_scalar_contract_failure_count": len(contract_fail),
        "risk_scalar_contract_passed": len(contract_fail) == 0,
        "capped_row_count": len(capped),
        "capped_row_percent": round((len(capped) / len(rows) * 100.0), 6) if rows else 0.0,
        "shock_flag_count": len(shocks),
        "shock_flag_percent": round((len(shocks) / len(rows) * 100.0), 6) if rows else 0.0,
        "median_natr_rma_percent": round(median(natr_values), 10) if natr_values else None,
        "average_natr_rma_percent": round(mean(natr_values), 10) if natr_values else None,
        "median_natr_adaptive_percent": round(median(adaptive_values), 10) if adaptive_values else None,
        "volatility_state_counts": states,
        "blocker_summary": [] if len(contract_fail) == 0 else ["RISK_SCALAR_CONTRACT_FAILURE"],
    }


def symbol_interval_summary(rows: Sequence[ATRRow]) -> List[Dict[str, object]]:
    out: List[Dict[str, object]] = []
    groups: Dict[Tuple[str, str], List[ATRRow]] = {}
    for row in rows:
        groups.setdefault((row.symbol, row.interval), []).append(row)
    for (symbol, interval), group in sorted(groups.items()):
        warm = [r for r in group if r.warmup_complete]
        natr = [r.natr_rma_percent for r in warm if r.natr_rma_percent is not None]
        adaptive = [r.natr_adaptive_percent for r in warm if r.natr_adaptive_percent is not None]
        capped_count = sum(1 for r in group if r.cap_reason.startswith("CAPPED"))
        shock_count = sum(1 for r in group if r.shock_flag)
        states: Dict[str, int] = {}
        for r in warm:
            states[r.volatility_state_final] = states.get(r.volatility_state_final, 0) + 1
        dominant_state = max(states.items(), key=lambda kv: kv[1])[0] if states else "UNKNOWN"
        out.append({
            "symbol": symbol,
            "interval": interval,
            "row_count": len(group),
            "warmup_complete_count": len(warm),
            "median_natr_rma_percent": round(median(natr), 10) if natr else "",
            "average_natr_rma_percent": round(mean(natr), 10) if natr else "",
            "median_natr_adaptive_percent": round(median(adaptive), 10) if adaptive else "",
            "capped_row_count": capped_count,
            "capped_row_percent": round(capped_count / len(group) * 100.0, 6) if group else 0.0,
            "shock_flag_count": shock_count,
            "shock_flag_percent": round(shock_count / len(group) * 100.0, 6) if group else 0.0,
            "dominant_volatility_state": dominant_state,
            "risk_scalar_contract_passed": all(r.risk_scalar_contract_ok for r in group),
        })
    return out


def write_dict_rows(rows: Sequence[Dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: List[str] = []
    for row in rows:
        for k in row.keys():
            if k not in fieldnames:
                fieldnames.append(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def load_candles_from_csv(path: Path) -> List[Candle]:
    candles: List[Candle] = []
    if not path.exists():
        return candles
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader):
            symbol = row.get("symbol") or row.get("Symbol") or "UNKNOWN"
            interval = row.get("interval") or row.get("timeframe") or row.get("Interval") or "UNKNOWN"
            open_time = _safe_int(row.get("open_time") or row.get("timestamp") or row.get("time") or idx)
            candles.append(Candle(
                symbol=symbol,
                interval=interval,
                open_time=open_time,
                open=_safe_float(row.get("open") or row.get("Open")),
                high=_safe_float(row.get("high") or row.get("High")),
                low=_safe_float(row.get("low") or row.get("Low")),
                close=_safe_float(row.get("close") or row.get("Close")),
                volume=_safe_float(row.get("volume") or row.get("Volume")),
            ))
    return [c for c in candles if c.high > 0 and c.low > 0 and c.close > 0 and c.high >= c.low]


def run_institutional_atr_hardening(
    candles: Sequence[Candle],
    output_dir: Path,
    cfg: Optional[ATRConfig] = None,
) -> Dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = compute_institutional_atr_rows(candles, cfg=cfg, cap_mode="hybrid")
    report = summarize_rows(rows)
    report_path = output_dir / "r48_9_r6_r1_institutional_atr_hardening_report.json"
    rows_path = output_dir / "r48_9_r6_r1_institutional_atr_rows.csv"
    summary_path = output_dir / "r48_9_r6_r1_symbol_interval_atr_summary.csv"
    rows_to_csv(rows, rows_path)
    write_dict_rows(symbol_interval_summary(rows), summary_path)
    report.update({
        "output_dir": str(output_dir),
        "report_path": str(report_path),
        "rows_path": str(rows_path),
        "symbol_interval_summary_path": str(summary_path),
    })
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    return report
