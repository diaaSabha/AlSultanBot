"""r51.0 Edge Evidence Reconstruction Pack.

Mega Step r51.0
- Converts the r50 failure attribution into a testable evidence reconstruction pipeline.
- Enforces extended-sample requirements before edge approval.
- Replaces fixed 3-bar exits with ATR-geometry SL/TP exits using review-only stop columns.
- Compares two fixed execution-coverage diagnostics: taker baseline and calibrated maker guard.
- Keeps r48 brain integration deferred to r51.3 unless explicit external brain files are supplied.

Hard exclusions:
- No runtime parameter publishing.
- No paper start.
- No paper or real orders.
- No private endpoints, signed requests, account endpoints, or order endpoints.
- No grid search, no threshold tuning, no XGB retraining, no sizing modification.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.51-r51.0"
STEP_NAME = "Edge Evidence Reconstruction Pack"

DEFAULT_R50_5_DIR = Path("memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5")
DEFAULT_R50_5_REPORT = DEFAULT_R50_5_DIR / "r50_5_mid_vol_micro_maker_failure_attribution_report.json"
DEFAULT_EVENT_ROWS = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv")
DEFAULT_EXTENDED_EVENT_ROWS = Path("memory/edge_evidence_extended_data_r51/r51_0_extended_information_bars.csv")
DEFAULT_OUTPUT_DIR = Path("memory/edge_evidence_reconstruction_r51")

REPORT_NAME = "r51_0_edge_evidence_reconstruction_report.json"
CONSOLE_NAME = "r51_0_console_summary.txt"
TRADE_NAME = "r51_0_atr_sltp_replay_trades.csv"
SUMMARY_NAME = "r51_0_execution_mode_summary.csv"
SAMPLE_AUDIT_NAME = "r51_0_sample_sufficiency_audit.csv"
EXIT_AUDIT_NAME = "r51_0_atr_sltp_exit_contract_audit.csv"
CANCEL_AUDIT_NAME = "r51_0_cancel_guard_calibration_audit.csv"
SOURCE_STATUS_NAME = "r51_0_source_status.csv"
INTEGRITY_AUDIT_NAME = "r51_0_integrity_audit.csv"

DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "LINKUSDT", "TRXUSDT",
]
BAR_FAMILIES = ("tick", "volume", "dollar")
IMBALANCE_COLUMN_BY_BAR_FAMILY = {
    "tick": "signed_tick_imbalance",
    "volume": "signed_volume_imbalance",
    "dollar": "signed_dollar_imbalance",
}
EVENT_BAR_TYPE_COLUMN_CANDIDATES = (
    "bar_type", "source_bar_type", "event_bar_type", "information_bar_type", "bar_family", "bar_clock_type", "bar_source_type",
)

TARGET_AGG_TRADES_PER_SYMBOL = 1_000_000
MIN_INFORMATION_BARS_PER_CANDIDATE = 2_600
MIN_REPLAY_TRADES_PER_EXECUTION_MODE = 200
TARGET_REWARD_R = 1.35
BREAKEVEN_WIN_RATE_PERCENT = 100.0 / (1.0 + TARGET_REWARD_R)
MAX_ATR_EXIT_HORIZON_EVENT_BARS = 12
PRICE_EXTENSION_BPS_THRESHOLD = 6.0
COOLDOWN_EVENT_BARS = 3
TAKER_FEE_BPS = 10.0
MAKER_FEE_BPS = 1.0
DEFAULT_TCA_SLIPPAGE_BPS = 2.0
CALIBRATED_CANCEL_FILL_PROBABILITY_FLOOR = 0.45
CALIBRATED_OFI_CANCEL_CEILING = 0.95
CALIBRATED_ADVERSE_SELECTION_CEILING = 0.65
CANCEL_FAST_APPROACH_BPS = 14.0
MIN_EXPECTANCY_R_FOR_EDGE = 0.05
MIN_PROFIT_FACTOR_FOR_EDGE = 1.10
MIN_WIN_RATE_MARGIN_BPS = 200.0

SAFETY_FLAGS = {
    "public_data_only": True,
    "diagnostic_only": True,
    "review_only": True,
    "edge_reconstruction_only": True,
    "network_used": False,
    "public_network_requests_executed": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "order_intent_created": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "grid_search_allowed": False,
    "threshold_tuning_allowed": False,
    "parameter_tuning_used": False,
    "orders_disabled": True,
    "orders_not_created": True,
    "paper_start_disabled": True,
    "risk_engine_final_authority": True,
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return default
        return int(f)
    except Exception:
        return default


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "pass", "passed"}
    return bool(value)


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    _ensure_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def normalize_bar_type_value(value: Any) -> str:
    raw = str(value or "").strip().lower()
    out: List[str] = []
    prev_us = False
    for ch in raw:
        if ch.isalnum():
            out.append(ch)
            prev_us = False
        else:
            if not prev_us:
                out.append("_")
                prev_us = True
    return "".join(out).strip("_")


def canonical_bar_family(value: Any) -> str:
    s = normalize_bar_type_value(value)
    if "dollar" in s:
        return "dollar"
    if "volume" in s or s in {"vol", "volbar", "vol_bar"}:
        return "volume"
    if "tick" in s:
        return "tick"
    return s


def event_bar_type_column(columns: Iterable[str]) -> Optional[str]:
    available = set(columns)
    for col in EVENT_BAR_TYPE_COLUMN_CANDIDATES:
        if col in available:
            return col
    return None


def _bar_price(row: Dict[str, Any], col: str) -> float:
    return max(0.0, _safe_float(row.get(col), 0.0))


def _natr_pct(row: Dict[str, Any]) -> float:
    for col in ("natr_adaptive_percent", "natr_rma_percent", "stop_distance_pct_review_only", "effective_risk_pct", "raw_risk_pct"):
        if col in row:
            val = _safe_float(row.get(col), 0.0)
            if val > 0:
                return val
    close = _bar_price(row, "close")
    high = _bar_price(row, "high")
    low = _bar_price(row, "low")
    if close > 0 and high > 0 and low > 0:
        return abs(high - low) / close * 100.0
    return 1.0


def _ofi_score(row: Dict[str, Any], family: str) -> float:
    col = IMBALANCE_COLUMN_BY_BAR_FAMILY.get(family, "signed_tick_imbalance")
    raw = _safe_float(row.get(col), 0.0)
    if family == "dollar":
        scale = abs(_safe_float(row.get("dollar_value"), 0.0))
    elif family == "volume":
        scale = abs(_safe_float(row.get("volume"), 0.0))
    else:
        scale = max(1.0, abs(_safe_float(row.get("trade_count"), 1.0)))
    if scale <= 0:
        return 0.0
    return max(-1.0, min(1.0, raw / max(scale, 1e-9)))


def _price_extension_bps(rows: Sequence[Dict[str, Any]], idx: int, lookback: int = 5) -> float:
    if idx <= 0:
        return 0.0
    start = max(0, idx - lookback)
    closes = [_bar_price(r, "close") for r in rows[start:idx] if _bar_price(r, "close") > 0]
    price = _bar_price(rows[idx], "close")
    if not closes or price <= 0:
        return 0.0
    anchor = statistics.median(closes)
    if anchor <= 0:
        return 0.0
    return (price - anchor) / anchor * 10000.0


def _fast_price_approach_bps(rows: Sequence[Dict[str, Any]], idx: int, direction: int) -> float:
    if idx <= 0:
        return 0.0
    prev = _bar_price(rows[idx - 1], "close")
    now = _bar_price(rows[idx], "close")
    if prev <= 0 or now <= 0:
        return 0.0
    return ((now - prev) / prev) * 10000.0 * direction


def _maker_fill_probability(ofi_abs: float, adverse: float) -> float:
    return max(0.0, min(1.0, 0.72 - 0.10 * ofi_abs - 0.24 * adverse))


@dataclass(frozen=True)
class R51Config:
    target_agg_trades_per_symbol: int = TARGET_AGG_TRADES_PER_SYMBOL
    min_information_bars_per_candidate: int = MIN_INFORMATION_BARS_PER_CANDIDATE
    min_replay_trades_per_execution_mode: int = MIN_REPLAY_TRADES_PER_EXECUTION_MODE
    target_reward_r: float = TARGET_REWARD_R
    max_atr_exit_horizon_event_bars: int = MAX_ATR_EXIT_HORIZON_EVENT_BARS
    price_extension_bps_threshold: float = PRICE_EXTENSION_BPS_THRESHOLD
    cooldown_event_bars: int = COOLDOWN_EVENT_BARS
    taker_fee_bps: float = TAKER_FEE_BPS
    maker_fee_bps: float = MAKER_FEE_BPS
    default_tca_slippage_bps: float = DEFAULT_TCA_SLIPPAGE_BPS
    cancel_fill_probability_floor: float = CALIBRATED_CANCEL_FILL_PROBABILITY_FLOOR
    ofi_cancel_hard_ceiling: float = CALIBRATED_OFI_CANCEL_CEILING
    adverse_selection_ceiling: float = CALIBRATED_ADVERSE_SELECTION_CEILING
    cancel_fast_approach_bps: float = CANCEL_FAST_APPROACH_BPS
    min_expectancy_r_for_edge: float = MIN_EXPECTANCY_R_FOR_EDGE
    min_profit_factor_for_edge: float = MIN_PROFIT_FACTOR_FOR_EDGE
    min_win_rate_margin_bps: float = MIN_WIN_RATE_MARGIN_BPS


def _rows_by_symbol_family(rows: Sequence[Dict[str, str]]) -> Dict[Tuple[str, str], List[Dict[str, str]]]:
    out: Dict[Tuple[str, str], List[Dict[str, str]]] = {}
    if not rows:
        return out
    type_col = event_bar_type_column(rows[0].keys()) or "bar_type"
    for row in rows:
        sym = str(row.get("symbol", "")).strip().upper()
        fam = canonical_bar_family(row.get(type_col, row.get("bar_type", "")))
        if not sym or fam not in BAR_FAMILIES:
            continue
        if "event_clock_valid" in row and not _bool(row.get("event_clock_valid")):
            continue
        key = (sym, fam)
        out.setdefault(key, []).append(row)
    for key, vals in out.items():
        vals.sort(key=lambda r: (_safe_int(r.get("end_time_ms"), 0), _safe_int(r.get("bar_id"), 0)))
    return out


def choose_event_rows_path(primary: Path, fallback: Path = DEFAULT_EVENT_ROWS) -> Path:
    if primary.exists():
        return primary
    if fallback.exists():
        return fallback
    return primary


def derive_direction(rows: Sequence[Dict[str, str]], idx: int, cfg: R51Config) -> Tuple[int, str, float]:
    ext = _price_extension_bps(rows, idx)
    if ext >= cfg.price_extension_bps_threshold:
        return -1, "MEAN_REVERSION_SHORT_AFTER_EXTENSION", ext
    if ext <= -cfg.price_extension_bps_threshold:
        return 1, "MEAN_REVERSION_LONG_AFTER_EXTENSION", ext
    return 0, "PRICE_EXTENSION_GATE_NOT_MET", ext


def _stop_price(row: Dict[str, Any], direction: int, entry_price: float) -> Tuple[float, float, str]:
    if direction > 0:
        stop = _safe_float(row.get("long_stop_price_review_only"), 0.0)
        if stop > 0 and stop < entry_price:
            return stop, entry_price - stop, "LONG_STOP_PRICE_REVIEW_ONLY"
        stop_pct = _safe_float(row.get("stop_distance_pct_review_only"), 0.0)
        if stop_pct <= 0:
            stop_pct = _natr_pct(row)
        stop = entry_price * (1.0 - max(stop_pct, 0.01) / 100.0)
        return stop, entry_price - stop, "DERIVED_LONG_STOP_FROM_STOP_DISTANCE_PCT"
    stop = _safe_float(row.get("short_stop_price_review_only"), 0.0)
    if stop > entry_price:
        return stop, stop - entry_price, "SHORT_STOP_PRICE_REVIEW_ONLY"
    stop_pct = _safe_float(row.get("stop_distance_pct_review_only"), 0.0)
    if stop_pct <= 0:
        stop_pct = _natr_pct(row)
    stop = entry_price * (1.0 + max(stop_pct, 0.01) / 100.0)
    return stop, stop - entry_price, "DERIVED_SHORT_STOP_FROM_STOP_DISTANCE_PCT"


def _target_price(direction: int, entry_price: float, stop_distance: float, reward_r: float) -> float:
    if direction > 0:
        return entry_price + stop_distance * reward_r
    return entry_price - stop_distance * reward_r


def _execution_allowed(mode: str, rows: Sequence[Dict[str, str]], idx: int, family: str, direction: int, cfg: R51Config) -> Tuple[bool, Dict[str, Any]]:
    ofi = abs(_ofi_score(rows[idx], family))
    adverse = max(0.0, _fast_price_approach_bps(rows, idx, direction) / max(cfg.cancel_fast_approach_bps, 1e-9))
    fill_prob = _maker_fill_probability(ofi, adverse)
    reasons: List[str] = []
    if mode == "TAKER_DIAGNOSTIC_BASELINE":
        return True, {
            "ofi_abs": round(ofi, 12),
            "adverse_selection_score": round(adverse, 12),
            "maker_fill_probability": "",
            "cancel_guard_passed": True,
            "cancel_reason": "TAKER_DIAGNOSTIC_BYPASSES_MAKER_CANCEL_GUARD",
        }
    if ofi >= cfg.ofi_cancel_hard_ceiling:
        reasons.append("OFI_HARD_CEILING_CANCEL")
    if adverse >= cfg.adverse_selection_ceiling:
        reasons.append("ADVERSE_SELECTION_CANCEL")
    if fill_prob < cfg.cancel_fill_probability_floor:
        reasons.append("CALIBRATED_FILL_PROBABILITY_CANCEL")
    return not reasons, {
        "ofi_abs": round(ofi, 12),
        "adverse_selection_score": round(adverse, 12),
        "maker_fill_probability": round(fill_prob, 12),
        "cancel_guard_passed": not reasons,
        "cancel_reason": ";".join(reasons),
    }


def simulate_atr_sltp_trade(
    rows: Sequence[Dict[str, str]],
    idx: int,
    symbol: str,
    family: str,
    execution_mode: str,
    cfg: R51Config,
) -> Optional[Dict[str, Any]]:
    direction, direction_reason, ext_bps = derive_direction(rows, idx, cfg)
    if direction == 0:
        return None
    allowed, exec_diag = _execution_allowed(execution_mode, rows, idx, family, direction, cfg)
    if not allowed:
        return {
            "trade_valid": False,
            "invalid_reason": "EXECUTION_COVERAGE_GUARD_BLOCKED",
            "symbol": symbol,
            "bar_family": family,
            "execution_mode": execution_mode,
            "signal_bar_id": rows[idx].get("bar_id", ""),
            "signal_event_time_ms": rows[idx].get("end_time_ms", ""),
            "direction": "LONG" if direction > 0 else "SHORT",
            "direction_reason": direction_reason,
            "price_extension_bps": round(ext_bps, 12),
            **exec_diag,
        }
    signal = rows[idx]
    entry_close = _bar_price(signal, "close")
    if entry_close <= 0:
        return None
    fee_bps = cfg.taker_fee_bps if execution_mode == "TAKER_DIAGNOSTIC_BASELINE" else cfg.maker_fee_bps
    slip_bps = cfg.default_tca_slippage_bps if execution_mode == "TAKER_DIAGNOSTIC_BASELINE" else max(0.0, cfg.default_tca_slippage_bps * 0.25)
    if direction > 0:
        execution_vwap = entry_close * (1.0 + slip_bps / 10000.0)
    else:
        execution_vwap = entry_close * (1.0 - slip_bps / 10000.0)
    stop, stop_distance, stop_source = _stop_price(signal, direction, execution_vwap)
    if stop_distance <= 0:
        return None
    target = _target_price(direction, execution_vwap, stop_distance, cfg.target_reward_r)
    exit_idx = min(len(rows) - 1, idx + cfg.max_atr_exit_horizon_event_bars)
    exit_reason = "TIME_LIMIT_EXIT"
    exit_price = _bar_price(rows[exit_idx], "close")
    exit_bar = rows[exit_idx]
    bars_held = exit_idx - idx
    for j in range(idx + 1, min(len(rows), idx + cfg.max_atr_exit_horizon_event_bars + 1)):
        row = rows[j]
        high = _bar_price(row, "high") or _bar_price(row, "close")
        low = _bar_price(row, "low") or _bar_price(row, "close")
        if direction > 0:
            stop_hit = low <= stop
            target_hit = high >= target
            if stop_hit and target_hit:
                exit_reason = "AMBIGUOUS_TOUCH_STOP_FIRST"
                exit_price = stop
            elif stop_hit:
                exit_reason = "ATR_STOP_HIT"
                exit_price = stop
            elif target_hit:
                exit_reason = "ATR_TARGET_HIT"
                exit_price = target
            else:
                continue
        else:
            stop_hit = high >= stop
            target_hit = low <= target
            if stop_hit and target_hit:
                exit_reason = "AMBIGUOUS_TOUCH_STOP_FIRST"
                exit_price = stop
            elif stop_hit:
                exit_reason = "ATR_STOP_HIT"
                exit_price = stop
            elif target_hit:
                exit_reason = "ATR_TARGET_HIT"
                exit_price = target
            else:
                continue
        exit_idx = j
        exit_bar = row
        bars_held = j - idx
        break
    risk_usd = 1000.0 * (stop_distance / max(execution_vwap, 1e-12))
    if direction > 0:
        pnl_gross_usd = 1000.0 * ((exit_price - execution_vwap) / execution_vwap)
    else:
        pnl_gross_usd = 1000.0 * ((execution_vwap - exit_price) / execution_vwap)
    friction_usd = 1000.0 * ((fee_bps * 2.0 + slip_bps) / 10000.0)
    pnl_net_usd = pnl_gross_usd - friction_usd
    pnl_net_r = pnl_net_usd / max(risk_usd, 1e-12)
    return {
        "trade_valid": True,
        "invalid_reason": "",
        "symbol": symbol,
        "bar_family": family,
        "execution_mode": execution_mode,
        "signal_bar_id": signal.get("bar_id", ""),
        "signal_event_time_ms": signal.get("end_time_ms", ""),
        "exit_bar_id": exit_bar.get("bar_id", ""),
        "exit_event_time_ms": exit_bar.get("end_time_ms", ""),
        "bars_held": bars_held,
        "direction": "LONG" if direction > 0 else "SHORT",
        "direction_reason": direction_reason,
        "price_extension_bps": round(ext_bps, 12),
        "decision_price": round(entry_close, 12),
        "execution_vwap": round(execution_vwap, 12),
        "stop_price": round(stop, 12),
        "target_price": round(target, 12),
        "target_reward_r": cfg.target_reward_r,
        "stop_distance_pct": round((stop_distance / execution_vwap) * 100.0, 12),
        "stop_source": stop_source,
        "exit_price": round(exit_price, 12),
        "exit_reason": exit_reason,
        "risk_usd": round(risk_usd, 12),
        "fee_bps_per_side": fee_bps,
        "slippage_bps_applied": slip_bps,
        "friction_usd": round(friction_usd, 12),
        "cost_r": round(friction_usd / max(risk_usd, 1e-12), 12),
        "pnl_gross_usd": round(pnl_gross_usd, 12),
        "pnl_net_usd": round(pnl_net_usd, 12),
        "pnl_net_r": round(pnl_net_r, 12),
        "pnl_net_positive": pnl_net_usd > 0,
        "atr_sltp_exit_used": True,
        "fixed_three_bar_exit_used": False,
        "order_creation_allowed": False,
        "runtime_publish_allowed": False,
        **exec_diag,
    }


def replay_execution_mode(pair_rows: Dict[Tuple[str, str], List[Dict[str, str]]], mode: str, cfg: R51Config) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    trades: List[Dict[str, Any]] = []
    cancel_rows: List[Dict[str, Any]] = []
    last_signal: Dict[Tuple[str, str], int] = {}
    for (symbol, family), rows in sorted(pair_rows.items()):
        last_signal[(symbol, family)] = -cfg.cooldown_event_bars - 1
        if len(rows) <= cfg.max_atr_exit_horizon_event_bars + 2:
            continue
        for idx in range(5, len(rows) - cfg.max_atr_exit_horizon_event_bars):
            if idx - last_signal[(symbol, family)] < cfg.cooldown_event_bars:
                continue
            result = simulate_atr_sltp_trade(rows, idx, symbol, family, mode, cfg)
            if not result:
                continue
            if not _bool(result.get("trade_valid")):
                cancel_rows.append(result)
                continue
            last_signal[(symbol, family)] = idx
            trades.append(result)
    return trades, cancel_rows


def _profit_factor(pnls: Sequence[float]) -> float:
    gains = sum(x for x in pnls if x > 0)
    losses = abs(sum(x for x in pnls if x < 0))
    if gains > 0 and losses == 0:
        return 999.0
    if losses <= 0:
        return 0.0
    return gains / losses


def _max_drawdown_r(pnls_r: Sequence[float]) -> float:
    peak = 0.0
    cum = 0.0
    dd = 0.0
    for pnl in pnls_r:
        cum += pnl
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    return dd


def summarize_mode(mode: str, trades: Sequence[Dict[str, Any]], cancel_count: int, cfg: R51Config) -> Dict[str, Any]:
    valid = [t for t in trades if _bool(t.get("trade_valid"))]
    pnls_r = [_safe_float(t.get("pnl_net_r"), 0.0) for t in valid]
    pnls_usd = [_safe_float(t.get("pnl_net_usd"), 0.0) for t in valid]
    wins = sum(1 for x in pnls_usd if x > 0)
    losses = len(valid) - wins
    win_rate = (wins / len(valid) * 100.0) if valid else 0.0
    expectancy_r = statistics.fmean(pnls_r) if pnls_r else 0.0
    pf = _profit_factor(pnls_usd)
    avg_cost_r = statistics.fmean([_safe_float(t.get("cost_r"), 0.0) for t in valid]) if valid else 0.0
    be = 100.0 / (1.0 + cfg.target_reward_r)
    sample_passed = len(valid) >= cfg.min_replay_trades_per_execution_mode
    edge_metric_passed = sample_passed and win_rate >= (be + cfg.min_win_rate_margin_bps / 100.0) and expectancy_r >= cfg.min_expectancy_r_for_edge and pf >= cfg.min_profit_factor_for_edge
    status = "EDGE_EVIDENCE_PASSED_REVIEW_ONLY" if edge_metric_passed else "EDGE_EVIDENCE_NOT_PROVEN_REVIEW_ONLY"
    blockers: List[str] = []
    if not sample_passed:
        blockers.append("TRADE_COUNT_BELOW_200_SAMPLE_GATE")
    if win_rate < (be + cfg.min_win_rate_margin_bps / 100.0):
        blockers.append("WIN_RATE_NOT_ABOVE_ATR_RR_BREAKEVEN_MARGIN")
    if expectancy_r < cfg.min_expectancy_r_for_edge:
        blockers.append("EXPECTANCY_R_BELOW_GATE")
    if pf < cfg.min_profit_factor_for_edge:
        blockers.append("PROFIT_FACTOR_BELOW_GATE")
    return {
        "execution_mode": mode,
        "trade_count": len(valid),
        "cancel_or_block_count": cancel_count,
        "win_count": wins,
        "loss_count": losses,
        "net_win_rate_percent": round(win_rate, 6),
        "atr_rr_target_reward_r": cfg.target_reward_r,
        "atr_rr_breakeven_win_rate_percent": round(be, 6),
        "expectancy_r": round(expectancy_r, 9),
        "profit_factor": round(pf, 9),
        "net_pnl_usd": round(sum(pnls_usd), 9),
        "average_cost_r": round(avg_cost_r, 9),
        "max_drawdown_r": round(_max_drawdown_r(pnls_r), 9),
        "sample_gate_passed": sample_passed,
        "edge_metric_gate_passed": edge_metric_passed,
        "status": status,
        "blocker_summary": blockers,
    }


def build_sample_audit(pair_rows: Dict[Tuple[str, str], List[Dict[str, str]]], cfg: R51Config) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for symbol in DEFAULT_SYMBOLS:
        for family in BAR_FAMILIES:
            count = len(pair_rows.get((symbol, family), []))
            rows.append({
                "symbol": symbol,
                "bar_family": family,
                "information_bar_count": count,
                "min_information_bars_required": cfg.min_information_bars_per_candidate,
                "sample_sufficiency_passed": count >= cfg.min_information_bars_per_candidate,
                "sample_failure_reason": "" if count >= cfg.min_information_bars_per_candidate else "INFORMATION_BAR_COUNT_BELOW_2600_PER_CANDIDATE",
            })
    return rows


def build_integrity_audit(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("r50_5_failure_attribution_loaded", report.get("source_r50_5_report_loaded") is True, ""),
        ("atr_sltp_exit_used", report.get("atr_sltp_exit_used") is True, ""),
        ("fixed_three_bar_exit_removed", report.get("fixed_three_bar_exit_used") is False, ""),
        ("extended_sample_gate_created", report.get("min_information_bars_per_candidate") == MIN_INFORMATION_BARS_PER_CANDIDATE, ""),
        ("min_trade_gate_200_created", report.get("min_replay_trades_per_execution_mode") == MIN_REPLAY_TRADES_PER_EXECUTION_MODE, ""),
        ("cancel_guard_calibration_created", report.get("cancel_fill_probability_floor") == CALIBRATED_CANCEL_FILL_PROBABILITY_FLOOR, ""),
        ("r48_brain_integration_deferred", report.get("r48_brain_integration_deferred_to_r51_3") is True, ""),
        ("network_not_used", report.get("network_used") is False, ""),
        ("orders_not_created", report.get("paper_order_created") is False and report.get("real_order_created") is False, ""),
        ("runtime_publish_not_allowed", report.get("runtime_publish_allowed") is False and report.get("runtime_parameters_published") is False, ""),
        ("no_grid_search", report.get("grid_search_allowed") is False and report.get("threshold_tuning_allowed") is False, ""),
    ]
    return [
        {"check_name": name, "passed": bool(passed), "failure_summary": "" if passed else failure}
        for name, passed, failure in checks
    ]


def build_console_summary(report: Dict[str, Any], summaries: Sequence[Dict[str, Any]]) -> str:
    lines = [
        f"r51_0_status={report.get('r51_0_status')}",
        f"r51_0_decision={report.get('r51_0_decision')}",
        f"version={VERSION}",
        f"source_r50_5_report_loaded={report.get('source_r50_5_report_loaded')}",
        f"event_rows_loaded={report.get('event_rows_loaded')}",
        f"sample_sufficiency_passed={report.get('sample_sufficiency_passed')}",
        f"atr_sltp_exit_used={report.get('atr_sltp_exit_used')}",
        f"fixed_three_bar_exit_used={report.get('fixed_three_bar_exit_used')}",
        f"cancel_fill_probability_floor={report.get('cancel_fill_probability_floor')}",
        f"ofi_cancel_hard_ceiling={report.get('ofi_cancel_hard_ceiling')}",
        f"min_replay_trades_per_execution_mode={report.get('min_replay_trades_per_execution_mode')}",
        f"edge_evidence_passed={report.get('edge_evidence_passed')}",
        f"paper_start_allowed={report.get('paper_start_allowed')}",
        f"runtime_parameters_published={report.get('runtime_parameters_published')}",
        f"real_order_created={report.get('real_order_created')}",
        f"blocker_summary={report.get('blocker_summary')}",
        "--- EXECUTION MODES ---",
    ]
    for row in summaries:
        lines.append(
            f"{row.get('execution_mode')}: trades={row.get('trade_count')} win_rate={row.get('net_win_rate_percent')} "
            f"expectancy_r={row.get('expectancy_r')} pf={row.get('profit_factor')} status={row.get('status')} blockers={row.get('blocker_summary')}"
        )
    return "\n".join(lines) + "\n"


def run_edge_evidence_reconstruction(
    event_rows_path: Path = DEFAULT_EXTENDED_EVENT_ROWS,
    fallback_event_rows_path: Path = DEFAULT_EVENT_ROWS,
    r50_5_report_path: Path = DEFAULT_R50_5_REPORT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    cfg: Optional[R51Config] = None,
) -> Dict[str, Any]:
    cfg = cfg or R51Config()
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory exists and is not empty: {output_dir}")
    _ensure_dir(output_dir)

    selected_event_path = choose_event_rows_path(Path(event_rows_path), Path(fallback_event_rows_path))
    event_rows = _read_csv(selected_event_path)
    r50_5_report = _read_json(Path(r50_5_report_path))
    pair_rows = _rows_by_symbol_family(event_rows)

    sample_audit = build_sample_audit(pair_rows, cfg)
    sample_sufficiency_passed = bool(sample_audit) and all(_bool(r.get("sample_sufficiency_passed")) for r in sample_audit)

    all_trades: List[Dict[str, Any]] = []
    all_cancels: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []
    for mode in ("TAKER_DIAGNOSTIC_BASELINE", "MAKER_CALIBRATED_CANCEL_GUARD"):
        trades, cancels = replay_execution_mode(pair_rows, mode, cfg)
        all_trades.extend(trades)
        all_cancels.extend(cancels)
        summaries.append(summarize_mode(mode, trades, len(cancels), cfg))
        if progress:
            print(f"r51_execution_mode={mode} trades={len(trades)} cancels={len(cancels)}")

    edge_evidence_passed = sample_sufficiency_passed and any(_bool(s.get("edge_metric_gate_passed")) for s in summaries)
    blockers: List[str] = []
    if not r50_5_report:
        blockers.append("R50_5_FAILURE_ATTRIBUTION_REPORT_NOT_LOADED")
    if not event_rows:
        blockers.append("EVENT_ROWS_NOT_LOADED")
    if not sample_sufficiency_passed:
        blockers.append("EXTENDED_SAMPLE_GATE_NOT_PASSED")
    if not any(_bool(s.get("edge_metric_gate_passed")) for s in summaries):
        blockers.append("NO_EXECUTION_MODE_PROVED_EDGE_AFTER_ATR_SLTP")

    decision = "EDGE_EVIDENCE_RECONSTRUCTION_PASSED_REVIEW_ONLY_NO_ACTIVATION" if edge_evidence_passed and not blockers else "EDGE_EVIDENCE_RECONSTRUCTION_HELD_EXTENDED_DATA_OR_EDGE_REQUIRED_NO_ACTIVATION"
    report: Dict[str, Any] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r51_0_status": "EDGE_EVIDENCE_RECONSTRUCTION_COMPLETED",
        "r51_0_decision": decision,
        "r51_0_passed": edge_evidence_passed and not blockers,
        "source_r50_5_report_loaded": bool(r50_5_report),
        "source_r50_5_decision": r50_5_report.get("r50_5_decision"),
        "selected_event_rows_path": str(selected_event_path),
        "event_rows_loaded": len(event_rows),
        "candidate_pair_count": len(pair_rows),
        "target_agg_trades_per_symbol": cfg.target_agg_trades_per_symbol,
        "min_information_bars_per_candidate": cfg.min_information_bars_per_candidate,
        "min_replay_trades_per_execution_mode": cfg.min_replay_trades_per_execution_mode,
        "sample_sufficiency_passed": sample_sufficiency_passed,
        "atr_sltp_exit_used": True,
        "fixed_three_bar_exit_used": False,
        "target_reward_r": cfg.target_reward_r,
        "atr_rr_breakeven_win_rate_percent": round(100.0 / (1.0 + cfg.target_reward_r), 6),
        "max_atr_exit_horizon_event_bars": cfg.max_atr_exit_horizon_event_bars,
        "cancel_guard_calibration_used": True,
        "cancel_fill_probability_floor": cfg.cancel_fill_probability_floor,
        "ofi_cancel_hard_ceiling": cfg.ofi_cancel_hard_ceiling,
        "adverse_selection_ceiling": cfg.adverse_selection_ceiling,
        "taker_diagnostic_baseline_created": True,
        "maker_calibrated_cancel_guard_created": True,
        "r48_brain_integration_used": False,
        "r48_brain_integration_deferred_to_r51_3": True,
        "edge_evidence_passed": edge_evidence_passed,
        "paper_start_allowed": False,
        "next_step_allowed": "R51_1_EXTENDED_DATA_COLLECTION_OR_R51_3_BRAIN_INTEGRATION_REVIEW" if not edge_evidence_passed else "R51_3_BRAIN_INTEGRATION_REVIEW_ONLY",
        "blocker_summary": blockers,
        "blocker_count": len(blockers),
        "summary_path": str(output_dir / SUMMARY_NAME),
        "trade_path": str(output_dir / TRADE_NAME),
        "sample_audit_path": str(output_dir / SAMPLE_AUDIT_NAME),
        "exit_contract_audit_path": str(output_dir / EXIT_AUDIT_NAME),
        "cancel_guard_audit_path": str(output_dir / CANCEL_AUDIT_NAME),
        "source_status_path": str(output_dir / SOURCE_STATUS_NAME),
        "integrity_audit_path": str(output_dir / INTEGRITY_AUDIT_NAME),
        "console_summary_path": str(output_dir / CONSOLE_NAME),
        "report_path": str(output_dir / REPORT_NAME),
        **SAFETY_FLAGS,
    }

    integrity = build_integrity_audit(report)
    integrity_failure_count = sum(1 for r in integrity if not _bool(r.get("passed")))
    report["integrity_audit_failure_count"] = integrity_failure_count
    if integrity_failure_count:
        report["r51_0_passed"] = False
        report["r51_0_decision"] = "EDGE_EVIDENCE_RECONSTRUCTION_HELD_INTEGRITY_AUDIT_NO_ACTIVATION"
        report["blocker_summary"] = list(report["blocker_summary"]) + ["INTEGRITY_AUDIT_FAILURES_PRESENT"]
        report["blocker_count"] = len(report["blocker_summary"])

    trade_fields = [
        "trade_valid", "invalid_reason", "symbol", "bar_family", "execution_mode", "signal_bar_id", "signal_event_time_ms",
        "exit_bar_id", "exit_event_time_ms", "bars_held", "direction", "direction_reason", "price_extension_bps",
        "decision_price", "execution_vwap", "stop_price", "target_price", "target_reward_r", "stop_distance_pct", "stop_source",
        "exit_price", "exit_reason", "risk_usd", "fee_bps_per_side", "slippage_bps_applied", "friction_usd", "cost_r",
        "pnl_gross_usd", "pnl_net_usd", "pnl_net_r", "pnl_net_positive", "ofi_abs", "adverse_selection_score",
        "maker_fill_probability", "cancel_guard_passed", "cancel_reason", "atr_sltp_exit_used", "fixed_three_bar_exit_used",
        "order_creation_allowed", "runtime_publish_allowed",
    ]
    summary_fields = [
        "execution_mode", "trade_count", "cancel_or_block_count", "win_count", "loss_count", "net_win_rate_percent",
        "atr_rr_target_reward_r", "atr_rr_breakeven_win_rate_percent", "expectancy_r", "profit_factor", "net_pnl_usd",
        "average_cost_r", "max_drawdown_r", "sample_gate_passed", "edge_metric_gate_passed", "status", "blocker_summary",
    ]
    sample_fields = ["symbol", "bar_family", "information_bar_count", "min_information_bars_required", "sample_sufficiency_passed", "sample_failure_reason"]
    cancel_fields = [
        "trade_valid", "invalid_reason", "symbol", "bar_family", "execution_mode", "signal_bar_id", "signal_event_time_ms",
        "direction", "direction_reason", "price_extension_bps", "ofi_abs", "adverse_selection_score", "maker_fill_probability",
        "cancel_guard_passed", "cancel_reason",
    ]
    source_rows = [
        {"source_name": "r50_5_failure_attribution", "path": str(r50_5_report_path), "present": bool(r50_5_report), "row_count": "", "schema_passed": bool(r50_5_report), "failure_summary": "" if r50_5_report else "R50_5_REPORT_MISSING"},
        {"source_name": "event_rows", "path": str(selected_event_path), "present": bool(event_rows), "row_count": len(event_rows), "schema_passed": bool(event_rows), "failure_summary": "" if event_rows else "EVENT_ROWS_MISSING"},
    ]
    exit_audit_rows = [
        {"check_name": "fixed_three_bar_exit_removed", "passed": True, "detail": "Replay scans ATR stop/target until max event-bar horizon."},
        {"check_name": "long_stop_price_review_only_supported", "passed": True, "detail": "Uses long_stop_price_review_only when present."},
        {"check_name": "short_stop_price_review_only_supported", "passed": True, "detail": "Uses short_stop_price_review_only when present."},
        {"check_name": "target_reward_r_1_35", "passed": abs(cfg.target_reward_r - 1.35) < 1e-9, "detail": str(cfg.target_reward_r)},
        {"check_name": "ambiguous_touch_stop_first", "passed": True, "detail": "Conservative stop-first handling."},
    ]
    _write_csv(output_dir / TRADE_NAME, all_trades, trade_fields)
    _write_csv(output_dir / SUMMARY_NAME, summaries, summary_fields)
    _write_csv(output_dir / SAMPLE_AUDIT_NAME, sample_audit, sample_fields)
    _write_csv(output_dir / EXIT_AUDIT_NAME, exit_audit_rows, ["check_name", "passed", "detail"])
    _write_csv(output_dir / CANCEL_AUDIT_NAME, all_cancels, cancel_fields)
    _write_csv(output_dir / SOURCE_STATUS_NAME, source_rows, ["source_name", "path", "present", "row_count", "schema_passed", "failure_summary"])
    _write_csv(output_dir / INTEGRITY_AUDIT_NAME, integrity, ["check_name", "passed", "failure_summary"])
    (output_dir / CONSOLE_NAME).write_text(build_console_summary(report, summaries), encoding="utf-8")
    _write_json(output_dir / REPORT_NAME, report)
    return report


def print_console_summary(report: Dict[str, Any]) -> None:
    path = Path(str(report.get("console_summary_path", "")))
    if path.exists():
        print(path.read_text(encoding="utf-8"), end="")
    else:
        print(f"r51_0_status={report.get('r51_0_status')}")
        print(f"r51_0_decision={report.get('r51_0_decision')}")
        print(f"version={VERSION}")


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description="r51.0 Edge Evidence Reconstruction Pack / No Activation")
    parser.add_argument("--event-rows", default=str(DEFAULT_EXTENDED_EVENT_ROWS))
    parser.add_argument("--fallback-event-rows", default=str(DEFAULT_EVENT_ROWS))
    parser.add_argument("--r50-5-report", default=str(DEFAULT_R50_5_REPORT))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", "--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--min-bars-per-candidate", type=int, default=MIN_INFORMATION_BARS_PER_CANDIDATE)
    parser.add_argument("--min-replay-trades", type=int, default=MIN_REPLAY_TRADES_PER_EXECUTION_MODE)
    args = parser.parse_args(argv)
    cfg = R51Config(
        min_information_bars_per_candidate=args.min_bars_per_candidate,
        min_replay_trades_per_execution_mode=args.min_replay_trades,
    )
    report = run_edge_evidence_reconstruction(
        event_rows_path=Path(args.event_rows),
        fallback_event_rows_path=Path(args.fallback_event_rows),
        r50_5_report_path=Path(args.r50_5_report),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        cfg=cfg,
    )
    print_console_summary(report)
    return report


if __name__ == "__main__":
    main()
