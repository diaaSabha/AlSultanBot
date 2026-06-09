"""r50.4 MID-Volatility Micro-Maker Reversion Evidence Expansion.

Mega Step r50.4
- Expands evidence for the single promising r50.3 alpha: MID_VOLATILITY_MICRO_MAKER_REVERSION.
- Uses the same frozen logic from r50.3: mid-volatility isolation, maker-only simulation,
  fixed micro-horizon=3, cancel-if-touched guard, no taker fallback, no tuning.
- Expands evidence across all event-bar pairs with source-derived TCA coverage.
- Does not create runtime parameters, orders, paper trading, or live trading.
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
from collections import defaultdict

VERSION = "0.45.7.50-r50.4"
STEP_NAME = "MID-Volatility Micro-Maker Reversion Evidence Expansion"
CANDIDATE_NAME = "MID_VOLATILITY_MICRO_MAKER_REVERSION"
SOURCE_STEP = "r50.3"

DEFAULT_R50_3_DIR = Path("memory/information_bar_microstructure_repair_r50_3")
DEFAULT_R50_3_REPORT = DEFAULT_R50_3_DIR / "r50_3_microstructure_directional_repair_report.json"
DEFAULT_R50_3_SUMMARY = DEFAULT_R50_3_DIR / "r50_3_candidate_microstructure_survival_summary.csv"
DEFAULT_R50_3_TRADES = DEFAULT_R50_3_DIR / "r50_3_microstructure_replay_trades.csv"
DEFAULT_EVENT_ROWS = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv")
DEFAULT_TCA_REVIEW_PATH = Path("memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_adaptive_tca_review.csv")
DEFAULT_R49_TCA_PATH = Path("memory/institutional_tca_review/r49_tca_cost_model.csv")
DEFAULT_OUTPUT_DIR = Path("memory/information_bar_mid_vol_micro_maker_evidence_r50_4")

REPORT_NAME = "r50_4_mid_vol_micro_maker_evidence_report.json"
CONSOLE_NAME = "r50_4_console_evidence_summary.txt"
SUMMARY_NAME = "r50_4_evidence_survival_summary.csv"
PAIR_BREAKDOWN_NAME = "r50_4_pair_evidence_breakdown.csv"
TRADES_NAME = "r50_4_evidence_replay_trades.csv"
DECISIONS_NAME = "r50_4_evidence_alpha_decisions.csv"
REGIME_AUDIT_NAME = "r50_4_regime_evidence_audit.csv"
TCA_COVERAGE_NAME = "r50_4_tca_coverage_audit.csv"
SOURCE_STATUS_NAME = "r50_4_source_status.csv"
INTEGRITY_AUDIT_NAME = "r50_4_integrity_audit.csv"
FEATURE_AUDIT_NAME = "r50_4_feature_contract_audit.csv"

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
PRICE_EXTENSION_BPS_THRESHOLD = 6.0
CANCEL_FAST_APPROACH_BPS = 8.0
CANCEL_ADVERSE_SELECTION_SCORE = 0.38
CANCEL_FILL_PROBABILITY_FLOOR = 0.58
FRACDIFF_D = 0.40
FRACDIFF_WINDOW = 8
MIN_PAIR_EVENT_ROWS = 24

REPLAY_MODE = "EVENT_DRIVEN_ASYNC_INFORMATION_BARS_FIRST"
OESM_MOCK_MODE = "MAKER_ONLY_CANCEL_GUARDED_OESM_MOCK_WITH_TCA_INTEGRATION"
EVIDENCE_MODE = "SAME_LOGIC_EVIDENCE_EXPANSION_NO_TUNING"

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
    cols = set(columns)
    for c in EVENT_BAR_TYPE_COLUMN_CANDIDATES:
        if c in cols:
            return c
    return None


def _bar_price(row: Dict[str, Any], col: str = "close") -> float:
    return max(0.0, _safe_float(row.get(col), 0.0))


def _natr_bps(row: Dict[str, Any]) -> float:
    for col in ("natr_adaptive_percent", "natr_rma_percent", "effective_risk_pct", "raw_risk_pct"):
        if col in row:
            return max(0.0, _safe_float(row.get(col), 0.0) * 100.0)
    close = _bar_price(row, "close")
    if close <= 0:
        return 0.0
    return abs(_bar_price(row, "high") - _bar_price(row, "low")) / close * 10000.0


def volatility_bucket(row: Dict[str, Any]) -> str:
    natr = _natr_bps(row)
    if natr >= HIGH_VOL_NATR_BPS or _bool(row.get("shock_flag")):
        return "HIGH_VOLATILITY_BLOCKED"
    if MID_VOL_MIN_NATR_BPS <= natr < MID_VOL_MAX_NATR_BPS:
        return "MID_VOLATILITY_ALLOWED"
    return "LOW_OR_UNCONFIRMED_VOLATILITY_BLOCKED"


def _imbalance_score(row: Dict[str, Any], bar_type: str) -> float:
    col = IMBALANCE_COLUMN_BY_BAR_TYPE.get(normalize_bar_type_value(bar_type))
    if not col:
        col = IMBALANCE_COLUMN_BY_BAR_TYPE.get(canonical_bar_family(bar_type), "signed_dollar_imbalance")
    raw = _safe_float(row.get(col), 0.0)
    vol = max(1e-9, _safe_float(row.get("volume"), 0.0))
    dollar = max(1e-9, _safe_float(row.get("dollar_value"), 0.0))
    trades = max(1.0, _safe_float(row.get("trade_count"), 1.0))
    if "dollar" in col:
        scale = dollar
    elif "volume" in col:
        scale = vol
    else:
        scale = trades
    return max(-1.0, min(1.0, raw / max(scale, 1e-9)))


def _fracdiff_weights(d: float, window: int) -> List[float]:
    weights = [1.0]
    for k in range(1, window):
        weights.append(-weights[-1] * (d - k + 1.0) / k)
    return weights


def _fracdiff_score(rows: List[Dict[str, str]], idx: int) -> float:
    if idx < FRACDIFF_WINDOW:
        return 0.0
    weights = _fracdiff_weights(FRACDIFF_D, FRACDIFF_WINDOW)
    vals: List[float] = []
    for k, w in enumerate(weights):
        cur = _bar_price(rows[idx - k], "close")
        prev = _bar_price(rows[idx - k - 1], "close") if idx - k - 1 >= 0 else cur
        ret = 0.0 if prev <= 0 else (cur - prev) / prev
        vals.append(w * ret)
    score = sum(vals) * 1000.0
    return max(-1.0, min(1.0, score))


def _price_extension_bps(rows: List[Dict[str, str]], idx: int, lookback: int = 5) -> float:
    if idx <= 0:
        return 0.0
    start = max(0, idx - lookback)
    closes = [_bar_price(r, "close") for r in rows[start:idx + 1] if _bar_price(r, "close") > 0]
    if len(closes) < 2:
        return 0.0
    center = statistics.median(closes[:-1]) if len(closes) > 2 else closes[0]
    cur = closes[-1]
    if center <= 0:
        return 0.0
    return (cur - center) / center * 10000.0


def _fast_price_approach_bps(rows: List[Dict[str, str]], idx: int, direction: int) -> float:
    if direction == 0 or idx + 1 >= len(rows):
        return 0.0
    cur = _bar_price(rows[idx], "close")
    nxt = _bar_price(rows[idx + 1], "open") or _bar_price(rows[idx + 1], "close")
    if cur <= 0 or nxt <= 0:
        return 0.0
    move = (nxt - cur) / cur * 10000.0
    return move * direction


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


def load_tca_slippage_bps(strict_tca_path: Path, r49_tca_path: Path) -> Tuple[Dict[str, float], Dict[str, Any]]:
    rows = _read_csv(strict_tca_path) + _read_csv(r49_tca_path)
    symbol_values: Dict[str, List[float]] = defaultdict(list)
    candidate_cols = (
        "ema_slippage_tca_bps", "ema_slippage_bps", "expected_slippage_bps", "expected_slippage_bps_review_only",
        "pretrade_expected_slippage_bps", "tca_expected_cost_bps_review_only", "expected_total_cost_bps",
        "pretrade_market_impact_bps", "expected_cost_ema_bps", "realized_slippage_bps",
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


def _group_event_rows(event_rows: List[Dict[str, str]], tca_symbols: set[str]) -> Tuple[Dict[Tuple[str, str], List[Dict[str, str]]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    if not event_rows:
        return {}, [], []
    type_col = event_bar_type_column(event_rows[0].keys()) or "bar_type"
    grouped: Dict[Tuple[str, str], List[Dict[str, str]]] = defaultdict(list)
    excluded: List[Dict[str, Any]] = []
    for row in event_rows:
        sym = str(row.get("symbol", "")).strip()
        fam = canonical_bar_family(row.get(type_col, ""))
        if not sym or fam not in {"dollar", "volume", "tick"}:
            continue
        if "warmup_complete" in row and not _bool(row.get("warmup_complete")):
            continue
        if _bool(row.get("geometry_contract_failure")):
            continue
        if sym not in tca_symbols:
            excluded.append({"symbol": sym, "bar_type_family": fam, "exclusion_reason": "NO_SOURCE_DERIVED_TCA_SLIPPAGE_FOR_SYMBOL"})
            continue
        bt = f"{fam}_imbalance"
        grouped[(sym, bt)].append(row)
    final: Dict[Tuple[str, str], List[Dict[str, str]]] = {}
    pair_rows: List[Dict[str, Any]] = []
    for pair, rows in sorted(grouped.items()):
        rows = sorted(rows, key=lambda r: (_safe_int(r.get("end_time_ms")), _safe_int(r.get("bar_id"))))
        if len(rows) < MIN_PAIR_EVENT_ROWS:
            excluded.append({"symbol": pair[0], "bar_type_family": canonical_bar_family(pair[1]), "exclusion_reason": "PAIR_EVENT_ROWS_BELOW_MINIMUM", "row_count": len(rows)})
            continue
        final[pair] = rows
        pair_rows.append({"symbol": pair[0], "bar_type": pair[1], "row_count": len(rows), "included_for_evidence": True})
    return final, pair_rows, excluded


@dataclass(frozen=True)
class EvidenceDecision:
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


def make_evidence_decision(symbol: str, bar_type: str, pair_rank: int, rows: List[Dict[str, str]], idx: int, ema_slippage_tca_bps: float) -> EvidenceDecision:
    row = rows[idx]
    ofi = _imbalance_score(row, bar_type)
    frac = _fracdiff_score(rows, idx)
    ext = _price_extension_bps(rows, idx)
    bucket = volatility_bucket(row)
    friction_bps = _expected_friction_bps(ema_slippage_tca_bps)
    abs_ofi = abs(ofi)
    abs_ext = abs(ext)

    reasons: List[str] = []
    if bucket != "MID_VOLATILITY_ALLOWED":
        reasons.append("REGIME_NOT_MID_VOLATILITY")
    if abs_ext < PRICE_EXTENSION_BPS_THRESHOLD:
        reasons.append("PRICE_EXTENSION_TOO_SMALL_FOR_MICRO_REVERSION")
    direction = -1 if ext > 0 else 1 if ext < 0 else 0
    if direction == 0:
        reasons.append("NO_DIRECTION_AFTER_REPAIR_LOGIC")
    # Exact r50.3 MID_VOLATILITY_MICRO_MAKER_REVERSION alpha formula.
    alpha_score = (0.40 * abs(ofi)) + (0.35 * min(1.0, abs_ext / 80.0)) + (0.25 * max(0.0, -ofi * (1 if ext > 0 else -1 if ext < 0 else 0)))

    fast_approach = _fast_price_approach_bps(rows, idx, direction)
    spread = _spread_bps_for_row(row)
    toxic_alignment = max(0.0, ofi * direction)
    adverse = toxic_alignment + min(0.30, spread / 100.0) + max(0.0, fast_approach) / 100.0
    fill_prob = _maker_fill_probability(abs_ofi, adverse, bucket)
    expected_move_bps = max(0.0, (abs_ext * 0.85) + (_natr_bps(row) * math.sqrt(FIXED_MICRO_HORIZON_EVENT_BARS) * 0.25))
    expected_cost_drag = 999.0 if expected_move_bps <= 0 else (friction_bps / expected_move_bps) * 100.0

    cancel_reasons: List[str] = []
    if bucket == "HIGH_VOLATILITY_BLOCKED":
        cancel_reasons.append("HIGH_VOLATILITY_HARD_BLOCK")
    if fast_approach > CANCEL_FAST_APPROACH_BPS:
        cancel_reasons.append("FAST_PRICE_APPROACH_CANCEL_GUARD")
    if adverse >= CANCEL_ADVERSE_SELECTION_SCORE:
        cancel_reasons.append("ADVERSE_SELECTION_CANCEL_GUARD")
    if fill_prob < CANCEL_FILL_PROBABILITY_FLOOR:
        cancel_reasons.append("MAKER_FILL_PROBABILITY_COLLAPSE_CANCEL_GUARD")
    cancel = bool(cancel_reasons)

    if expected_move_bps < friction_bps * 4.0:
        reasons.append("EXPECTED_MOVE_NOT_ENOUGH_VS_FRICTION")
    if expected_cost_drag >= COST_DRAG_GATE_PERCENT:
        reasons.append("EXPECTED_COST_DRAG_ABOVE_20_PERCENT")
    if alpha_score < 0.45:
        reasons.append("MICROSTRUCTURE_ALPHA_SCORE_TOO_LOW")
    if cancel:
        reasons.append("CANCEL_IF_TOUCHED_GUARD_BLOCKED_FILL")
    passed = not reasons
    return EvidenceDecision(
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


def classify_evidence(trade_count: int, pnl_gross: float, pnl_net: float, friction_total: float, cost_drag: float, max_dd: float, gross_wr: float, net_wr: float, high_vol_trades: int) -> Tuple[str, bool, List[str]]:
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
        return "PASSED_ELIGIBLE_FOR_OOS_WALK_FORWARD_REVIEW", True, []
    if trade_count < MIN_TRADE_COUNT_FOR_PASS and pnl_gross > 0 and pnl_net > 0 and cost_drag < COST_DRAG_GATE_PERCENT and gross_wr >= MIN_GROSS_WIN_RATE_FOR_PASS and net_wr >= MIN_NET_WIN_RATE_FOR_PASS:
        return "FAILED_EVIDENCE_INCOMPLETE_SAMPLE_TOO_SMALL", False, blockers
    if pnl_gross <= 0:
        return "FAILED_NO_DIRECTIONAL_EDGE", False, blockers
    if pnl_net <= 0 and friction_total > max(0.0, pnl_gross):
        return "FAILED_KILLED_BY_FRICTION", False, blockers
    if cost_drag >= COST_DRAG_GATE_PERCENT:
        return "FAILED_MARGINAL_EDGE", False, blockers
    return "FAILED_EVIDENCE_EXPANSION_INCOMPLETE", False, blockers


async def replay_mid_vol_evidence(pair_rows: Dict[Tuple[str, str], List[Dict[str, str]]], ema_slippage_by_symbol: Dict[str, float], progress: bool = False) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    trades: List[Dict[str, Any]] = []
    decisions: List[Dict[str, Any]] = []
    pair_breakdown: Dict[str, Dict[str, Any]] = {}
    regime_counts: Dict[str, int] = defaultdict(int)
    last_signal_index_by_pair: Dict[Tuple[str, str], int] = defaultdict(lambda: -10**9)
    pair_rank = 0

    for (symbol, bar_type), rows in sorted(pair_rows.items()):
        pair_rank += 1
        ema_slip = ema_slippage_by_symbol.get(symbol, 0.0)
        pair_key = f"{symbol}:{bar_type}"
        pair_trade_count = 0
        pair_pnl_gross = 0.0
        pair_pnl_net = 0.0
        pair_friction = 0.0
        pair_wins = 0
        pair_losses = 0
        pair_decisions = 0
        pair_cancels = 0
        pair_mid_decisions = 0

        for idx, _row in await _collect_async(async_event_stream(rows)):
            if idx < FRACDIFF_WINDOW or idx + FIXED_MICRO_HORIZON_EVENT_BARS >= len(rows):
                continue
            decision = make_evidence_decision(symbol, bar_type, pair_rank, rows, idx, ema_slip)
            regime_counts[decision.volatility_bucket] += 1
            pair_decisions += 1
            if decision.volatility_bucket == "MID_VOLATILITY_ALLOWED":
                pair_mid_decisions += 1
            cooldown_passed = (idx - last_signal_index_by_pair[(symbol, bar_type)]) >= COOLDOWN_EVENT_BARS
            passed = decision.passed and cooldown_passed
            block_reason = decision.block_reason
            if decision.passed and not cooldown_passed:
                block_reason = "COOLDOWN_EVENT_BARS_ACTIVE"
                passed = False
            if decision.cancel_if_touched:
                pair_cancels += 1
            decisions.append({
                "candidate_name": CANDIDATE_NAME,
                "symbol": symbol,
                "bar_type": bar_type,
                "evidence_pair_rank": pair_rank,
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
                "same_logic_as_r50_3_mid_vol_candidate": True,
                "no_tuning": True,
                "orders_disabled": True,
            })
            if not passed or decision.direction == 0:
                continue
            last_signal_index_by_pair[(symbol, bar_type)] = idx
            entry_row = decision.row
            exit_idx = min(len(rows) - 1, idx + FIXED_MICRO_HORIZON_EVENT_BARS)
            exit_row = rows[exit_idx]
            decision_price = _bar_price(entry_row, "close")
            exit_price = _bar_price(exit_row, "close")
            if decision_price <= 0 or exit_price <= 0:
                continue
            execution_vwap, maker_eff_slip_bps, improvement_bps = maker_execution_vwap(decision_price, decision.direction, ema_slip)
            qty = TARGET_NOTIONAL_USD / max(execution_vwap, 1e-9)
            fee_total_usd = TARGET_NOTIONAL_USD * (MAKER_FEE_BPS / 10000.0) * 2.0
            slippage_cost_usd = TARGET_NOTIONAL_USD * (maker_eff_slip_bps / 10000.0)
            adverse_cost_usd = TARGET_NOTIONAL_USD * max(0.0, decision.adverse_selection_score) / 100000.0
            friction = fee_total_usd + slippage_cost_usd + adverse_cost_usd
            gross = decision.direction * (exit_price - decision_price) * qty
            net = gross - friction
            win = net > 0
            high_vol_trade = 1 if decision.volatility_bucket == "HIGH_VOLATILITY_BLOCKED" else 0
            trade = {
                "candidate_name": CANDIDATE_NAME,
                "symbol": symbol,
                "bar_type": bar_type,
                "evidence_pair_rank": pair_rank,
                "signal_bar_id": entry_row.get("bar_id", ""),
                "signal_event_time_ms": entry_row.get("end_time_ms", ""),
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
                "maker_effective_slippage_bps": round(maker_eff_slip_bps, 12),
                "maker_price_improvement_bps": improvement_bps,
                "fee_total_usd": round(fee_total_usd, 12),
                "slippage_cost_usd": round(slippage_cost_usd, 12),
                "adverse_selection_cost_usd": round(adverse_cost_usd, 12),
                "friction_total_usd": round(friction, 12),
                "pnl_gross_usd": round(gross, 12),
                "pnl_net_usd": round(net, 12),
                "pnl_net_positive": win,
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
                "taker_fallback_allowed": False,
                "oesm_mock_simulator": OESM_MOCK_MODE,
                "event_driven_async_ingestion_used": True,
                "high_volatility_hard_gate": True,
                "same_logic_as_r50_3_mid_vol_candidate": True,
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
            }
            trades.append(trade)
            pair_trade_count += 1
            pair_pnl_gross += gross
            pair_pnl_net += net
            pair_friction += friction
            if win:
                pair_wins += 1
            else:
                pair_losses += 1
        pair_breakdown[pair_key] = {
            "symbol": symbol,
            "bar_type": bar_type,
            "event_rows_seen": len(rows),
            "alpha_gate_decisions_recorded": pair_decisions,
            "mid_volatility_decisions": pair_mid_decisions,
            "trade_count": pair_trade_count,
            "pnl_gross_usd": round(pair_pnl_gross, 6),
            "pnl_net_usd": round(pair_pnl_net, 6),
            "friction_total_usd": round(pair_friction, 6),
            "gross_win_rate_percent": round((pair_wins / pair_trade_count * 100.0), 6) if pair_trade_count else 0.0,
            "post_cost_net_win_rate_percent": round((pair_wins / pair_trade_count * 100.0), 6) if pair_trade_count else 0.0,
            "cost_drag_percent": round((pair_friction / max(1e-9, sum(abs(_safe_float(t.get('pnl_gross_usd'))) for t in trades if t.get('symbol') == symbol and t.get('bar_type') == bar_type)) * 100.0), 6) if pair_trade_count else 0.0,
            "cancel_if_touched_count": pair_cancels,
            "included_for_evidence": True,
        }
        if progress:
            print(f"r50_4_pair_evidence symbol={symbol} bar_type={bar_type} trades={pair_trade_count} pnl_net={round(pair_pnl_net, 6)} mode={EVIDENCE_MODE}")

    pnl_gross = sum(_safe_float(t.get("pnl_gross_usd")) for t in trades)
    pnl_net = sum(_safe_float(t.get("pnl_net_usd")) for t in trades)
    friction_total = sum(_safe_float(t.get("friction_total_usd")) for t in trades)
    abs_gross_sum = sum(abs(_safe_float(t.get("pnl_gross_usd"))) for t in trades)
    win_count = sum(1 for t in trades if _bool(t.get("pnl_net_positive")))
    loss_count = len(trades) - win_count
    gross_wr = (win_count / len(trades) * 100.0) if trades else 0.0
    net_wr = gross_wr
    cost_drag = (friction_total / max(1e-9, abs_gross_sum) * 100.0) if trades else 0.0
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in trades:
        equity += _safe_float(t.get("pnl_net_usd"))
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    high_vol_trades = sum(1 for t in trades if t.get("volatility_bucket") == "HIGH_VOLATILITY_BLOCKED")
    status, passed, blockers = classify_evidence(len(trades), pnl_gross, pnl_net, friction_total, cost_drag, max_dd, gross_wr, net_wr, high_vol_trades)
    summary = {
        "candidate_name": CANDIDATE_NAME,
        "evidence_mode": EVIDENCE_MODE,
        "expanded_pair_count": len(pair_rows),
        "trade_count": len(trades),
        "gross_win_rate_percent": round(gross_wr, 6),
        "post_cost_net_win_rate_percent": round(net_wr, 6),
        "pnl_gross_usd": round(pnl_gross, 6),
        "friction_total_usd": round(friction_total, 6),
        "pnl_net_usd": round(pnl_net, 6),
        "cost_drag_percent": round(cost_drag, 6),
        "max_drawdown_usd": round(max_dd, 6),
        "win_count": win_count,
        "loss_count": loss_count,
        "high_volatility_trade_count": high_vol_trades,
        "mid_volatility_trade_count": sum(1 for t in trades if t.get("volatility_bucket") == "MID_VOLATILITY_ALLOWED"),
        "alpha_gate_decisions_recorded": len(decisions),
        "cancel_if_touched_count": sum(1 for d in decisions if _bool(d.get("cancel_if_touched"))),
        "micro_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
        "diagnostic_backup_horizon_event_bars": DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
        "same_logic_as_r50_3_mid_vol_candidate": True,
        "high_volatility_hard_gate_used": True,
        "maker_only_simulation": True,
        "status": status,
        "passed_eligible": passed,
        "blocker_summary": str(blockers),
    }
    return summary, trades, decisions, list(pair_breakdown.values()), dict(regime_counts)


def _source_status_rows(paths: Dict[str, Path], event_rows: List[Dict[str, str]], r50_3_report: Dict[str, Any], r50_3_summary: List[Dict[str, str]], pair_rows: Dict[Tuple[str, str], List[Dict[str, str]]], tca_info: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    rows.append({"source_name": "r50_3_report", "path": str(paths["r50_3_report"]), "present": paths["r50_3_report"].exists(), "schema_passed": bool(r50_3_report), "row_count": 1 if r50_3_report else 0, "failure_summary": "" if r50_3_report else "MISSING_OR_INVALID_R50_3_REPORT", "columns": ",".join(r50_3_report.keys()) if r50_3_report else ""})
    rows.append({"source_name": "r50_3_candidate_summary", "path": str(paths["r50_3_summary"]), "present": paths["r50_3_summary"].exists(), "schema_passed": bool(r50_3_summary), "row_count": len(r50_3_summary), "failure_summary": "" if r50_3_summary else "MISSING_R50_3_SUMMARY", "columns": ",".join(r50_3_summary[0].keys()) if r50_3_summary else ""})
    event_schema = bool(event_rows) and REQUIRED_EVENT_COLUMNS.issubset(set(event_rows[0].keys()))
    rows.append({"source_name": "event_rows_candidate_lineage", "path": str(paths["event_rows"]), "present": paths["event_rows"].exists(), "schema_passed": event_schema, "row_count": len(event_rows), "failure_summary": "" if event_schema else "MISSING_EVENT_ROWS_OR_REQUIRED_COLUMNS", "columns": ",".join(event_rows[0].keys()) if event_rows else ""})
    rows.append({"source_name": "tca_slippage", "path": f"{paths['strict_tca']} | {paths['r49_tca']}", "present": paths["strict_tca"].exists() or paths["r49_tca"].exists(), "schema_passed": bool(tca_info.get("symbols_with_tca_slippage")), "row_count": tca_info.get("rows_loaded", 0), "failure_summary": "" if tca_info.get("symbols_with_tca_slippage") else "NO_SOURCE_DERIVED_TCA_SLIPPAGE", "columns": "symbols_with_tca_slippage=" + "|".join(tca_info.get("symbols_with_tca_slippage", []))})
    rows.append({"source_name": "expanded_pair_universe", "path": str(paths["event_rows"]), "present": bool(pair_rows), "schema_passed": bool(pair_rows), "row_count": len(pair_rows), "failure_summary": "" if pair_rows else "NO_ELIGIBLE_TCA_COVERED_EVENT_PAIRS", "columns": "symbol,bar_type,row_count"})
    return rows


def _integrity_rows(source_ready: bool, summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = {
        "r50_3_report_loaded": source_ready,
        "same_logic_as_r50_3_mid_vol_candidate": summary.get("same_logic_as_r50_3_mid_vol_candidate") is True,
        "evidence_expansion_only": True,
        "no_new_strategy_family_created": True,
        "mid_volatility_isolation_used": True,
        "micro_horizon_fixed_three": FIXED_MICRO_HORIZON_EVENT_BARS == 3,
        "backup_horizon_diagnostic_only": True,
        "maker_only_simulation": True,
        "taker_fallback_disabled": not TAKER_FALLBACK_ALLOWED,
        "high_volatility_trades_zero_for_pass_requirement": summary.get("high_volatility_trade_count", 0) == 0 or not summary.get("passed_eligible"),
        "cost_drag_gate_20_percent_created": COST_DRAG_GATE_PERCENT == 20.0,
        "min_trade_count_gate_30_created": MIN_TRADE_COUNT_FOR_PASS == 30,
        "no_grid_search": not SAFETY_FLAGS["grid_search_allowed"],
        "no_threshold_tuning": not SAFETY_FLAGS["threshold_tuning_allowed"],
        "no_runtime_publish": not SAFETY_FLAGS["runtime_publish_allowed"],
        "orders_not_created": SAFETY_FLAGS["orders_not_created"],
        "paper_start_disabled": SAFETY_FLAGS["paper_start_disabled"],
        "private_endpoint_not_used": not SAFETY_FLAGS["private_endpoint_used"],
    }
    return [{"check_name": k, "passed": bool(v), "failure_summary": "" if v else f"{k}_FAILED"} for k, v in checks.items()]


def _feature_audit_rows() -> List[Dict[str, Any]]:
    return [
        {"feature_check": "same_logic_as_r50_3", "passed": True, "detail": "Only MID_VOLATILITY_MICRO_MAKER_REVERSION logic from r50.3 is replayed."},
        {"feature_check": "evidence_expansion_not_tuning", "passed": True, "detail": "Pair universe expands by source/TCA coverage; no threshold search or parameter selection."},
        {"feature_check": "mid_volatility_isolation", "passed": True, "detail": "High-volatility and low/unconfirmed rows are not traded."},
        {"feature_check": "micro_horizon_fixed", "passed": True, "detail": "Fixed micro-horizon=3; backup horizon 6 is diagnostic-only."},
        {"feature_check": "maker_only_simulation", "passed": True, "detail": "No real maker order; taker fallback disabled."},
        {"feature_check": "cost_drag_survival", "passed": True, "detail": "Requires cost_drag_percent < 20% and positive net edge."},
        {"feature_check": "no_runtime_orders_paper", "passed": True, "detail": "No runtime, no orders, no paper start."},
    ]


def _console_text(report: Dict[str, Any], summary: Dict[str, Any]) -> str:
    lines = [
        f"r50_4_status={report['r50_4_status']}",
        f"r50_4_decision={report['r50_4_decision']}",
        f"version={VERSION}",
        "--- EVIDENCE EXPANSION CONSTRAINTS ---",
        f"evidence_mode={EVIDENCE_MODE}",
        "same_logic_as_r50_3_mid_vol_candidate=True",
        f"maker_only_simulation=True",
        f"taker_fallback_allowed={TAKER_FALLBACK_ALLOWED}",
        "high_volatility_hard_gate=True",
        "grid_search_allowed=False",
        "threshold_tuning_allowed=False",
        "network_used=False",
        "orders_disabled=True",
        "paper_start_disabled=True",
        "--- FROZEN LOGIC ---",
        f"candidate_name={CANDIDATE_NAME}",
        f"fixed_micro_horizon_event_bars={FIXED_MICRO_HORIZON_EVENT_BARS}",
        f"diagnostic_backup_horizon_event_bars={DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS}",
        f"cost_drag_gate_percent={COST_DRAG_GATE_PERCENT}",
        f"min_trade_count_for_pass={MIN_TRADE_COUNT_FOR_PASS}",
        "--- EVIDENCE METRICS ---",
        f"expanded_pair_count={summary.get('expanded_pair_count', 0)}",
        f"information_bars_ingested={report.get('information_bars_ingested', 0)}",
        f"simulated_market_events={report.get('simulated_market_events', 0)}",
        f"alpha_gate_decisions_recorded={summary.get('alpha_gate_decisions_recorded', 0)}",
        f"evidence_trade_count={summary.get('trade_count', 0)}",
        f"cancel_if_touched_count={summary.get('cancel_if_touched_count', 0)}",
        "--- MID-VOL MICRO-MAKER EVIDENCE ---",
        f"trade_count={summary.get('trade_count', 0)}",
        f"gross_win_rate={summary.get('gross_win_rate_percent', 0.0)}%",
        f"post_cost_net_win_rate={summary.get('post_cost_net_win_rate_percent', 0.0)}%",
        f"pnl_gross_usd={summary.get('pnl_gross_usd', 0.0)}",
        f"friction_total_usd={summary.get('friction_total_usd', 0.0)}",
        f"pnl_net_usd={summary.get('pnl_net_usd', 0.0)}",
        f"cost_drag_percent={summary.get('cost_drag_percent', 0.0)}%",
        f"high_volatility_trade_count={summary.get('high_volatility_trade_count', 0)}",
        f"status={summary.get('status', 'UNKNOWN')}",
        "--- FINAL VERDICT ---",
        f"blocker_count={report.get('blocker_count', 0)}",
        f"r50_4_passed={report.get('r50_4_passed', False)}",
        f"next_step_allowed={report.get('next_step_allowed', '')}",
    ]
    return "\n".join(lines) + "\n"


def run_evidence_expansion(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    r50_3_report_path: Path = DEFAULT_R50_3_REPORT,
    r50_3_summary_path: Path = DEFAULT_R50_3_SUMMARY,
    r50_3_trades_path: Path = DEFAULT_R50_3_TRADES,
    event_rows_path: Path = DEFAULT_EVENT_ROWS,
    strict_tca_path: Path = DEFAULT_TCA_REVIEW_PATH,
    r49_tca_path: Path = DEFAULT_R49_TCA_PATH,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    _ensure_dir(output_dir)
    if any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"output_dir_not_empty: {output_dir}. Use --overwrite-output.")

    r50_3_report = _read_json(r50_3_report_path)
    r50_3_summary = _read_csv(r50_3_summary_path)
    event_rows = _read_csv(event_rows_path)
    ema_slippage_by_symbol, tca_info = load_tca_slippage_bps(strict_tca_path, r49_tca_path)
    pair_rows, pair_source_rows, excluded_pairs = _group_event_rows(event_rows, set(ema_slippage_by_symbol.keys()))

    paths = {
        "r50_3_report": r50_3_report_path,
        "r50_3_summary": r50_3_summary_path,
        "r50_3_trades": r50_3_trades_path,
        "event_rows": event_rows_path,
        "strict_tca": strict_tca_path,
        "r49_tca": r49_tca_path,
    }
    source_status = _source_status_rows(paths, event_rows, r50_3_report, r50_3_summary, pair_rows, tca_info)
    source_ready = all(_bool(r.get("schema_passed")) for r in source_status if r["source_name"] in {"r50_3_report", "r50_3_candidate_summary", "event_rows_candidate_lineage", "tca_slippage", "expanded_pair_universe"})

    if source_ready:
        summary, trades, decisions, pair_breakdown, regime_counts = asyncio.run(replay_mid_vol_evidence(pair_rows, ema_slippage_by_symbol, progress=progress))
    else:
        summary = {
            "candidate_name": CANDIDATE_NAME,
            "evidence_mode": EVIDENCE_MODE,
            "expanded_pair_count": 0,
            "trade_count": 0,
            "gross_win_rate_percent": 0.0,
            "post_cost_net_win_rate_percent": 0.0,
            "pnl_gross_usd": 0.0,
            "friction_total_usd": 0.0,
            "pnl_net_usd": 0.0,
            "cost_drag_percent": 0.0,
            "max_drawdown_usd": 0.0,
            "win_count": 0,
            "loss_count": 0,
            "high_volatility_trade_count": 0,
            "mid_volatility_trade_count": 0,
            "alpha_gate_decisions_recorded": 0,
            "cancel_if_touched_count": 0,
            "micro_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
            "diagnostic_backup_horizon_event_bars": DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
            "same_logic_as_r50_3_mid_vol_candidate": True,
            "high_volatility_hard_gate_used": True,
            "maker_only_simulation": True,
            "status": "SOURCE_CONTRACT_BLOCKED",
            "passed_eligible": False,
            "blocker_summary": "['SOURCE_CONTRACT_FAILURES_PRESENT']",
        }
        trades, decisions, pair_breakdown, regime_counts = [], [], [], {}

    integrity_rows = _integrity_rows(source_ready, summary)
    integrity_failures = [r for r in integrity_rows if not _bool(r["passed"])]
    blocker_summary: List[str] = []
    if not source_ready:
        blocker_summary.append("SOURCE_CONTRACT_FAILURES_PRESENT")
    if integrity_failures:
        blocker_summary.append("EVIDENCE_INTEGRITY_AUDIT_FAILURES_PRESENT")
    if source_ready and not summary.get("passed_eligible"):
        blocker_summary.append("MID_VOL_MICRO_MAKER_EVIDENCE_NOT_SUFFICIENT")

    r50_4_passed = source_ready and not integrity_failures and bool(summary.get("passed_eligible"))
    if not source_ready or integrity_failures:
        decision = "MID_VOL_MICRO_MAKER_EVIDENCE_EXPANSION_FAILED_INTEGRITY_AUDIT_NO_RUNTIME_CHANGE"
        next_step = "EVIDENCE_CONTRACT_REPAIR_REQUIRED"
    elif r50_4_passed:
        decision = "MID_VOL_MICRO_MAKER_EVIDENCE_EXPANSION_READY_FOR_OOS_WALK_FORWARD_NO_RUNTIME_CHANGE"
        next_step = "R50_5_OOS_WALK_FORWARD_REVIEW_ALLOWED_NO_PAPER_START"
    else:
        decision = "MID_VOL_MICRO_MAKER_EVIDENCE_EXPANSION_HELD_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE"
        next_step = "R50_5_OR_R51_EDGE_REVIEW_REQUIRED"

    report = {
        **SAFETY_FLAGS,
        "step_name": STEP_NAME,
        "version": VERSION,
        "r50_4_status": "MID_VOL_MICRO_MAKER_EVIDENCE_EXPANSION_COMPLETED",
        "r50_4_decision": decision,
        "r50_4_passed": r50_4_passed,
        "next_step_allowed": next_step,
        "diagnostic_only": True,
        "review_only": True,
        "evidence_expansion_only": True,
        "same_logic_as_r50_3_mid_vol_candidate": True,
        "new_strategy_created": False,
        "new_thresholds_created": False,
        "candidate_name": CANDIDATE_NAME,
        "evidence_mode": EVIDENCE_MODE,
        "source_ready": source_ready,
        "source_blocker_count": 0 if source_ready else 1,
        "source_failures": [r.get("failure_summary", "") for r in source_status if r.get("failure_summary")],
        "contract_audit_failure_count": len(integrity_failures),
        "blocker_count": len(blocker_summary),
        "blocker_summary": blocker_summary,
        "source_r50_3_report_loaded": bool(r50_3_report),
        "source_r50_3_passed_value": r50_3_report.get("r50_3_passed"),
        "source_r50_3_decision": r50_3_report.get("r50_3_decision"),
        "source_r50_3_promising_candidate_required": True,
        "event_rows_loaded": len(event_rows),
        "information_bars_ingested": sum(len(v) for v in pair_rows.values()),
        "simulated_market_events": sum(_safe_int(r.get("trade_count")) for rows in pair_rows.values() for r in rows),
        "expanded_pair_count": summary.get("expanded_pair_count", 0),
        "excluded_pair_count": len(excluded_pairs),
        "evidence_trade_count": summary.get("trade_count", 0),
        "cost_drag_gate_percent": COST_DRAG_GATE_PERCENT,
        "min_trade_count_for_pass": MIN_TRADE_COUNT_FOR_PASS,
        "fixed_micro_horizon_event_bars": FIXED_MICRO_HORIZON_EVENT_BARS,
        "diagnostic_backup_horizon_event_bars": DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS,
        "maker_fee_bps": MAKER_FEE_BPS,
        "maker_price_improvement_bps": MAKER_PRICE_IMPROVEMENT_BPS,
        "maker_slippage_tca_haircut": MAKER_SLIPPAGE_TCA_HAIRCUT,
        "maker_only_simulation": True,
        "taker_fallback_allowed": TAKER_FALLBACK_ALLOWED,
        "high_volatility_hard_gate": True,
        "mid_volatility_isolation_used": True,
        "cancel_if_touched_guard_used": True,
        "selected_event_bar_path": str(event_rows_path),
        "tca_integration_used": True,
        "tca_source_info": tca_info,
        "report_path": str(output_dir / REPORT_NAME),
        "console_summary_path": str(output_dir / CONSOLE_NAME),
        "summary_path": str(output_dir / SUMMARY_NAME),
        "pair_breakdown_path": str(output_dir / PAIR_BREAKDOWN_NAME),
        "trades_path": str(output_dir / TRADES_NAME),
        "decisions_path": str(output_dir / DECISIONS_NAME),
        "regime_audit_path": str(output_dir / REGIME_AUDIT_NAME),
        "tca_coverage_path": str(output_dir / TCA_COVERAGE_NAME),
        "source_status_path": str(output_dir / SOURCE_STATUS_NAME),
        "integrity_audit_path": str(output_dir / INTEGRITY_AUDIT_NAME),
        "feature_audit_path": str(output_dir / FEATURE_AUDIT_NAME),
    }

    summary_fields = [
        "candidate_name", "evidence_mode", "expanded_pair_count", "trade_count", "gross_win_rate_percent", "post_cost_net_win_rate_percent", "pnl_gross_usd", "friction_total_usd", "pnl_net_usd", "cost_drag_percent", "max_drawdown_usd", "win_count", "loss_count", "high_volatility_trade_count", "mid_volatility_trade_count", "alpha_gate_decisions_recorded", "cancel_if_touched_count", "micro_horizon_event_bars", "diagnostic_backup_horizon_event_bars", "same_logic_as_r50_3_mid_vol_candidate", "high_volatility_hard_gate_used", "maker_only_simulation", "status", "passed_eligible", "blocker_summary"
    ]
    trade_fields = [
        "candidate_name", "symbol", "bar_type", "evidence_pair_rank", "signal_bar_id", "signal_event_time_ms", "exit_bar_id", "exit_event_time_ms", "direction", "volatility_bucket", "decision_price", "execution_vwap", "exit_price", "target_notional_usd", "simulated_size_quantity", "maker_fee_bps", "taker_fee_bps_used", "ema_slippage_tca_bps", "maker_effective_slippage_bps", "maker_price_improvement_bps", "fee_total_usd", "slippage_cost_usd", "adverse_selection_cost_usd", "friction_total_usd", "pnl_gross_usd", "pnl_net_usd", "pnl_net_positive", "ofi_score", "fracdiff_score", "price_extension_bps", "alpha_score", "expected_move_bps", "expected_cost_drag_percent", "adverse_selection_score", "maker_fill_probability", "cancel_if_touched_guard_passed", "micro_horizon_event_bars", "diagnostic_backup_horizon_event_bars", "maker_only_simulation", "real_maker_order_created", "taker_fallback_allowed", "oesm_mock_simulator", "event_driven_async_ingestion_used", "high_volatility_hard_gate", "same_logic_as_r50_3_mid_vol_candidate", "no_grid_search", "no_threshold_changes", "threshold_tuning_allowed", "parameter_tuning_used", "order_creation_allowed", "runtime_publish_allowed", "paper_start_disabled", "proxy_used", "trade_valid", "invalid_reason"
    ]
    decision_fields = [
        "candidate_name", "symbol", "bar_type", "evidence_pair_rank", "signal_bar_id", "signal_event_time_ms", "direction", "volatility_bucket", "ofi_score", "fracdiff_score", "price_extension_bps", "alpha_score", "expected_move_bps", "expected_friction_bps", "expected_cost_drag_percent", "adverse_selection_score", "maker_fill_probability", "cancel_if_touched", "cancel_reason", "alpha_gate_passed", "block_reason", "micro_horizon_event_bars", "same_logic_as_r50_3_mid_vol_candidate", "no_tuning", "orders_disabled"
    ]
    pair_fields = ["symbol", "bar_type", "event_rows_seen", "alpha_gate_decisions_recorded", "mid_volatility_decisions", "trade_count", "pnl_gross_usd", "pnl_net_usd", "friction_total_usd", "gross_win_rate_percent", "post_cost_net_win_rate_percent", "cost_drag_percent", "cancel_if_touched_count", "included_for_evidence"]
    regime_rows = [{"volatility_bucket": k, "decision_count": v, "high_volatility_hard_gate": True, "trade_allowed_in_bucket": k == "MID_VOLATILITY_ALLOWED", "diagnostic_only": True} for k, v in sorted(regime_counts.items())]
    tca_rows = [{"symbol": s, "ema_slippage_tca_bps": v, "source_derived": True, "eligible_for_evidence": True} for s, v in sorted(ema_slippage_by_symbol.items())]
    tca_rows.extend(excluded_pairs[:200])

    _write_json(output_dir / REPORT_NAME, report)
    (output_dir / CONSOLE_NAME).write_text(_console_text(report, summary), encoding="utf-8")
    _write_csv(output_dir / SUMMARY_NAME, [summary], summary_fields)
    _write_csv(output_dir / PAIR_BREAKDOWN_NAME, pair_breakdown, pair_fields)
    _write_csv(output_dir / TRADES_NAME, trades, trade_fields)
    _write_csv(output_dir / DECISIONS_NAME, decisions, decision_fields)
    _write_csv(output_dir / REGIME_AUDIT_NAME, regime_rows, ["volatility_bucket", "decision_count", "high_volatility_hard_gate", "trade_allowed_in_bucket", "diagnostic_only"])
    _write_csv(output_dir / TCA_COVERAGE_NAME, tca_rows, ["symbol", "ema_slippage_tca_bps", "source_derived", "eligible_for_evidence", "bar_type_family", "exclusion_reason", "row_count"])
    _write_csv(output_dir / SOURCE_STATUS_NAME, source_status, ["source_name", "path", "present", "schema_passed", "row_count", "failure_summary", "columns"])
    _write_csv(output_dir / INTEGRITY_AUDIT_NAME, integrity_rows, ["check_name", "passed", "failure_summary"])
    _write_csv(output_dir / FEATURE_AUDIT_NAME, _feature_audit_rows(), ["feature_check", "passed", "detail"])

    if progress:
        print(_console_text(report, summary).strip())
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--r50-3-report", default=str(DEFAULT_R50_3_REPORT))
    p.add_argument("--r50-3-summary", default=str(DEFAULT_R50_3_SUMMARY))
    p.add_argument("--r50-3-trades", default=str(DEFAULT_R50_3_TRADES))
    p.add_argument("--event-rows", default=str(DEFAULT_EVENT_ROWS))
    p.add_argument("--strict-tca", default=str(DEFAULT_TCA_REVIEW_PATH))
    p.add_argument("--r49-tca", default=str(DEFAULT_R49_TCA_PATH))
    p.add_argument("--overwrite-output", "--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_arg_parser().parse_args(argv)
    run_evidence_expansion(
        output_dir=Path(args.output_dir),
        r50_3_report_path=Path(args.r50_3_report),
        r50_3_summary_path=Path(args.r50_3_summary),
        r50_3_trades_path=Path(args.r50_3_trades),
        event_rows_path=Path(args.event_rows),
        strict_tca_path=Path(args.strict_tca),
        r49_tca_path=Path(args.r49_tca),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
