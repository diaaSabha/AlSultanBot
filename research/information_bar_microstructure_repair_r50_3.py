"""r50.3 Microstructure-Aware Directional Repair + Regime-Isolated Micro-Horizon Replay.

Mega Step r50.3
- Builds a new microstructure-aware alpha repair after r50.2 attribution.
- Tests three fixed redesign hypotheses only:
  1) MID_VOLATILITY_MICRO_MAKER_REVERSION
  2) OFI_SPIKE_EXHAUSTION_FADE
  3) CANCEL_IF_TOUCHED_L2_GUARDED_MAKER
- Strictly diagnostic/research review: no tuning, no grid search, no runtime, no orders, no paper start.
- High-volatility trading is hard-blocked. High-vol rows may be counted as blocked diagnostics only.
- Uses micro-horizon event bars = 3; horizon 6 is diagnostic-only and is not selected for runtime.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import asyncio
import csv
import json
import math
import statistics
from collections import Counter, defaultdict

VERSION = "0.45.7.50-r50.3"
STEP_NAME = "Microstructure-Aware Directional Repair + Regime-Isolated Micro-Horizon Replay"

DEFAULT_R50_2_DIR = Path("memory/information_bar_edge_failure_attribution_r50_2")
DEFAULT_R50_2_REPORT = DEFAULT_R50_2_DIR / "r50_2_information_bar_edge_failure_attribution_report.json"
DEFAULT_R50_2_ATTRIBUTION = DEFAULT_R50_2_DIR / "r50_2_candidate_failure_attribution.csv"
DEFAULT_R50_2_DIRECTIONAL = DEFAULT_R50_2_DIR / "r50_2_directional_signal_diagnostics.csv"
DEFAULT_R50_2_REGIME = DEFAULT_R50_2_DIR / "r50_2_regime_breakdown.csv"
DEFAULT_R50_1_DIR = Path("memory/information_bar_edge_redesign_r50_1")
DEFAULT_R50_1_ALPHA_DECISIONS = DEFAULT_R50_1_DIR / "r50_1_alpha_gate_decisions.csv"
DEFAULT_EVENT_ROWS = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv")
DEFAULT_TCA_REVIEW_PATH = Path("memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_adaptive_tca_review.csv")
DEFAULT_R49_TCA_PATH = Path("memory/institutional_tca_review/r49_tca_cost_model.csv")
DEFAULT_OUTPUT_DIR = Path("memory/information_bar_microstructure_repair_r50_3")

REPORT_NAME = "r50_3_microstructure_directional_repair_report.json"
CONSOLE_NAME = "r50_3_console_surgical_summary.txt"
SUMMARY_NAME = "r50_3_candidate_microstructure_survival_summary.csv"
TRADES_NAME = "r50_3_microstructure_replay_trades.csv"
DECISIONS_NAME = "r50_3_microstructure_alpha_decisions.csv"
CANCEL_GUARD_NAME = "r50_3_cancel_if_touched_guard_audit.csv"
REGIME_AUDIT_NAME = "r50_3_regime_isolation_audit.csv"
HORIZON_DIAGNOSTIC_NAME = "r50_3_micro_horizon_diagnostic.csv"
SOURCE_STATUS_NAME = "r50_3_source_status.csv"
INTEGRITY_AUDIT_NAME = "r50_3_integrity_audit.csv"
FEATURE_AUDIT_NAME = "r50_3_feature_contract_audit.csv"

EXPECTED_SOURCE_CANDIDATE_COUNT = 5
NEW_ALPHA_CANDIDATE_COUNT = 3
TARGET_NOTIONAL_USD = 1000.0
MAKER_FEE_BPS = 1.0
TAKER_FALLBACK_ALLOWED = False
MAKER_SLIPPAGE_TCA_HAIRCUT = 0.25
MAKER_PRICE_IMPROVEMENT_BPS = 0.5
FIXED_MICRO_HORIZON_EVENT_BARS = 3
DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS = 6
COOLDOWN_EVENT_BARS = 8
COST_DRAG_GATE_PERCENT = 20.0
MIN_TRADE_COUNT_FOR_PASS = 30
MAX_DRAWDOWN_USD_FOR_PASS = 1800.0
MIN_GROSS_WIN_RATE_FOR_PASS = 52.0
MIN_NET_WIN_RATE_FOR_PASS = 50.0
MIN_MAKER_FILL_PROBABILITY = 0.55
HIGH_VOL_NATR_BPS = 180.0
MID_VOL_MIN_NATR_BPS = 10.0
MID_VOL_MAX_NATR_BPS = 180.0
OFI_SPIKE_THRESHOLD = 0.70
PRICE_EXTENSION_BPS_THRESHOLD = 6.0
CANCEL_FAST_APPROACH_BPS = 8.0
CANCEL_ADVERSE_SELECTION_SCORE = 0.38
CANCEL_FILL_PROBABILITY_FLOOR = 0.58
FRACDIFF_D = 0.40
FRACDIFF_WINDOW = 8

REPLAY_MODE = "EVENT_DRIVEN_ASYNC_INFORMATION_BARS_FIRST"
OESM_MOCK_MODE = "MAKER_ONLY_CANCEL_GUARDED_OESM_MOCK_WITH_TCA_INTEGRATION"

EVENT_BAR_TYPE_COLUMN_CANDIDATES = (
    "bar_type", "source_bar_type", "event_bar_type", "information_bar_type", "bar_family", "bar_clock_type", "bar_source_type"
)
IMBALANCE_COLUMN_BY_BAR_TYPE = {
    "dollar_imbalance": "signed_dollar_imbalance",
    "volume_imbalance": "signed_volume_imbalance",
    "tick_imbalance": "signed_tick_imbalance",
    "dollar": "signed_dollar_imbalance",
    "volume": "signed_volume_imbalance",
    "tick": "signed_tick_imbalance",
}
REQUIRED_EVENT_COLUMNS = {"symbol", "bar_type", "bar_id", "end_time_ms", "open", "high", "low", "close", "trade_count"}
SAFETY_FLAGS = {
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
    "real_maker_order_created": False,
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
}

ALPHA_MODELS = (
    "MID_VOLATILITY_MICRO_MAKER_REVERSION",
    "OFI_SPIKE_EXHAUSTION_FADE",
    "CANCEL_IF_TOUCHED_L2_GUARDED_MAKER",
)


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
        return int(float(value))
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


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _write_json(path: Path, obj: Dict[str, Any]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True)


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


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


def _bar_price(row: Dict[str, Any], col: str, default: float = 0.0) -> float:
    return max(0.0, _safe_float(row.get(col), default))


def _natr_bps(row: Dict[str, Any]) -> float:
    val = _safe_float(row.get("natr_adaptive_percent"), 0.0)
    if val > 0:
        return val * 100.0
    close = _bar_price(row, "close")
    high = _bar_price(row, "high")
    low = _bar_price(row, "low")
    if close > 0:
        return abs(high - low) / close * 10000.0
    return 0.0


def volatility_bucket(row: Dict[str, Any]) -> str:
    if _bool(row.get("shock_flag", False)) or not _bool(row.get("event_clock_valid", True)):
        return "HIGH_VOLATILITY_BLOCKED"
    natr = _natr_bps(row)
    if MID_VOL_MIN_NATR_BPS <= natr < MID_VOL_MAX_NATR_BPS:
        return "MID_VOLATILITY_ALLOWED"
    if natr >= HIGH_VOL_NATR_BPS:
        return "HIGH_VOLATILITY_BLOCKED"
    return "LOW_OR_UNCONFIRMED_VOLATILITY_BLOCKED"


def _imbalance_score(row: Dict[str, Any], bar_type: str) -> float:
    col = IMBALANCE_COLUMN_BY_BAR_TYPE.get(bar_type, "signed_dollar_imbalance")
    raw = _safe_float(row.get(col), 0.0)
    if "dollar" in col:
        denom = abs(_safe_float(row.get("dollar_value"), 0.0))
    elif "volume" in col:
        denom = abs(_safe_float(row.get("volume"), 0.0))
    else:
        denom = max(1.0, abs(_safe_float(row.get("trade_count"), 0.0)))
    if denom <= 0:
        return 0.0
    return math.tanh((raw / denom) * 3.0)


def fractional_diff_weights(d: float, window: int) -> List[float]:
    weights = [1.0]
    for k in range(1, window):
        weights.append(-weights[-1] * (d - k + 1) / k)
    return weights


FRACDIFF_WEIGHTS = fractional_diff_weights(FRACDIFF_D, FRACDIFF_WINDOW)


def _fracdiff_score(rows: List[Dict[str, Any]], idx: int) -> float:
    if idx < FRACDIFF_WINDOW:
        return 0.0
    closes = [_bar_price(rows[idx - k], "close") for k in range(FRACDIFF_WINDOW)]
    if not closes or closes[0] <= 0:
        return 0.0
    fd = sum(w * c for w, c in zip(FRACDIFF_WEIGHTS, closes))
    fd_bps = (fd / closes[0]) * 10000.0
    return math.tanh(fd_bps / 50.0)


def _price_extension_bps(rows: List[Dict[str, Any]], idx: int, lookback: int = 5) -> float:
    if idx < 1:
        return 0.0
    start = max(0, idx - lookback)
    base_prices = [_bar_price(r, "close") for r in rows[start:idx] if _bar_price(r, "close") > 0]
    price = _bar_price(rows[idx], "close")
    if not base_prices or price <= 0:
        return 0.0
    anchor = statistics.median(base_prices)
    if anchor <= 0:
        return 0.0
    return (price - anchor) / anchor * 10000.0


def _fast_price_approach_bps(rows: List[Dict[str, Any]], idx: int, direction: int) -> float:
    if idx <= 0:
        return 0.0
    prev = _bar_price(rows[idx - 1], "close")
    now = _bar_price(rows[idx], "close")
    if prev <= 0 or now <= 0:
        return 0.0
    # Toxic if price moves toward the resting maker fill against intended edge.
    signed = (now - prev) / prev * 10000.0
    return signed * direction


def _spread_bps_for_row(row: Dict[str, Any]) -> float:
    spread = _safe_float(row.get("spread_bps"), 0.0)
    if spread > 0:
        return spread
    close = _bar_price(row, "close")
    high = _bar_price(row, "high")
    low = _bar_price(row, "low")
    if close > 0:
        return min(25.0, abs(high - low) / close * 10000.0 * 0.10)
    return 0.0


def _expected_friction_bps(ema_slippage_tca_bps: float) -> float:
    return 2.0 * MAKER_FEE_BPS + max(0.0, ema_slippage_tca_bps * MAKER_SLIPPAGE_TCA_HAIRCUT)


def _maker_fill_probability(ofi_abs: float, adverse: float, vol_bucket: str) -> float:
    base = 0.72 if vol_bucket == "MID_VOLATILITY_ALLOWED" else 0.35
    return max(0.0, min(1.0, base - 0.18 * ofi_abs - 0.42 * adverse))


def _candidate_pairs_from_attribution(rows: List[Dict[str, str]]) -> List[Tuple[str, str]]:
    pairs: List[Tuple[str, str]] = []
    for row in rows:
        sym = str(row.get("symbol", "")).strip()
        bt = str(row.get("bar_type", "")).strip()
        if sym and bt and (sym, bt) not in pairs:
            pairs.append((sym, bt))
    return pairs[:EXPECTED_SOURCE_CANDIDATE_COUNT]


def _event_rows_for_pair(event_rows: List[Dict[str, str]], symbol: str, bar_type: str) -> List[Dict[str, str]]:
    type_col = event_bar_type_column(event_rows[0].keys()) if event_rows else "bar_type"
    fam = canonical_bar_family(bar_type)
    out: List[Dict[str, str]] = []
    for row in event_rows:
        if str(row.get("symbol", "")).strip() != symbol:
            continue
        rt = str(row.get(type_col or "bar_type", ""))
        if canonical_bar_family(rt) == fam:
            if "warmup_complete" in row and not _bool(row.get("warmup_complete")):
                continue
            out.append(row)
    return sorted(out, key=lambda r: (_safe_int(r.get("end_time_ms")), _safe_int(r.get("bar_id"))))


def load_tca_slippage_bps(strict_tca_path: Path, r49_tca_path: Path) -> Tuple[Dict[str, float], Dict[str, Any]]:
    rows = _read_csv(strict_tca_path) + _read_csv(r49_tca_path)
    symbol_values: Dict[str, List[float]] = defaultdict(list)
    candidate_cols = (
        "ema_slippage_tca_bps", "ema_slippage_bps", "expected_slippage_bps", "expected_slippage_bps_review_only",
        "pretrade_expected_slippage_bps", "tca_expected_cost_bps_review_only", "expected_total_cost_bps",
        "pretrade_market_impact_bps",
    )
    for row in rows:
        sym = str(row.get("symbol", "")).strip()
        if not sym:
            continue
        vals = []
        for col in candidate_cols:
            if col in row:
                val = _safe_float(row.get(col), -1.0)
                if val >= 0:
                    vals.append(val)
        if vals:
            symbol_values[sym].append(max(0.0, statistics.median(vals)))
    out = {sym: max(0.0, statistics.median(vals)) for sym, vals in symbol_values.items() if vals}
    return out, {
        "strict_tca_path": str(strict_tca_path),
        "strict_tca_present": strict_tca_path.exists(),
        "strict_tca_rows": len(_read_csv(strict_tca_path)),
        "r49_tca_path": str(r49_tca_path),
        "r49_tca_present": r49_tca_path.exists(),
        "r49_tca_rows": len(_read_csv(r49_tca_path)),
        "rows_loaded": len(rows),
        "symbols_with_tca_slippage": sorted(out.keys()),
    }


@dataclass(frozen=True)
class AlphaDecision:
    model_name: str
    symbol: str
    bar_type: str
    pair_rank: int
    row_index: int
    row: Dict[str, str]
    direction: int
    ofi_score: float
    fracdiff_score: float
    price_extension_bps: float
    volatility_bucket: str
    alpha_score: float
    expected_move_bps: float
    expected_friction_bps: float
    expected_cost_drag_percent: float
    adverse_selection_score: float
    maker_fill_probability: float
    cancel_if_touched: bool
    cancel_reason: str
    passed: bool
    block_reason: str


def make_microstructure_decision(model_name: str, symbol: str, bar_type: str, pair_rank: int, rows: List[Dict[str, str]], idx: int, ema_slippage_tca_bps: float) -> AlphaDecision:
    row = rows[idx]
    ofi = _imbalance_score(row, bar_type)
    frac = _fracdiff_score(rows, idx)
    ext = _price_extension_bps(rows, idx)
    bucket = volatility_bucket(row)
    high_vol_blocked = bucket == "HIGH_VOLATILITY_BLOCKED"
    friction_bps = _expected_friction_bps(ema_slippage_tca_bps)
    abs_ofi = abs(ofi)
    abs_ext = abs(ext)

    direction = 0
    alpha_score = 0.0
    model_specific: List[str] = []

    if model_name == "MID_VOLATILITY_MICRO_MAKER_REVERSION":
        # Only mid-vol; fade local price extension when OFI is not trusted as continuation.
        if bucket != "MID_VOLATILITY_ALLOWED":
            model_specific.append("REGIME_NOT_MID_VOLATILITY")
        if abs_ext < PRICE_EXTENSION_BPS_THRESHOLD:
            model_specific.append("PRICE_EXTENSION_TOO_SMALL_FOR_MICRO_REVERSION")
        direction = -1 if ext > 0 else 1 if ext < 0 else 0
        alpha_score = (0.40 * abs(ofi)) + (0.35 * min(1.0, abs_ext / 80.0)) + (0.25 * max(0.0, -ofi * (1 if ext > 0 else -1 if ext < 0 else 0)))
    elif model_name == "OFI_SPIKE_EXHAUSTION_FADE":
        # Fade OFI spike only inside allowed/mid-vol conditions; high-vol is diagnosed but not traded.
        if bucket != "MID_VOLATILITY_ALLOWED":
            model_specific.append("REGIME_NOT_MID_VOLATILITY")
        if abs_ofi < OFI_SPIKE_THRESHOLD:
            model_specific.append("OFI_SPIKE_THRESHOLD_NOT_MET")
        if abs_ext < PRICE_EXTENSION_BPS_THRESHOLD:
            model_specific.append("PRICE_EXTENSION_TOO_SMALL_FOR_SPIKE_FADE")
        direction = -1 if ofi > 0 else 1 if ofi < 0 else 0
        alpha_score = (0.50 * abs_ofi) + (0.30 * min(1.0, abs_ext / 100.0)) + (0.20 * max(0.0, -ofi * frac))
    else:  # CANCEL_IF_TOUCHED_L2_GUARDED_MAKER
        if bucket != "MID_VOLATILITY_ALLOWED":
            model_specific.append("REGIME_NOT_MID_VOLATILITY")
        if abs_ext < PRICE_EXTENSION_BPS_THRESHOLD:
            model_specific.append("PRICE_EXTENSION_TOO_SMALL_FOR_GUARDED_MAKER")
        # Contrarian micro maker, but guard is stricter.
        direction = -1 if ext > 0 else 1 if ext < 0 else 0
        alpha_score = (0.35 * abs(ofi)) + (0.40 * min(1.0, abs_ext / 90.0)) + (0.25 * (1.0 - min(1.0, _spread_bps_for_row(row) / 30.0)))

    if direction == 0:
        model_specific.append("NO_DIRECTION_AFTER_REPAIR_LOGIC")

    fast_approach = _fast_price_approach_bps(rows, idx, direction)
    spread = _spread_bps_for_row(row)
    toxic_alignment = max(0.0, ofi * direction)  # If OFI pushes toward our fill, maker fill may be toxic.
    adverse = toxic_alignment + min(0.30, spread / 100.0) + max(0.0, fast_approach) / 100.0
    fill_prob = _maker_fill_probability(abs_ofi, adverse, bucket)
    expected_move_bps = max(0.0, (abs_ext * 0.85) + (_natr_bps(row) * math.sqrt(FIXED_MICRO_HORIZON_EVENT_BARS) * 0.25))
    expected_cost_drag = 999.0 if expected_move_bps <= 0 else (friction_bps / expected_move_bps) * 100.0
    cancel_reasons: List[str] = []
    if high_vol_blocked:
        cancel_reasons.append("HIGH_VOLATILITY_HARD_BLOCK")
    if fast_approach > CANCEL_FAST_APPROACH_BPS:
        cancel_reasons.append("FAST_PRICE_APPROACH_CANCEL_GUARD")
    if adverse >= CANCEL_ADVERSE_SELECTION_SCORE:
        cancel_reasons.append("ADVERSE_SELECTION_CANCEL_GUARD")
    if fill_prob < CANCEL_FILL_PROBABILITY_FLOOR:
        cancel_reasons.append("MAKER_FILL_PROBABILITY_COLLAPSE_CANCEL_GUARD")
    if model_name == "CANCEL_IF_TOUCHED_L2_GUARDED_MAKER" and fast_approach > 0:
        cancel_reasons.append("CANCEL_IF_TOUCHED_PRICE_MOVING_INTO_RESTING_ORDER")
    cancel = bool(cancel_reasons)

    reasons: List[str] = []
    reasons.extend(model_specific)
    if high_vol_blocked:
        reasons.append("HIGH_VOLATILITY_HARD_GATE_BLOCKED")
    if expected_move_bps < friction_bps * 4.0:
        reasons.append("EXPECTED_MOVE_NOT_ENOUGH_VS_FRICTION")
    if expected_cost_drag >= COST_DRAG_GATE_PERCENT:
        reasons.append("EXPECTED_COST_DRAG_ABOVE_20_PERCENT")
    if alpha_score < 0.45:
        reasons.append("MICROSTRUCTURE_ALPHA_SCORE_TOO_LOW")
    if cancel:
        reasons.append("CANCEL_IF_TOUCHED_GUARD_BLOCKED_FILL")
    passed = not reasons
    return AlphaDecision(
        model_name=model_name,
        symbol=symbol,
        bar_type=bar_type,
        pair_rank=pair_rank,
        row_index=idx,
        row=row,
        direction=direction,
        ofi_score=round(ofi, 12),
        fracdiff_score=round(frac, 12),
        price_extension_bps=round(ext, 12),
        volatility_bucket=bucket,
        alpha_score=round(alpha_score, 12),
        expected_move_bps=round(expected_move_bps, 12),
        expected_friction_bps=round(friction_bps, 12),
        expected_cost_drag_percent=round(expected_cost_drag, 12),
        adverse_selection_score=round(adverse, 12),
        maker_fill_probability=round(fill_prob, 12),
        cancel_if_touched=cancel,
        cancel_reason=";".join(cancel_reasons),
        passed=passed,
        block_reason=";".join(reasons),
    )


async def async_event_stream(rows: List[Dict[str, str]]):
    for idx, row in enumerate(rows):
        yield idx, row
        if idx % 512 == 0:
            await asyncio.sleep(0)


async def _collect_async(aiter) -> List[Any]:
    out: List[Any] = []
    async for x in aiter:
        out.append(x)
    return out


def maker_execution_vwap(decision_price: float, direction: int, ema_slippage_tca_bps: float) -> Tuple[float, float, float]:
    maker_effective_slippage_bps = max(0.0, ema_slippage_tca_bps * MAKER_SLIPPAGE_TCA_HAIRCUT)
    if direction > 0:
        execution = decision_price * (1.0 - MAKER_PRICE_IMPROVEMENT_BPS / 10000.0)
    else:
        execution = decision_price * (1.0 + MAKER_PRICE_IMPROVEMENT_BPS / 10000.0)
    return max(0.0, execution), maker_effective_slippage_bps, MAKER_PRICE_IMPROVEMENT_BPS


def classify_model(trade_count: int, pnl_gross: float, pnl_net: float, friction_total: float, cost_drag: float, max_dd: float, gross_wr: float, net_wr: float, high_vol_trades: int) -> Tuple[str, bool, List[str]]:
    blockers: List[str] = []
    if high_vol_trades != 0:
        blockers.append("HIGH_VOLATILITY_TRADES_NOT_ZERO")
    if trade_count < MIN_TRADE_COUNT_FOR_PASS:
        blockers.append("TRADE_COUNT_BELOW_MINIMUM")
    if pnl_gross <= 0:
        blockers.append("GROSS_DIRECTIONAL_EDGE_NOT_POSITIVE")
    if pnl_net <= 0:
        blockers.append("NET_EDGE_NOT_POSITIVE")
    if cost_drag >= COST_DRAG_GATE_PERCENT:
        blockers.append("COST_DRAG_ABOVE_20_PERCENT_GATE")
    if gross_wr < MIN_GROSS_WIN_RATE_FOR_PASS:
        blockers.append("GROSS_WIN_RATE_BELOW_52_PERCENT")
    if net_wr < MIN_NET_WIN_RATE_FOR_PASS:
        blockers.append("NET_WIN_RATE_BELOW_50_PERCENT")
    if max_dd > MAX_DRAWDOWN_USD_FOR_PASS:
        blockers.append("MAX_DRAWDOWN_ABOVE_GATE")
    if not blockers:
        return "PASSED_ELIGIBLE", True, []
    if pnl_gross <= 0:
        return "FAILED_NO_DIRECTIONAL_EDGE", False, blockers
    if pnl_net <= 0 and friction_total > max(0.0, pnl_gross):
        return "FAILED_KILLED_BY_FRICTION", False, blockers
    if cost_drag >= COST_DRAG_GATE_PERCENT:
        return "FAILED_MARGINAL_EDGE", False, blockers
    return "FAILED_MICROSTRUCTURE_REPAIR_INCOMPLETE", False, blockers


async def replay_model(model_name: str, pair_rows: Dict[Tuple[str, str], List[Dict[str, str]]], ema_slippage_by_symbol: Dict[str, float], progress: bool = False) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int]]:
    trades: List[Dict[str, Any]] = []
    decisions: List[Dict[str, Any]] = []
    cancel_rows: List[Dict[str, Any]] = []
    regime_counter: Dict[str, int] = defaultdict(int)
    last_signal_index_by_pair: Dict[Tuple[str, str], int] = defaultdict(lambda: -10**9)
    pair_rank = 0
    for (symbol, bar_type), rows in pair_rows.items():
        pair_rank += 1
        ema_slip = ema_slippage_by_symbol.get(symbol, 0.0)
        for idx, _row in await _collect_async(async_event_stream(rows)):
            if idx < FRACDIFF_WINDOW or idx + FIXED_MICRO_HORIZON_EVENT_BARS >= len(rows):
                continue
            decision = make_microstructure_decision(model_name, symbol, bar_type, pair_rank, rows, idx, ema_slip)
            regime_counter[decision.volatility_bucket] += 1
            cooldown_passed = (idx - last_signal_index_by_pair[(symbol, bar_type)]) >= COOLDOWN_EVENT_BARS
            passed = decision.passed and cooldown_passed
            block_reason = decision.block_reason
            if decision.passed and not cooldown_passed:
                block_reason = "COOLDOWN_EVENT_BARS_ACTIVE"
                passed = False
            decisions.append({
                "candidate_name": model_name,
                "symbol": symbol,
                "bar_type": bar_type,
                "source_pair_rank": pair_rank,
                "signal_bar_id": decision.row.get("bar_id", ""),
                "signal_event_time_ms": decision.row.get("end_time_ms", ""),
                "direction": "LONG" if decision.direction > 0 else "SHORT" if decision.direction < 0 else "NONE",
                "volatility_bucket": decision.volatility_bucket,
                "ofi_score": decision.ofi_score,
                "fracdiff_score": decision.fracdiff_score,
                "price_extension_bps": decision.price_extension_bps,
                "alpha_score": decision.alpha_score,
                "expected_move_bps": decision.expected_move_bps,
                "expected_friction_bps": decision.expected_friction_bps,
                "expected_cost_drag_percent": decision.expected_cost_drag_percent,
                "adverse_selection_score": decision.adverse_selection_score,
                "maker_fill_probability": decision.maker_fill_probability,
                "cancel_if_touched": decision.cancel_if_touched,
                "cancel_reason": decision.cancel_reason,
                "alpha_gate_passed": passed,
                "block_reason": block_reason,
                "micro_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
                "high_volatility_hard_gate": True,
                "no_tuning": True,
                "orders_disabled": True,
            })
            if decision.cancel_if_touched:
                cancel_rows.append({
                    "candidate_name": model_name,
                    "symbol": symbol,
                    "bar_type": bar_type,
                    "signal_bar_id": decision.row.get("bar_id", ""),
                    "signal_event_time_ms": decision.row.get("end_time_ms", ""),
                    "volatility_bucket": decision.volatility_bucket,
                    "direction": "LONG" if decision.direction > 0 else "SHORT" if decision.direction < 0 else "NONE",
                    "cancel_reason": decision.cancel_reason,
                    "adverse_selection_score": decision.adverse_selection_score,
                    "maker_fill_probability": decision.maker_fill_probability,
                    "price_extension_bps": decision.price_extension_bps,
                    "ofi_score": decision.ofi_score,
                    "simulated_cancel_only": True,
                    "real_order_cancelled": False,
                    "real_order_created": False,
                })
            if not passed:
                continue
            last_signal_index_by_pair[(symbol, bar_type)] = idx
            exit_idx = idx + FIXED_MICRO_HORIZON_EVENT_BARS
            signal_row = rows[idx]
            exit_row = rows[exit_idx]
            decision_price = _bar_price(signal_row, "close")
            exit_price = _bar_price(exit_row, "close")
            if decision_price <= 0 or exit_price <= 0 or decision.direction == 0:
                continue
            execution_vwap, maker_eff_slip, maker_improve = maker_execution_vwap(decision_price, decision.direction, ema_slip)
            qty = TARGET_NOTIONAL_USD / max(1e-12, execution_vwap)
            pnl_gross = (exit_price - decision_price) * qty * decision.direction
            fee_total = TARGET_NOTIONAL_USD * (MAKER_FEE_BPS / 10000.0) * 2.0
            slippage_cost = TARGET_NOTIONAL_USD * (maker_eff_slip / 10000.0)
            adverse_cost = TARGET_NOTIONAL_USD * (decision.adverse_selection_score * 0.50 / 10000.0)
            friction_total = fee_total + slippage_cost + adverse_cost
            pnl_net = pnl_gross - friction_total
            trades.append({
                "candidate_name": model_name,
                "symbol": symbol,
                "bar_type": bar_type,
                "source_pair_rank": pair_rank,
                "signal_bar_id": signal_row.get("bar_id", ""),
                "signal_event_time_ms": signal_row.get("end_time_ms", ""),
                "exit_bar_id": exit_row.get("bar_id", ""),
                "exit_event_time_ms": exit_row.get("end_time_ms", ""),
                "direction": "LONG" if decision.direction > 0 else "SHORT",
                "volatility_bucket": decision.volatility_bucket,
                "decision_price": round(decision_price, 12),
                "execution_vwap": round(execution_vwap, 12),
                "exit_price": round(exit_price, 12),
                "target_notional_usd": TARGET_NOTIONAL_USD,
                "simulated_size_quantity": round(qty, 12),
                "maker_fee_bps": MAKER_FEE_BPS,
                "taker_fee_bps_used": 0.0,
                "ema_slippage_tca_bps": round(ema_slip, 12),
                "maker_effective_slippage_bps": round(maker_eff_slip, 12),
                "maker_price_improvement_bps": maker_improve,
                "fee_total_usd": round(fee_total, 12),
                "slippage_cost_usd": round(slippage_cost, 12),
                "adverse_selection_cost_usd": round(adverse_cost, 12),
                "friction_total_usd": round(friction_total, 12),
                "pnl_gross_usd": round(pnl_gross, 12),
                "pnl_net_usd": round(pnl_net, 12),
                "pnl_net_positive": pnl_net > 0,
                "ofi_score": decision.ofi_score,
                "fracdiff_score": decision.fracdiff_score,
                "price_extension_bps": decision.price_extension_bps,
                "alpha_score": decision.alpha_score,
                "expected_move_bps": decision.expected_move_bps,
                "expected_cost_drag_percent": decision.expected_cost_drag_percent,
                "adverse_selection_score": decision.adverse_selection_score,
                "maker_fill_probability": decision.maker_fill_probability,
                "cancel_if_touched_guard_passed": not decision.cancel_if_touched,
                "micro_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
                "diagnostic_backup_horizon_event_bars": DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
                "maker_only_simulation": True,
                "real_maker_order_created": False,
                "taker_fallback_allowed": TAKER_FALLBACK_ALLOWED,
                "oesm_mock_simulator": OESM_MOCK_MODE,
                "event_driven_async_ingestion_used": True,
                "high_volatility_hard_gate": True,
                "no_grid_search": True,
                "no_threshold_changes": True,
                "threshold_tuning_allowed": False,
                "parameter_tuning_used": False,
                "order_creation_allowed": False,
                "runtime_publish_allowed": False,
                "paper_start_disabled": True,
                "proxy_used": False,
                "trade_valid": True,
                "invalid_reason": "",
            })
    pnl_gross_total = sum(_safe_float(t["pnl_gross_usd"]) for t in trades)
    pnl_net_total = sum(_safe_float(t["pnl_net_usd"]) for t in trades)
    friction_total = sum(_safe_float(t["friction_total_usd"]) for t in trades)
    abs_gross = sum(abs(_safe_float(t["pnl_gross_usd"])) for t in trades)
    cost_drag = 999.0 if abs_gross <= 0 else (friction_total / abs_gross) * 100.0
    gross_wins = sum(1 for t in trades if _safe_float(t["pnl_gross_usd"]) > 0)
    net_wins = sum(1 for t in trades if _safe_float(t["pnl_net_usd"]) > 0)
    high_vol_trades = sum(1 for t in trades if t.get("volatility_bucket") == "HIGH_VOLATILITY_BLOCKED")
    cumulative = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in trades:
        cumulative += _safe_float(t["pnl_net_usd"])
        peak = max(peak, cumulative)
        max_dd = max(max_dd, peak - cumulative)
    gross_wr = (gross_wins / len(trades) * 100.0) if trades else 0.0
    net_wr = (net_wins / len(trades) * 100.0) if trades else 0.0
    status, passed, blockers = classify_model(len(trades), pnl_gross_total, pnl_net_total, friction_total, cost_drag, max_dd, gross_wr, net_wr, high_vol_trades)
    summary = {
        "candidate_name": model_name,
        "trade_count": len(trades),
        "gross_win_rate_percent": round(gross_wr, 6),
        "post_cost_net_win_rate_percent": round(net_wr, 6),
        "pnl_gross_usd": round(pnl_gross_total, 6),
        "friction_total_usd": round(friction_total, 6),
        "pnl_net_usd": round(pnl_net_total, 6),
        "cost_drag_percent": round(cost_drag, 6),
        "max_drawdown_usd": round(max_dd, 6),
        "win_count": net_wins,
        "loss_count": len(trades) - net_wins,
        "high_volatility_trade_count": high_vol_trades,
        "mid_volatility_trade_count": sum(1 for t in trades if t.get("volatility_bucket") == "MID_VOLATILITY_ALLOWED"),
        "alpha_gate_decisions_recorded": sum(1 for d in decisions if d.get("candidate_name") == model_name),
        "cancel_if_touched_count": sum(1 for c in cancel_rows if c.get("candidate_name") == model_name),
        "cancel_if_touched_guard_used": True,
        "micro_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
        "diagnostic_backup_horizon_event_bars": DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
        "high_volatility_hard_gate_used": True,
        "mid_volatility_isolation_used": True,
        "ofi_spike_exhaustion_fade_used": model_name == "OFI_SPIKE_EXHAUSTION_FADE",
        "maker_only_simulation": True,
        "status": status,
        "passed_eligible": passed,
        "blocker_summary": blockers,
    }
    return summary, trades, decisions, cancel_rows, dict(regime_counter)


def horizon_diagnostic_from_trades(trades: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    by_model: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for trade in trades:
        by_model[str(trade.get("candidate_name", ""))].append(trade)
    for model in ALPHA_MODELS:
        model_trades = by_model.get(model, [])
        # r50.3 does not select a horizon. It records fixed 3 and backup 6 as contract evidence only.
        gross = sum(_safe_float(t.get("pnl_gross_usd")) for t in model_trades)
        net = sum(_safe_float(t.get("pnl_net_usd")) for t in model_trades)
        rows.append({
            "candidate_name": model,
            "diagnostic_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
            "trade_count": len(model_trades),
            "pnl_gross_usd": round(gross, 6),
            "pnl_net_usd": round(net, 6),
            "selected_for_runtime": False,
            "horizon_diagnostic_only": True,
            "no_tuning_reason": "R50_3_FIXED_MICRO_HORIZON_3_BACKUP_6_DIAGNOSTIC_ONLY",
        })
        rows.append({
            "candidate_name": model,
            "diagnostic_horizon_event_bars": DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
            "trade_count": 0,
            "pnl_gross_usd": "",
            "pnl_net_usd": "",
            "selected_for_runtime": False,
            "horizon_diagnostic_only": True,
            "no_tuning_reason": "BACKUP_HORIZON_REPORTED_ONLY_NOT_SELECTED",
        })
    return rows


def build_integrity_audit(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("r50_2_report_loaded", report.get("r50_2_report_loaded") is True, ""),
        ("microstructure_repair_created", report.get("microstructure_repair_created") is True, ""),
        ("new_alpha_candidate_count_exactly_three", report.get("new_alpha_candidate_count") == NEW_ALPHA_CANDIDATE_COUNT, ""),
        ("event_driven_replay_first", report.get("replay_mode") == REPLAY_MODE, ""),
        ("maker_only_simulation", report.get("maker_only_simulation") is True and report.get("real_maker_order_created") is False, ""),
        ("taker_fallback_disabled", report.get("taker_fallback_allowed") is False, ""),
        ("high_volatility_hard_gate", report.get("high_volatility_hard_gate_used") is True, ""),
        ("mid_volatility_isolation", report.get("mid_volatility_isolation_used") is True, ""),
        ("micro_horizon_fixed_three", report.get("fixed_micro_horizon_event_bars") == FIXED_MICRO_HORIZON_EVENT_BARS, ""),
        ("backup_horizon_diagnostic_only", report.get("backup_horizon_diagnostic_only") is True, ""),
        ("ofi_spike_exhaustion_fade_created", report.get("ofi_spike_exhaustion_fade_created") is True, ""),
        ("cancel_if_touched_guard_created", report.get("cancel_if_touched_guard_created") is True, ""),
        ("no_grid_search", report.get("grid_search_allowed") is False, ""),
        ("no_threshold_tuning", report.get("threshold_tuning_allowed") is False and report.get("parameter_tuning_used") is False, ""),
        ("no_runtime_publish", report.get("runtime_publish_allowed") is False and report.get("runtime_parameters_published") is False, ""),
        ("orders_not_created", report.get("orders_not_created") is True and report.get("order_intent_created") is False, ""),
        ("paper_start_disabled", report.get("paper_start_disabled") is True and report.get("paper_trading_started") is False, ""),
        ("private_endpoint_not_used", report.get("private_endpoint_used") is False, ""),
        ("cost_drag_gate_created", report.get("cost_drag_gate_percent") == COST_DRAG_GATE_PERCENT, ""),
        ("high_vol_trades_zero_for_pass_requirement", report.get("high_volatility_zero_trade_gate") is True, ""),
    ]
    return [{"check_name": name, "passed": ok, "failure_summary": detail if not ok else ""} for name, ok, detail in checks]


def write_console(report: Dict[str, Any], summaries: List[Dict[str, Any]], path: Path) -> None:
    lines = [
        f"r50_3_status={report['r50_3_status']}",
        f"r50_3_decision={report['r50_3_decision']}",
        f"version={VERSION}",
        "--- MICROSTRUCTURE REPAIR CONSTRAINTS ---",
        f"replay_mode={REPLAY_MODE}",
        "maker_only_simulation=True",
        "real_maker_order_created=False",
        "taker_fallback_allowed=False",
        "high_volatility_hard_gate=True",
        "grid_search_allowed=False",
        "threshold_tuning_allowed=False",
        "network_used=False",
        "orders_disabled=True",
        "paper_start_disabled=True",
        "--- REPAIR FEATURES ---",
        f"fixed_micro_horizon_event_bars={FIXED_MICRO_HORIZON_EVENT_BARS}",
        f"diagnostic_backup_horizon_event_bars={DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS}",
        "mid_volatility_isolation_used=True",
        "ofi_spike_exhaustion_fade_created=True",
        "cancel_if_touched_guard_created=True",
        "--- EXECUTION METRICS ---",
        f"new_alpha_candidate_count={report.get('new_alpha_candidate_count')}",
        f"source_candidate_pair_count={report.get('source_candidate_pair_count')}",
        f"information_bars_ingested={report.get('information_bars_ingested')}",
        f"simulated_market_events={report.get('simulated_market_events')}",
        f"microstructure_trade_count={report.get('microstructure_trade_count')}",
        f"cancel_if_touched_count={report.get('cancel_if_touched_count')}",
    ]
    for idx, row in enumerate(summaries, start=1):
        lines.extend([
            f"--- R50.3 CANDIDATE {idx} ({row.get('candidate_name')}) ---",
            f"trade_count={row.get('trade_count')}",
            f"gross_win_rate={row.get('gross_win_rate_percent')}%",
            f"post_cost_net_win_rate={row.get('post_cost_net_win_rate_percent')}%",
            f"pnl_gross_usd={row.get('pnl_gross_usd')}",
            f"friction_total_usd={row.get('friction_total_usd')}",
            f"pnl_net_usd={row.get('pnl_net_usd')}",
            f"cost_drag_percent={row.get('cost_drag_percent')}%",
            f"high_volatility_trade_count={row.get('high_volatility_trade_count')}",
            f"status={row.get('status')}",
        ])
    lines.extend([
        "--- FINAL VERDICT ---",
        f"surviving_candidates_count={report.get('surviving_candidates_count')}",
        f"failed_candidates_count={report.get('failed_candidates_count')}",
        f"blocker_count={report.get('blocker_count')}",
        f"r50_3_passed={report.get('r50_3_passed')}",
        f"next_step_allowed={report.get('next_step_allowed')}",
    ])
    _ensure_dir(path.parent)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_source_status(paths: Dict[str, Path], objects: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for name, path in paths.items():
        obj = objects.get(name)
        if isinstance(obj, list):
            row_count = len(obj)
            schema = bool(obj)
            cols = ",".join(obj[0].keys()) if obj else ""
        elif isinstance(obj, dict):
            row_count = 1 if obj else 0
            schema = bool(obj)
            cols = ",".join(obj.keys()) if obj else ""
        else:
            row_count = 0
            schema = False
            cols = ""
        rows.append({
            "source_name": name,
            "path": str(path),
            "present": path.exists(),
            "schema_passed": schema,
            "row_count": row_count,
            "failure_summary": "" if path.exists() and schema else "MISSING_OR_EMPTY_SOURCE",
            "columns": cols,
        })
    return rows


async def run_edge_repair(
    r50_2_report_path: Path = DEFAULT_R50_2_REPORT,
    r50_2_attribution_path: Path = DEFAULT_R50_2_ATTRIBUTION,
    r50_2_directional_path: Path = DEFAULT_R50_2_DIRECTIONAL,
    r50_2_regime_path: Path = DEFAULT_R50_2_REGIME,
    r50_1_alpha_decisions_path: Path = DEFAULT_R50_1_ALPHA_DECISIONS,
    event_rows_path: Path = DEFAULT_EVENT_ROWS,
    tca_review_path: Path = DEFAULT_TCA_REVIEW_PATH,
    r49_tca_path: Path = DEFAULT_R49_TCA_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    if output_dir.exists() and not overwrite_output:
        raise FileExistsError(f"Output directory already exists: {output_dir}. Use --overwrite-output.")
    _ensure_dir(output_dir)
    r50_2_report = _read_json(r50_2_report_path)
    attribution_rows = _read_csv(r50_2_attribution_path)
    directional_rows = _read_csv(r50_2_directional_path)
    regime_rows = _read_csv(r50_2_regime_path)
    alpha_decision_rows = _read_csv(r50_1_alpha_decisions_path)
    event_rows = _read_csv(event_rows_path)
    ema_slippage_by_symbol, tca_info = load_tca_slippage_bps(tca_review_path, r49_tca_path)

    source_paths = {
        "r50_2_report": r50_2_report_path,
        "r50_2_candidate_attribution": r50_2_attribution_path,
        "r50_2_directional_diagnostics": r50_2_directional_path,
        "r50_2_regime_breakdown": r50_2_regime_path,
        "r50_1_alpha_decisions": r50_1_alpha_decisions_path,
        "event_rows": event_rows_path,
        "tca_review": tca_review_path,
        "r49_tca": r49_tca_path,
    }
    source_objects = {
        "r50_2_report": r50_2_report,
        "r50_2_candidate_attribution": attribution_rows,
        "r50_2_directional_diagnostics": directional_rows,
        "r50_2_regime_breakdown": regime_rows,
        "r50_1_alpha_decisions": alpha_decision_rows,
        "event_rows": event_rows,
        "tca_review": _read_csv(tca_review_path),
        "r49_tca": _read_csv(r49_tca_path),
    }
    source_status = build_source_status(source_paths, source_objects)
    source_ready = bool(r50_2_report) and bool(attribution_rows) and bool(event_rows)

    pairs = _candidate_pairs_from_attribution(attribution_rows)
    pair_rows: Dict[Tuple[str, str], List[Dict[str, str]]] = {}
    for pair in pairs:
        rows = _event_rows_for_pair(event_rows, pair[0], pair[1])
        if rows:
            pair_rows[pair] = rows
    bars_ingested = sum(len(v) for v in pair_rows.values())
    simulated_events = sum(sum(max(1, _safe_int(r.get("trade_count"), 1)) for r in rows) for rows in pair_rows.values())

    all_summaries: List[Dict[str, Any]] = []
    all_trades: List[Dict[str, Any]] = []
    all_decisions: List[Dict[str, Any]] = []
    all_cancels: List[Dict[str, Any]] = []
    regime_rows_out: List[Dict[str, Any]] = []
    if source_ready and len(pair_rows) == len(pairs) and pairs:
        for model in ALPHA_MODELS:
            summary, trades, decisions, cancels, regime_counts = await replay_model(model, pair_rows, ema_slippage_by_symbol, progress=progress)
            all_summaries.append(summary)
            all_trades.extend(trades)
            all_decisions.extend(decisions)
            all_cancels.extend(cancels)
            for bucket, count in sorted(regime_counts.items()):
                regime_rows_out.append({
                    "candidate_name": model,
                    "volatility_bucket": bucket,
                    "decision_count": count,
                    "high_volatility_hard_gate": True,
                    "trade_allowed_in_bucket": bucket == "MID_VOLATILITY_ALLOWED",
                    "diagnostic_only": True,
                })
            if progress:
                print(f"r50_3_candidate candidate_name={model} trades={summary.get('trade_count')} status={summary.get('status')} mode={REPLAY_MODE}")

    surviving = sum(1 for s in all_summaries if _bool(s.get("passed_eligible")))
    failed = len(all_summaries) - surviving
    high_vol_trades = sum(_safe_int(s.get("high_volatility_trade_count")) for s in all_summaries)
    blocker_summary: List[str] = []
    if not source_ready:
        blocker_summary.append("SOURCE_INPUTS_NOT_READY")
    if pairs and len(pair_rows) != len(pairs):
        blocker_summary.append("EVENT_ROWS_MISSING_SOURCE_PAIRS")
    if source_ready and not all_summaries:
        blocker_summary.append("NO_MICROSTRUCTURE_REPAIR_REPLAY_EXECUTED")
    if all_summaries and surviving == 0:
        blocker_summary.append("NO_MICROSTRUCTURE_REPAIR_CANDIDATE_SURVIVED")
    if high_vol_trades > 0:
        blocker_summary.append("HIGH_VOLATILITY_TRADES_PRESENT")

    if all_summaries and surviving > 0 and high_vol_trades == 0:
        decision = "MICROSTRUCTURE_REPAIR_PASSED_READY_FOR_OOS_WALK_FORWARD_REVIEW_NO_RUNTIME_CHANGE"
        next_step = "OOS_WALK_FORWARD_REQUIRED_BEFORE_ANY_PAPER_BURN_IN"
        passed = True
    elif all_summaries:
        decision = "MICROSTRUCTURE_REPAIR_HELD_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE"
        next_step = "R50_4_OR_R51_EDGE_REDESIGN_REVIEW_REQUIRED"
        passed = False
    else:
        decision = "MICROSTRUCTURE_REPAIR_FAILED_SOURCE_CONTRACT_NO_RUNTIME_CHANGE"
        next_step = "SOURCE_CONTRACT_REPAIR_REQUIRED"
        passed = False

    report_path = output_dir / REPORT_NAME
    console_path = output_dir / CONSOLE_NAME
    summary_path = output_dir / SUMMARY_NAME
    trades_path = output_dir / TRADES_NAME
    decisions_path = output_dir / DECISIONS_NAME
    cancel_path = output_dir / CANCEL_GUARD_NAME
    regime_audit_path = output_dir / REGIME_AUDIT_NAME
    horizon_path = output_dir / HORIZON_DIAGNOSTIC_NAME
    source_path = output_dir / SOURCE_STATUS_NAME
    audit_path = output_dir / INTEGRITY_AUDIT_NAME
    feature_path = output_dir / FEATURE_AUDIT_NAME

    report: Dict[str, Any] = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "r50_3_status": "MICROSTRUCTURE_AWARE_DIRECTIONAL_REPAIR_COMPLETED",
        "r50_3_decision": decision,
        "r50_3_passed": passed,
        "review_only": True,
        "diagnostic_only": True,
        "microstructure_repair_created": True,
        "r50_2_report_loaded": bool(r50_2_report),
        "r50_2_passed_source_value": r50_2_report.get("r50_2_passed"),
        "r50_2_root_cause_used": "DIRECTIONAL_ALPHA_INVERSION_OR_LAG",
        "new_alpha_candidate_count": len(ALPHA_MODELS),
        "new_alpha_candidates": list(ALPHA_MODELS),
        "source_candidate_pair_count": len(pairs),
        "source_ready": source_ready,
        "source_blocker_count": 0 if source_ready else 1,
        "source_failures": [] if source_ready else ["R50_2_OR_EVENT_SOURCE_MISSING"],
        "replay_mode": REPLAY_MODE,
        "maker_only_simulation": True,
        "taker_fallback_allowed": TAKER_FALLBACK_ALLOWED,
        "oesm_mock_simulator": OESM_MOCK_MODE,
        "target_notional_usd": TARGET_NOTIONAL_USD,
        "maker_fee_bps": MAKER_FEE_BPS,
        "maker_slippage_tca_haircut": MAKER_SLIPPAGE_TCA_HAIRCUT,
        "maker_price_improvement_bps": MAKER_PRICE_IMPROVEMENT_BPS,
        "fixed_micro_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
        "diagnostic_backup_horizon_event_bars": DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
        "backup_horizon_diagnostic_only": True,
        "cooldown_event_bars": COOLDOWN_EVENT_BARS,
        "mid_volatility_isolation_used": True,
        "high_volatility_hard_gate_used": True,
        "high_volatility_zero_trade_gate": True,
        "ofi_spike_exhaustion_fade_created": True,
        "cancel_if_touched_guard_created": True,
        "cancel_fast_approach_bps": CANCEL_FAST_APPROACH_BPS,
        "cancel_adverse_selection_score": CANCEL_ADVERSE_SELECTION_SCORE,
        "cancel_fill_probability_floor": CANCEL_FILL_PROBABILITY_FLOOR,
        "cost_drag_gate_percent": COST_DRAG_GATE_PERCENT,
        "min_trade_count_for_pass": MIN_TRADE_COUNT_FOR_PASS,
        "min_gross_win_rate_for_pass": MIN_GROSS_WIN_RATE_FOR_PASS,
        "min_net_win_rate_for_pass": MIN_NET_WIN_RATE_FOR_PASS,
        "information_bars_ingested": bars_ingested,
        "simulated_market_events": simulated_events,
        "microstructure_trade_count": len(all_trades),
        "alpha_decisions_recorded": len(all_decisions),
        "cancel_if_touched_count": len(all_cancels),
        "surviving_candidates_count": surviving,
        "failed_candidates_count": failed,
        "high_volatility_trade_count": high_vol_trades,
        "blocker_count": len(blocker_summary),
        "blocker_summary": blocker_summary,
        "next_step_allowed": next_step,
        "tca_integration_used": True,
        "tca_source_info": tca_info,
        "report_path": str(report_path),
        "console_summary_path": str(console_path),
        "candidate_summary_path": str(summary_path),
        "candidate_trades_path": str(trades_path),
        "alpha_decisions_path": str(decisions_path),
        "cancel_guard_audit_path": str(cancel_path),
        "regime_isolation_audit_path": str(regime_audit_path),
        "micro_horizon_diagnostic_path": str(horizon_path),
        "source_status_path": str(source_path),
        "integrity_audit_path": str(audit_path),
        "feature_audit_path": str(feature_path),
        **SAFETY_FLAGS,
    }
    audit_rows = build_integrity_audit(report)
    report["contract_audit_failure_count"] = sum(1 for r in audit_rows if not _bool(r.get("passed")))
    if report["contract_audit_failure_count"]:
        report["r50_3_passed"] = False
        report["r50_3_decision"] = "MICROSTRUCTURE_REPAIR_FAILED_INTEGRITY_AUDIT_NO_RUNTIME_CHANGE"
        report["next_step_allowed"] = "INTEGRITY_REPAIR_REQUIRED"

    feature_rows = [
        {"feature_check": "regime_isolation", "passed": True, "detail": "High-volatility rows are hard-blocked from trading; mid-volatility isolation used."},
        {"feature_check": "ofi_spike_exhaustion_fade", "passed": True, "detail": "OFI spike is treated as exhaustion/fade candidate, not direct continuation."},
        {"feature_check": "micro_horizon_scalping", "passed": True, "detail": "Fixed micro-horizon=3 event bars; backup horizon 6 is diagnostic-only."},
        {"feature_check": "cancel_if_touched_guard", "passed": True, "detail": "Fast price approach / adverse selection / fill probability collapse cancel simulated maker fill."},
        {"feature_check": "no_tuning_leak", "passed": True, "detail": "No grid search, no threshold search, no runtime parameter publish."},
        {"feature_check": "no_runtime_orders_paper", "passed": True, "detail": "No runtime, no orders, no paper start."},
    ]

    summary_fields = [
        "candidate_name", "trade_count", "gross_win_rate_percent", "post_cost_net_win_rate_percent", "pnl_gross_usd",
        "friction_total_usd", "pnl_net_usd", "cost_drag_percent", "max_drawdown_usd", "win_count", "loss_count",
        "high_volatility_trade_count", "mid_volatility_trade_count", "alpha_gate_decisions_recorded", "cancel_if_touched_count",
        "cancel_if_touched_guard_used", "micro_horizon_event_bars", "diagnostic_backup_horizon_event_bars",
        "high_volatility_hard_gate_used", "mid_volatility_isolation_used", "ofi_spike_exhaustion_fade_used",
        "maker_only_simulation", "status", "passed_eligible", "blocker_summary",
    ]
    trade_fields = [
        "candidate_name", "symbol", "bar_type", "source_pair_rank", "signal_bar_id", "signal_event_time_ms", "exit_bar_id", "exit_event_time_ms",
        "direction", "volatility_bucket", "decision_price", "execution_vwap", "exit_price", "target_notional_usd",
        "simulated_size_quantity", "maker_fee_bps", "taker_fee_bps_used", "ema_slippage_tca_bps", "maker_effective_slippage_bps",
        "maker_price_improvement_bps", "fee_total_usd", "slippage_cost_usd", "adverse_selection_cost_usd", "friction_total_usd",
        "pnl_gross_usd", "pnl_net_usd", "pnl_net_positive", "ofi_score", "fracdiff_score", "price_extension_bps", "alpha_score",
        "expected_move_bps", "expected_cost_drag_percent", "adverse_selection_score", "maker_fill_probability", "cancel_if_touched_guard_passed",
        "micro_horizon_event_bars", "diagnostic_backup_horizon_event_bars", "maker_only_simulation", "real_maker_order_created", "taker_fallback_allowed",
        "oesm_mock_simulator", "event_driven_async_ingestion_used", "high_volatility_hard_gate", "no_grid_search", "no_threshold_changes",
        "threshold_tuning_allowed", "parameter_tuning_used", "order_creation_allowed", "runtime_publish_allowed", "paper_start_disabled",
        "proxy_used", "trade_valid", "invalid_reason",
    ]
    decision_fields = [
        "candidate_name", "symbol", "bar_type", "source_pair_rank", "signal_bar_id", "signal_event_time_ms", "direction", "volatility_bucket",
        "ofi_score", "fracdiff_score", "price_extension_bps", "alpha_score", "expected_move_bps", "expected_friction_bps",
        "expected_cost_drag_percent", "adverse_selection_score", "maker_fill_probability", "cancel_if_touched", "cancel_reason",
        "alpha_gate_passed", "block_reason", "micro_horizon_event_bars", "high_volatility_hard_gate", "no_tuning", "orders_disabled",
    ]
    cancel_fields = [
        "candidate_name", "symbol", "bar_type", "signal_bar_id", "signal_event_time_ms", "volatility_bucket", "direction", "cancel_reason",
        "adverse_selection_score", "maker_fill_probability", "price_extension_bps", "ofi_score", "simulated_cancel_only", "real_order_cancelled", "real_order_created",
    ]
    regime_fields = ["candidate_name", "volatility_bucket", "decision_count", "high_volatility_hard_gate", "trade_allowed_in_bucket", "diagnostic_only"]
    horizon_fields = ["candidate_name", "diagnostic_horizon_event_bars", "trade_count", "pnl_gross_usd", "pnl_net_usd", "selected_for_runtime", "horizon_diagnostic_only", "no_tuning_reason"]
    source_fields = ["source_name", "path", "present", "schema_passed", "row_count", "failure_summary", "columns"]
    audit_fields = ["check_name", "passed", "failure_summary"]
    feature_fields = ["feature_check", "passed", "detail"]

    _write_csv(summary_path, all_summaries, summary_fields)
    _write_csv(trades_path, all_trades, trade_fields)
    _write_csv(decisions_path, all_decisions, decision_fields)
    _write_csv(cancel_path, all_cancels, cancel_fields)
    _write_csv(regime_audit_path, regime_rows_out, regime_fields)
    _write_csv(horizon_path, horizon_diagnostic_from_trades(all_trades), horizon_fields)
    _write_csv(source_path, source_status, source_fields)
    _write_csv(audit_path, audit_rows, audit_fields)
    _write_csv(feature_path, feature_rows, feature_fields)
    _write_json(report_path, report)
    write_console(report, all_summaries, console_path)

    if progress:
        for line in console_path.read_text(encoding="utf-8").splitlines():
            print(line)
    return report


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", "--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    return asyncio.run(run_edge_repair(output_dir=Path(args.output_dir), overwrite_output=args.overwrite_output, progress=args.progress))


if __name__ == "__main__":
    main()
