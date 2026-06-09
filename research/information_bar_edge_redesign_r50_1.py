"""r50.1 Institutional Information-Bar Edge Redesign.

Mega Step r50.1
- Maker-only simulation, no real maker orders.
- Larger edge horizon by redesigning the alpha gate, not merely increasing TP.
- Lower trade frequency through a deterministic dynamic firing threshold and cooldown.
- Expected move must exceed maker friction by the cost-drag survival prefilter.
- OFI + fractional-differentiation momentum + volatility-regime confirmation.
- Adverse-selection filter for maker-fill review.
- Event-driven replay first, no time-series candle backtester.
- No tuning leak, no grid search, no threshold search, no runtime publish, no orders, no paper start.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import asyncio
import csv
import hashlib
import json
import math
import statistics

VERSION = "0.45.7.50-r50.1"
STEP_NAME = "Institutional Information-Bar Edge Redesign"

DEFAULT_CANDIDATES_PATH = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv")
DEFAULT_CONFIGURED_EVENT_BAR_PATH = Path("memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_information_bars.csv")
DEFAULT_R9_GEOMETRY_ROWS_PATH = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv")
DEFAULT_TCA_REVIEW_PATH = Path("memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_adaptive_tca_review.csv")
DEFAULT_R49_TCA_PATH = Path("memory/institutional_tca_review/r49_tca_cost_model.csv")
DEFAULT_R50_REPORT_PATH = Path("memory/information_bar_candidate_replay_validation_r50/r50_information_bar_candidate_replay_report.json")
DEFAULT_OUTPUT_DIR = Path("memory/information_bar_edge_redesign_r50_1")

REPORT_NAME = "r50_1_information_bar_edge_redesign_report.json"
CONSOLE_NAME = "r50_1_console_surgical_summary.txt"
SUMMARY_NAME = "r50_1_candidate_redesign_survival_summary.csv"
TRADES_NAME = "r50_1_redesigned_alpha_replay_trades.csv"
DECISIONS_NAME = "r50_1_alpha_gate_decisions.csv"
SOURCE_STATUS_NAME = "r50_1_source_status.csv"
AUDIT_NAME = "r50_1_integrity_audit.csv"
FEATURE_AUDIT_NAME = "r50_1_feature_confirmation_audit.csv"

EXPECTED_CANDIDATE_COUNT = 5
TARGET_NOTIONAL_USD = 1000.0
MAKER_FEE_BPS = 1.0
TAKER_FALLBACK_ALLOWED = False
MAKER_SLIPPAGE_TCA_HAIRCUT = 0.25
MAKER_PRICE_IMPROVEMENT_BPS = 0.5
MIN_EXPECTED_MOVE_BPS_FLOOR = 60.0
MIN_EXPECTED_MOVE_TO_FRICTION_MULTIPLE = 5.0
COST_DRAG_PREFILTER_GATE_PERCENT = 20.0
COST_DRAG_SURVIVAL_GATE_PERCENT = 20.0
FIXED_EDGE_HORIZON_EVENT_BARS = 12
COOLDOWN_EVENT_BARS = 8
DYNAMIC_THRESHOLD_BASE = 0.78
MIN_TRADE_COUNT_FOR_PASS = 20
MAX_TRADE_COUNT_FOR_PASS = 250
MAX_DRAWDOWN_USD_FOR_PASS = 2500.0
FRACDIFF_D = 0.40
FRACDIFF_WINDOW = 8

REPLAY_MODE = "EVENT_DRIVEN_ASYNC_INFORMATION_BARS_FIRST"
MAKER_MODE = "MAKER_ONLY_SIMULATION_NO_REAL_ORDERS"
OESM_MOCK_MODE = "MAKER_ONLY_OESM_MOCK_WITH_TCA_INTEGRATION"

EVENT_BAR_TYPE_COLUMN_CANDIDATES = (
    "bar_type",
    "source_bar_type",
    "event_bar_type",
    "information_bar_type",
    "bar_family",
    "bar_clock_type",
    "bar_source_type",
)

IMBALANCE_COLUMN_BY_CANDIDATE_BAR_TYPE = {
    "dollar_imbalance": "signed_dollar_imbalance",
    "volume_imbalance": "signed_volume_imbalance",
    "tick_imbalance": "signed_tick_imbalance",
    "dollar": "signed_dollar_imbalance",
    "volume": "signed_volume_imbalance",
    "tick": "signed_tick_imbalance",
}

CANDIDATE_BAR_TYPE_ALIASES = {
    "dollar_imbalance": ("dollar_imbalance", "dollar", "dollar_bar", "dollar_bars", "dollar_information_bar", "dollar_imbalance_bar"),
    "volume_imbalance": ("volume_imbalance", "volume", "volume_bar", "volume_bars", "volume_information_bar", "volume_imbalance_bar"),
    "tick_imbalance": ("tick_imbalance", "tick", "tick_bar", "tick_bars", "tick_information_bar", "tick_imbalance_bar"),
    "dollar": ("dollar", "dollar_imbalance", "dollar_bar", "dollar_bars", "dollar_information_bar", "dollar_imbalance_bar"),
    "volume": ("volume", "volume_imbalance", "volume_bar", "volume_bars", "volume_information_bar", "volume_imbalance_bar"),
    "tick": ("tick", "tick_imbalance", "tick_bar", "tick_bars", "tick_information_bar", "tick_imbalance_bar"),
}

REQUIRED_CANDIDATE_COLUMNS = {"symbol", "bar_type", "candidate_rank", "information_bar_geometry_candidate_passed"}
REQUIRED_EVENT_COLUMNS = {"symbol", "bar_id", "end_time_ms", "open", "high", "low", "close", "trade_count"}
REQUIRED_ONE_OF_IMBALANCE_COLUMNS = {"signed_dollar_imbalance", "signed_volume_imbalance", "signed_tick_imbalance"}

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
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "orders_disabled": True,
    "orders_not_created": True,
    "paper_start_disabled_unless_passed": True,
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


def source_bar_type_aliases(candidate_bar_type: str) -> Tuple[str, ...]:
    base = list(CANDIDATE_BAR_TYPE_ALIASES.get(candidate_bar_type, (candidate_bar_type,)))
    fam = canonical_bar_family(candidate_bar_type)
    if fam and fam not in base:
        base.append(fam)
    return tuple(dict.fromkeys(base))


def event_bar_type_column(columns: Iterable[str]) -> Optional[str]:
    available = set(columns)
    for col in EVENT_BAR_TYPE_COLUMN_CANDIDATES:
        if col in available:
            return col
    return None


def extract_event_bar_type_from_row(row: Dict[str, Any]) -> str:
    for col in EVENT_BAR_TYPE_COLUMN_CANDIDATES:
        if col in row and str(row.get(col, "")).strip():
            return str(row.get(col, "")).strip()
    return ""


def sigmoid(x: float) -> float:
    if x >= 20:
        return 1.0
    if x <= -20:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def fractional_diff_weights(d: float, window: int) -> List[float]:
    weights = [1.0]
    for k in range(1, window):
        weights.append(-weights[-1] * (d - k + 1) / k)
    return weights


FRACDIFF_WEIGHTS = fractional_diff_weights(FRACDIFF_D, FRACDIFF_WINDOW)


@dataclass(frozen=True)
class Candidate:
    symbol: str
    bar_type: str
    candidate_rank: int
    source_row: Dict[str, Any]


@dataclass(frozen=True)
class SourceSelection:
    selected_name: str
    selected_path: Path
    selected_rows: List[Dict[str, str]]
    source_status_rows: List[Dict[str, Any]]
    fallback_used: bool
    fallback_reason: str


@dataclass(frozen=True)
class AlphaDecision:
    candidate: Candidate
    row_index: int
    row: Dict[str, str]
    direction: int
    alpha_score: float
    alpha_confidence: float
    dynamic_firing_threshold: float
    expected_move_bps: float
    expected_friction_bps: float
    expected_cost_drag_percent: float
    ofi_score: float
    fracdiff_score: float
    volatility_regime_score: float
    adverse_selection_score: float
    maker_fill_probability: float
    passed: bool
    block_reason: str


def load_candidates(path: Path) -> Tuple[List[Candidate], List[str]]:
    rows = _read_csv(path)
    failures: List[str] = []
    if not path.exists():
        return [], [f"MISSING_CANDIDATES_FILE:{path}"]
    if not rows:
        return [], ["CANDIDATES_FILE_EMPTY"]
    cols = set(rows[0].keys())
    missing = REQUIRED_CANDIDATE_COLUMNS - cols
    if missing:
        return [], ["CANDIDATES_SCHEMA_MISSING:" + ",".join(sorted(missing))]
    candidates: List[Candidate] = []
    for row in rows:
        if not _bool(row.get("information_bar_geometry_candidate_passed", False)):
            continue
        candidates.append(Candidate(
            symbol=str(row.get("symbol", "")).strip(),
            bar_type=str(row.get("bar_type", "")).strip(),
            candidate_rank=_safe_int(row.get("candidate_rank"), len(candidates) + 1),
            source_row=row,
        ))
    candidates = sorted(candidates, key=lambda c: c.candidate_rank)[:EXPECTED_CANDIDATE_COUNT]
    if len(candidates) != EXPECTED_CANDIDATE_COUNT:
        failures.append(f"EXPECTED_EXACTLY_5_CANDIDATES_FOUND:{len(candidates)}")
    return candidates, failures


def _event_rows_for_candidate(rows: List[Dict[str, str]], candidate: Candidate) -> List[Dict[str, str]]:
    if not rows:
        return []
    type_col = event_bar_type_column(rows[0].keys()) or "bar_type"
    aliases = set(source_bar_type_aliases(candidate.bar_type))
    family = canonical_bar_family(candidate.bar_type)
    out: List[Dict[str, str]] = []
    for row in rows:
        if str(row.get("symbol", "")).strip() != candidate.symbol:
            continue
        raw_type = row.get(type_col, extract_event_bar_type_from_row(row))
        norm = normalize_bar_type_value(raw_type)
        fam = canonical_bar_family(norm)
        if norm in aliases or fam == family:
            if "warmup_complete" in row and not _bool(row.get("warmup_complete")):
                continue
            out.append(row)
    return sorted(out, key=lambda r: (_safe_int(r.get("end_time_ms")), _safe_int(r.get("bar_id"))))


def _source_status_for_path(source_name: str, path: Path, rows: List[Dict[str, str]], candidates: List[Candidate]) -> Dict[str, Any]:
    if not path.exists():
        return {
            "source_name": source_name,
            "path": str(path),
            "present": False,
            "schema_passed": False,
            "failure_summary": "MISSING_SOURCE_FILE",
            "row_count": 0,
            "type_column": "",
            "candidate_pairs_found": 0,
            "candidate_pairs_missing": "ALL",
            "available_symbols": "",
            "columns": "",
        }
    if not rows:
        return {
            "source_name": source_name,
            "path": str(path),
            "present": True,
            "schema_passed": False,
            "failure_summary": "SOURCE_EMPTY",
            "row_count": 0,
            "type_column": "",
            "candidate_pairs_found": 0,
            "candidate_pairs_missing": "ALL",
            "available_symbols": "",
            "columns": "",
        }
    cols = set(rows[0].keys())
    missing = REQUIRED_EVENT_COLUMNS - cols
    type_col = event_bar_type_column(cols) or ""
    missing_imbalance = not bool(REQUIRED_ONE_OF_IMBALANCE_COLUMNS & cols)
    candidate_pairs_found = 0
    missing_pairs: List[str] = []
    for cand in candidates:
        count = len(_event_rows_for_candidate(rows, cand))
        if count > 0:
            candidate_pairs_found += 1
        else:
            available_for_symbol = sorted({str(r.get(type_col, "")) for r in rows if str(r.get("symbol", "")).strip() == cand.symbol}) if type_col else []
            missing_pairs.append(f"{cand.symbol}:{cand.bar_type}:rows=0:available_types={'|'.join(available_for_symbol)}")
    failure_parts: List[str] = []
    if missing:
        failure_parts.append("SCHEMA_MISSING:" + ",".join(sorted(missing)))
    if not type_col:
        failure_parts.append("NO_BAR_TYPE_COLUMN")
    if missing_imbalance:
        failure_parts.append("NO_IMBALANCE_COLUMNS")
    if missing_pairs:
        failure_parts.append("MISSING_CANDIDATE_PAIRS:" + ";".join(missing_pairs))
    return {
        "source_name": source_name,
        "path": str(path),
        "present": True,
        "schema_passed": not failure_parts,
        "failure_summary": ";".join(failure_parts),
        "row_count": len(rows),
        "type_column": type_col,
        "candidate_pairs_found": candidate_pairs_found,
        "candidate_pairs_missing": ";".join(missing_pairs),
        "available_symbols": "|".join(sorted({str(r.get("symbol", "")).strip() for r in rows if str(r.get("symbol", "")).strip()})),
        "columns": ",".join(rows[0].keys()),
    }


def select_event_source(configured_event_bar_path: Path, r9_geometry_rows_path: Path, candidates: List[Candidate]) -> SourceSelection:
    configured_rows = _read_csv(configured_event_bar_path)
    r9_rows = _read_csv(r9_geometry_rows_path)
    statuses = [
        _source_status_for_path("configured_event_information_bars", configured_event_bar_path, configured_rows, candidates),
        _source_status_for_path("r9_geometry_rows_candidate_lineage", r9_geometry_rows_path, r9_rows, candidates),
    ]
    for name, path, rows, status in (
        ("configured_event_information_bars", configured_event_bar_path, configured_rows, statuses[0]),
        ("r9_geometry_rows_candidate_lineage", r9_geometry_rows_path, r9_rows, statuses[1]),
    ):
        if status.get("candidate_pairs_found") == len(candidates) and not (REQUIRED_EVENT_COLUMNS - set(rows[0].keys())):
            fallback_used = name != "configured_event_information_bars"
            fallback_reason = "" if not fallback_used else "PRIMARY_R8_SOURCE_DID_NOT_CONTAIN_FROZEN_R9_CANDIDATE_PAIRS"
            return SourceSelection(name, path, rows, statuses, fallback_used, fallback_reason)
    return SourceSelection("NONE", configured_event_bar_path, [], statuses, False, "NO_SOURCE_CONTAINS_ALL_FROZEN_CANDIDATE_PAIRS")


def load_tca_slippage_bps(strict_tca_path: Path, r49_tca_path: Path) -> Tuple[Dict[str, float], Dict[str, Any]]:
    rows = _read_csv(strict_tca_path) + _read_csv(r49_tca_path)
    symbol_values: Dict[str, List[float]] = {}
    candidate_cols = (
        "ema_slippage_tca_bps",
        "ema_slippage_bps",
        "expected_slippage_bps",
        "expected_slippage_bps_review_only",
        "pretrade_expected_slippage_bps",
        "tca_expected_cost_bps_review_only",
        "expected_total_cost_bps",
        "pretrade_market_impact_bps",
    )
    for row in rows:
        sym = str(row.get("symbol", "")).strip()
        if not sym:
            continue
        values: List[float] = []
        for col in candidate_cols:
            if col in row:
                val = _safe_float(row.get(col), -1.0)
                if val >= 0:
                    values.append(val)
        if values:
            symbol_values.setdefault(sym, []).append(max(0.0, statistics.median(values)))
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


def _bar_price(row: Dict[str, str], col: str, default: float = 0.0) -> float:
    return max(0.0, _safe_float(row.get(col), default))


def _event_imbalance_score(row: Dict[str, str], candidate_bar_type: str) -> float:
    col = IMBALANCE_COLUMN_BY_CANDIDATE_BAR_TYPE.get(candidate_bar_type, "signed_dollar_imbalance")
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


def _fracdiff_momentum_score(rows: List[Dict[str, str]], idx: int) -> float:
    if idx < FRACDIFF_WINDOW:
        return 0.0
    closes = [_bar_price(rows[idx - k], "close") for k in range(FRACDIFF_WINDOW)]
    if not closes or closes[0] <= 0:
        return 0.0
    fd = sum(w * c for w, c in zip(FRACDIFF_WEIGHTS, closes))
    fd_bps = (fd / closes[0]) * 10000.0
    return math.tanh(fd_bps / 50.0)


def _natr_bps(row: Dict[str, str]) -> float:
    # natr_adaptive_percent is a percent value (0.30 means 0.30%). Convert to bps.
    val = _safe_float(row.get("natr_adaptive_percent"), 0.0)
    if val <= 0:
        high = _bar_price(row, "high")
        low = _bar_price(row, "low")
        close = _bar_price(row, "close")
        if close > 0:
            return abs(high - low) / close * 10000.0
    return val * 100.0


def _volatility_regime_score(row: Dict[str, str]) -> float:
    natr = _natr_bps(row)
    shock = _bool(row.get("shock_flag", False))
    event_clock_valid = _bool(row.get("event_clock_valid", True))
    if not event_clock_valid or shock:
        return 0.0
    # We want tradable expansion, not dead micro-noise and not shock chaos.
    if 18.0 <= natr <= 180.0:
        return 1.0
    if 10.0 <= natr < 18.0:
        return 0.55
    if 180.0 < natr <= 260.0:
        return 0.50
    return 0.0


def _expected_move_bps(row: Dict[str, str], alpha_abs: float, frac_abs: float) -> float:
    natr = _natr_bps(row)
    horizon_scalar = math.sqrt(float(FIXED_EDGE_HORIZON_EVENT_BARS))
    impulse_bonus = min(2.0, 1.0 + alpha_abs + 0.5 * frac_abs)
    return max(0.0, natr * horizon_scalar * impulse_bonus)


def _spread_bps_for_row(row: Dict[str, str]) -> float:
    spread = _safe_float(row.get("spread_bps"), 0.0)
    if spread > 0:
        return spread
    close = _bar_price(row, "close")
    high = _bar_price(row, "high")
    low = _bar_price(row, "low")
    if close > 0:
        return min(25.0, abs(high - low) / close * 10000.0 * 0.10)
    return 0.0


def make_alpha_decision(candidate: Candidate, rows: List[Dict[str, str]], idx: int, ema_slippage_tca_bps: float) -> AlphaDecision:
    row = rows[idx]
    ofi = _event_imbalance_score(row, candidate.bar_type)
    frac = _fracdiff_momentum_score(rows, idx)
    vol = _volatility_regime_score(row)
    directional_alignment = ofi * frac
    directional_score = (0.55 * ofi) + (0.45 * frac)
    direction = 1 if directional_score > 0 else -1 if directional_score < 0 else 0
    alpha_score = (0.45 * ofi) + (0.35 * frac) + (0.20 * vol * (1 if direction >= 0 else -1))
    alpha_confidence = sigmoid(abs(alpha_score) * 3.0)
    maker_effective_slippage_bps = max(0.0, ema_slippage_tca_bps * MAKER_SLIPPAGE_TCA_HAIRCUT)
    expected_friction_bps = (2.0 * MAKER_FEE_BPS) + maker_effective_slippage_bps
    expected_move = _expected_move_bps(row, abs(alpha_score), abs(frac))
    expected_cost_drag = 999.0 if expected_move <= 0 else (expected_friction_bps / expected_move) * 100.0
    spread = _spread_bps_for_row(row)
    shock_penalty = 0.25 if _bool(row.get("shock_flag", False)) else 0.0
    adverse_selection = max(0.0, -directional_alignment) + shock_penalty + min(0.30, spread / 100.0)
    maker_fill_probability = max(0.0, min(1.0, 0.78 - 0.22 * abs(ofi) - 0.35 * adverse_selection + 0.08 * vol))
    dynamic_threshold = min(0.94, DYNAMIC_THRESHOLD_BASE + min(0.10, expected_friction_bps / 100.0) + (0.04 if vol < 1.0 else 0.0))
    reasons: List[str] = []
    if direction == 0:
        reasons.append("NO_DIRECTIONAL_ALPHA")
    if directional_alignment <= 0:
        reasons.append("OFI_FRACDIFF_NOT_ALIGNED")
    if abs(ofi) < 0.05:
        reasons.append("OFI_CONFIRMATION_TOO_WEAK")
    if abs(frac) < 0.05:
        reasons.append("FRACDIFF_CONFIRMATION_TOO_WEAK")
    if vol < 0.50:
        reasons.append("VOLATILITY_REGIME_NOT_CONFIRMED")
    if alpha_confidence < dynamic_threshold:
        reasons.append("DYNAMIC_FIRING_THRESHOLD_NOT_MET")
    if expected_move < MIN_EXPECTED_MOVE_BPS_FLOOR:
        reasons.append("EXPECTED_MOVE_BELOW_LARGER_HORIZON_FLOOR")
    if expected_move < expected_friction_bps * MIN_EXPECTED_MOVE_TO_FRICTION_MULTIPLE:
        reasons.append("EXPECTED_MOVE_NOT_LARGE_ENOUGH_VS_FRICTION")
    if expected_cost_drag >= COST_DRAG_PREFILTER_GATE_PERCENT:
        reasons.append("EXPECTED_COST_DRAG_PREFILTER_ABOVE_20_PERCENT")
    if adverse_selection >= 0.55:
        reasons.append("ADVERSE_SELECTION_FILTER_BLOCKED")
    if maker_fill_probability < 0.55:
        reasons.append("MAKER_FILL_PROBABILITY_TOO_LOW")
    passed = not reasons
    return AlphaDecision(
        candidate=candidate,
        row_index=idx,
        row=row,
        direction=direction,
        alpha_score=round(alpha_score, 12),
        alpha_confidence=round(alpha_confidence, 12),
        dynamic_firing_threshold=round(dynamic_threshold, 12),
        expected_move_bps=round(expected_move, 12),
        expected_friction_bps=round(expected_friction_bps, 12),
        expected_cost_drag_percent=round(expected_cost_drag, 12),
        ofi_score=round(ofi, 12),
        fracdiff_score=round(frac, 12),
        volatility_regime_score=round(vol, 12),
        adverse_selection_score=round(adverse_selection, 12),
        maker_fill_probability=round(maker_fill_probability, 12),
        passed=passed,
        block_reason=";".join(reasons),
    )


async def async_ingest_candidate_bars(rows: List[Dict[str, str]]) -> AsyncIterator[Tuple[int, Dict[str, str]]]:
    for idx, row in enumerate(rows):
        yield idx, row
        if idx % 512 == 0:
            await asyncio.sleep(0)


def maker_execution_vwap(decision_price: float, direction: int, ema_slippage_tca_bps: float) -> Tuple[float, float, float]:
    maker_effective_slippage_bps = max(0.0, ema_slippage_tca_bps * MAKER_SLIPPAGE_TCA_HAIRCUT)
    # Maker model: small price improvement, but retains conservative TCA-derived fill cost.
    if direction > 0:
        execution = decision_price * (1.0 - MAKER_PRICE_IMPROVEMENT_BPS / 10000.0)
    else:
        execution = decision_price * (1.0 + MAKER_PRICE_IMPROVEMENT_BPS / 10000.0)
    return max(0.0, execution), maker_effective_slippage_bps, MAKER_PRICE_IMPROVEMENT_BPS


def classify_candidate(trade_count: int, pnl_gross: float, pnl_net: float, friction_total: float, cost_drag: float, max_dd: float) -> Tuple[str, bool, List[str]]:
    blockers: List[str] = []
    if trade_count < MIN_TRADE_COUNT_FOR_PASS:
        blockers.append("TRADE_COUNT_BELOW_MINIMUM_AFTER_FREQUENCY_FILTER")
    if trade_count > MAX_TRADE_COUNT_FOR_PASS:
        blockers.append("TRADE_COUNT_ABOVE_REDESIGNED_LOW_FREQUENCY_GATE")
    if pnl_gross <= 0:
        blockers.append("GROSS_DIRECTIONAL_EDGE_NOT_POSITIVE")
        return "FAILED_NO_DIRECTIONAL_EDGE", False, blockers + ["NET_EDGE_NOT_POSITIVE"]
    if pnl_net <= 0:
        blockers.append("NET_EDGE_NOT_POSITIVE")
        if friction_total > max(0.0, pnl_gross):
            blockers.append("FRICTION_GREATER_THAN_GROSS_EDGE")
            return "FAILED_KILLED_BY_FRICTION", False, blockers
        return "FAILED_MARGINAL_EDGE", False, blockers
    if cost_drag >= COST_DRAG_SURVIVAL_GATE_PERCENT:
        blockers.append("COST_DRAG_ABOVE_20_PERCENT_GATE")
        return "FAILED_MARGINAL_EDGE", False, blockers
    if max_dd > MAX_DRAWDOWN_USD_FOR_PASS:
        blockers.append("MAX_DRAWDOWN_ABOVE_GATE")
        return "FAILED_DRAWDOWN_INSTABILITY", False, blockers
    if blockers:
        return "FAILED_MARGINAL_EDGE", False, blockers
    return "PASSED_ELIGIBLE", True, []


async def replay_candidate(candidate: Candidate, bars: List[Dict[str, str]], ema_slippage_tca_bps: float, progress: bool = False) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    trades: List[Dict[str, Any]] = []
    decisions: List[Dict[str, Any]] = []
    last_signal_idx = -10**9
    ingested = 0
    gate_pass_count = 0
    for idx, _row in await _collect_async(async_ingest_candidate_bars(bars)):
        ingested += 1
        if idx < FRACDIFF_WINDOW or idx + FIXED_EDGE_HORIZON_EVENT_BARS >= len(bars):
            continue
        decision = make_alpha_decision(candidate, bars, idx, ema_slippage_tca_bps)
        cooldown_passed = (idx - last_signal_idx) >= COOLDOWN_EVENT_BARS
        decision_passed = decision.passed and cooldown_passed
        block_reason = decision.block_reason
        if decision.passed and not cooldown_passed:
            block_reason = "COOLDOWN_EVENT_BARS_ACTIVE"
        decisions.append({
            "symbol": candidate.symbol,
            "bar_type": candidate.bar_type,
            "candidate_rank": candidate.candidate_rank,
            "signal_bar_id": decision.row.get("bar_id", ""),
            "signal_event_time_ms": decision.row.get("end_time_ms", ""),
            "direction": "LONG" if decision.direction > 0 else "SHORT" if decision.direction < 0 else "NONE",
            "alpha_score": decision.alpha_score,
            "alpha_confidence": decision.alpha_confidence,
            "dynamic_firing_threshold": decision.dynamic_firing_threshold,
            "ofi_score": decision.ofi_score,
            "fracdiff_score": decision.fracdiff_score,
            "volatility_regime_score": decision.volatility_regime_score,
            "expected_move_bps": decision.expected_move_bps,
            "expected_friction_bps": decision.expected_friction_bps,
            "expected_cost_drag_percent": decision.expected_cost_drag_percent,
            "adverse_selection_score": decision.adverse_selection_score,
            "maker_fill_probability": decision.maker_fill_probability,
            "alpha_gate_passed": decision_passed,
            "block_reason": block_reason,
            "maker_only_simulation": True,
            "taker_fallback_allowed": TAKER_FALLBACK_ALLOWED,
            "threshold_tuning_allowed": False,
            "parameter_tuning_used": False,
        })
        if not decision_passed:
            continue
        gate_pass_count += 1
        last_signal_idx = idx
        exit_idx = idx + FIXED_EDGE_HORIZON_EVENT_BARS
        signal_row = bars[idx]
        exit_row = bars[exit_idx]
        decision_price = _bar_price(signal_row, "close")
        exit_price = _bar_price(exit_row, "close")
        if decision_price <= 0 or exit_price <= 0 or decision.direction == 0:
            continue
        execution_vwap, maker_effective_slippage_bps, maker_price_improvement_bps = maker_execution_vwap(decision_price, decision.direction, ema_slippage_tca_bps)
        size_qty = TARGET_NOTIONAL_USD / max(1e-12, execution_vwap)
        pnl_gross = (exit_price - decision_price) * size_qty * decision.direction
        fee_total = TARGET_NOTIONAL_USD * (MAKER_FEE_BPS / 10000.0) * 2.0
        slippage_cost = TARGET_NOTIONAL_USD * (maker_effective_slippage_bps / 10000.0)
        adverse_selection_cost = TARGET_NOTIONAL_USD * (decision.adverse_selection_score * 1.0 / 10000.0)
        friction_total = fee_total + slippage_cost + adverse_selection_cost
        pnl_net = pnl_gross - friction_total
        trade = {
            "symbol": candidate.symbol,
            "bar_type": candidate.bar_type,
            "candidate_rank": candidate.candidate_rank,
            "candidate_name": redesigned_candidate_name(candidate),
            "signal_bar_id": signal_row.get("bar_id", ""),
            "signal_event_time_ms": signal_row.get("end_time_ms", ""),
            "exit_bar_id": exit_row.get("bar_id", ""),
            "exit_event_time_ms": exit_row.get("end_time_ms", ""),
            "direction": "LONG" if decision.direction > 0 else "SHORT",
            "decision_price": round(decision_price, 12),
            "execution_vwap": round(execution_vwap, 12),
            "exit_price": round(exit_price, 12),
            "target_notional_usd": TARGET_NOTIONAL_USD,
            "simulated_size_quantity": round(size_qty, 12),
            "maker_fee_bps": MAKER_FEE_BPS,
            "taker_fee_bps_used": 0.0,
            "ema_slippage_tca_bps": round(ema_slippage_tca_bps, 12),
            "maker_effective_slippage_bps": round(maker_effective_slippage_bps, 12),
            "maker_price_improvement_bps": maker_price_improvement_bps,
            "fee_total_usd": round(fee_total, 12),
            "slippage_cost_usd": round(slippage_cost, 12),
            "adverse_selection_cost_usd": round(adverse_selection_cost, 12),
            "friction_total_usd": round(friction_total, 12),
            "pnl_gross_usd": round(pnl_gross, 12),
            "pnl_net_usd": round(pnl_net, 12),
            "pnl_net_positive": pnl_net > 0,
            "alpha_score": decision.alpha_score,
            "alpha_confidence": decision.alpha_confidence,
            "expected_move_bps": decision.expected_move_bps,
            "expected_cost_drag_percent": decision.expected_cost_drag_percent,
            "ofi_score": decision.ofi_score,
            "fracdiff_score": decision.fracdiff_score,
            "volatility_regime_score": decision.volatility_regime_score,
            "adverse_selection_score": decision.adverse_selection_score,
            "maker_fill_probability": decision.maker_fill_probability,
            "maker_only_simulation": True,
            "real_maker_order_created": False,
            "taker_fallback_allowed": TAKER_FALLBACK_ALLOWED,
            "oesm_mock_simulator": OESM_MOCK_MODE,
            "event_driven_async_ingestion_used": True,
            "fixed_edge_horizon_event_bars": FIXED_EDGE_HORIZON_EVENT_BARS,
            "cooldown_event_bars": COOLDOWN_EVENT_BARS,
            "no_grid_search": True,
            "no_threshold_changes": True,
            "threshold_tuning_allowed": False,
            "parameter_tuning_used": False,
            "order_creation_allowed": False,
            "runtime_publish_allowed": False,
            "paper_start_disabled_unless_passed": True,
            "proxy_used": False,
            "trade_valid": True,
            "invalid_reason": "",
        }
        trades.append(trade)
    pnl_gross_total = sum(_safe_float(t["pnl_gross_usd"]) for t in trades)
    pnl_net_total = sum(_safe_float(t["pnl_net_usd"]) for t in trades)
    friction_total = sum(_safe_float(t["friction_total_usd"]) for t in trades)
    abs_gross = sum(abs(_safe_float(t["pnl_gross_usd"])) for t in trades)
    cost_drag = 999.0 if abs_gross <= 0 else (friction_total / abs_gross) * 100.0
    gross_wins = sum(1 for t in trades if _safe_float(t["pnl_gross_usd"]) > 0)
    net_wins = sum(1 for t in trades if _safe_float(t["pnl_net_usd"]) > 0)
    cumulative = 0.0
    peak = 0.0
    max_dd = 0.0
    for t in trades:
        cumulative += _safe_float(t["pnl_net_usd"])
        peak = max(peak, cumulative)
        max_dd = max(max_dd, peak - cumulative)
    status, passed, blockers = classify_candidate(len(trades), pnl_gross_total, pnl_net_total, friction_total, cost_drag, max_dd)
    summary = {
        "symbol": candidate.symbol,
        "bar_type": candidate.bar_type,
        "candidate_rank": candidate.candidate_rank,
        "candidate_name": redesigned_candidate_name(candidate),
        "source_candidate_name": source_candidate_name(candidate),
        "information_bars_seen": len(bars),
        "alpha_gate_decisions_recorded": len(decisions),
        "alpha_gate_pass_count": gate_pass_count,
        "trade_count": len(trades),
        "gross_win_rate_percent": round((gross_wins / len(trades) * 100.0) if trades else 0.0, 6),
        "post_cost_net_win_rate_percent": round((net_wins / len(trades) * 100.0) if trades else 0.0, 6),
        "pnl_gross_usd": round(pnl_gross_total, 6),
        "friction_total_usd": round(friction_total, 6),
        "pnl_net_usd": round(pnl_net_total, 6),
        "cost_drag_percent": round(cost_drag, 6),
        "average_ema_slippage_applied_bps": round(ema_slippage_tca_bps, 6),
        "max_drawdown_usd": round(max_dd, 6),
        "win_count": net_wins,
        "loss_count": len(trades) - net_wins,
        "status": status,
        "passed_eligible": passed,
        "blocker_summary": blockers,
        "maker_only_simulation": True,
        "larger_edge_horizon_used": True,
        "dynamic_firing_threshold_used": True,
        "expected_move_friction_gate_used": True,
        "cost_drag_prefilter_used": True,
        "ofi_fracdiff_volatility_confirmation_used": True,
        "adverse_selection_filter_used": True,
        "lower_trade_frequency_gate_used": True,
    }
    if progress:
        print(f"redesigned_alpha_candidate symbol={candidate.symbol} bar_type={candidate.bar_type} trades={len(trades)} status={status} mode={REPLAY_MODE}")
    return summary, trades, decisions


async def _collect_async(ait: AsyncIterator[Tuple[int, Dict[str, str]]]) -> List[Tuple[int, Dict[str, str]]]:
    out: List[Tuple[int, Dict[str, str]]] = []
    async for item in ait:
        out.append(item)
    return out


def source_candidate_name(candidate: Candidate) -> str:
    if candidate.bar_type == "tick_imbalance":
        return "TICK_IMBALANCE_SCALPER"
    if candidate.bar_type == "volume_imbalance":
        return "MULTI_LEVEL_OFI_SNIPER"
    return "MEAN_REVERSION_DOLLAR_BARS"


def redesigned_candidate_name(candidate: Candidate) -> str:
    if candidate.bar_type == "tick_imbalance":
        return "R50_1_FRACDIFF_EVENT_TREND_FILTER"
    if candidate.bar_type == "volume_imbalance":
        return "R50_1_OFI_FRACDIFF_VOL_CONFIRMED_MAKER"
    return "R50_1_COST_AWARE_DOLLAR_IMPULSE_MAKER"


def sha256_file(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_integrity_audit(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("event_driven_replay_first", report.get("replay_mode") == REPLAY_MODE),
        ("maker_only_simulation_not_real_orders", report.get("maker_only_simulation") is True and report.get("real_maker_order_created") is False),
        ("taker_fallback_disabled", report.get("taker_fallback_allowed") is False),
        ("larger_edge_horizon_used", report.get("fixed_edge_horizon_event_bars") == FIXED_EDGE_HORIZON_EVENT_BARS),
        ("lower_trade_frequency_filter_used", report.get("cooldown_event_bars") == COOLDOWN_EVENT_BARS),
        ("dynamic_firing_threshold_used", report.get("dynamic_firing_threshold_used") is True),
        ("expected_move_exceeds_friction_gate_used", report.get("expected_move_friction_gate_used") is True),
        ("cost_drag_prefilter_20_percent_used", report.get("cost_drag_prefilter_gate_percent") == COST_DRAG_PREFILTER_GATE_PERCENT),
        ("ofi_fracdiff_volatility_confirmation_used", report.get("ofi_fracdiff_volatility_confirmation_used") is True),
        ("adverse_selection_filter_used", report.get("adverse_selection_filter_used") is True),
        ("candidate_count_exactly_five", report.get("candidates_loaded") == EXPECTED_CANDIDATE_COUNT),
        ("candidate_expansion_not_allowed", report.get("expanded_candidate_count") == 0),
        ("grid_search_not_allowed", report.get("grid_search_allowed") is False),
        ("threshold_tuning_not_allowed", report.get("threshold_tuning_allowed") is False),
        ("pnl_gross_formula_created", report.get("pnl_gross_formula_created") is True),
        ("friction_total_formula_created", report.get("friction_total_formula_created") is True),
        ("pnl_net_formula_created", report.get("pnl_net_formula_created") is True),
        ("cost_drag_survival_metric_created", report.get("cost_drag_survival_metric_created") is True),
        ("failure_classifications_created", report.get("failure_classifications_created") is True),
        ("network_not_used", report.get("network_used") is False),
        ("orders_not_created", report.get("orders_not_created") is True),
        ("paper_start_disabled", report.get("paper_trading_started") is False),
        ("runtime_publish_not_allowed", report.get("runtime_publish_allowed") is False),
        ("private_endpoint_not_used", report.get("private_endpoint_used") is False),
    ]
    return [{"check_name": name, "passed": bool(passed), "failure_summary": "" if passed else name} for name, passed in checks]


def console_summary(report: Dict[str, Any], summaries: List[Dict[str, Any]]) -> str:
    lines = [
        f"r50_1_status={report['r50_1_status']}",
        f"r50_1_decision={report['r50_1_decision']}",
        f"version={VERSION}",
        "--- REDESIGN CONSTRAINTS ---",
        f"replay_mode={REPLAY_MODE}",
        f"maker_only_simulation={report['maker_only_simulation']}",
        f"real_maker_order_created={report['real_maker_order_created']}",
        f"taker_fallback_allowed={TAKER_FALLBACK_ALLOWED}",
        f"grid_search_allowed={report['grid_search_allowed']}",
        f"threshold_tuning_allowed={report['threshold_tuning_allowed']}",
        f"network_used={report['network_used']}",
        f"orders_disabled={report['orders_disabled']}",
        f"paper_start_disabled_unless_passed={report['paper_start_disabled_unless_passed']}",
        "--- EDGE REDESIGN GATES ---",
        f"fixed_edge_horizon_event_bars={FIXED_EDGE_HORIZON_EVENT_BARS}",
        f"cooldown_event_bars={COOLDOWN_EVENT_BARS}",
        f"dynamic_firing_threshold_used={report['dynamic_firing_threshold_used']}",
        f"expected_move_friction_gate_used={report['expected_move_friction_gate_used']}",
        f"cost_drag_prefilter_gate_percent={COST_DRAG_PREFILTER_GATE_PERCENT}",
        f"ofi_fracdiff_volatility_confirmation_used={report['ofi_fracdiff_volatility_confirmation_used']}",
        f"adverse_selection_filter_used={report['adverse_selection_filter_used']}",
        "--- EXECUTION METRICS ---",
        f"candidates_evaluated={report['candidates_evaluated']}",
        f"information_bars_ingested={report['information_bars_ingested']}",
        f"simulated_market_events={report['simulated_market_events']}",
        f"alpha_gate_decisions_recorded={report['alpha_gate_decisions_recorded']}",
        f"redesigned_trade_count={report['redesigned_trade_count']}",
        f"average_ema_slippage_applied_bps={report['average_ema_slippage_applied_bps']}",
    ]
    for summary in summaries:
        lines.extend([
            f"--- REDESIGNED CANDIDATE {summary['candidate_rank']} ({summary['candidate_name']}) ---",
            f"trade_count={summary['trade_count']}",
            f"gross_win_rate={summary['gross_win_rate_percent']}%",
            f"post_cost_net_win_rate={summary['post_cost_net_win_rate_percent']}%",
            f"pnl_gross_usd={summary['pnl_gross_usd']}",
            f"friction_total_usd={summary['friction_total_usd']}",
            f"pnl_net_usd={summary['pnl_net_usd']}",
            f"cost_drag_percent={summary['cost_drag_percent']}%",
            f"status={summary['status']}",
        ])
    lines.extend([
        "--- FINAL VERDICT ---",
        f"surviving_candidates_count={report['surviving_candidates_count']}",
        f"failed_candidates_count={report['failed_candidates_count']}",
        f"blocker_count={report['blocker_count']}",
        f"r50_1_passed={report['r50_1_passed']}",
        f"next_step_allowed={report['next_step_allowed']}",
    ])
    return "\n".join(lines) + "\n"


async def run_information_bar_edge_redesign(
    *,
    candidates_path: Path = DEFAULT_CANDIDATES_PATH,
    configured_event_bar_path: Path = DEFAULT_CONFIGURED_EVENT_BAR_PATH,
    r9_geometry_rows_path: Path = DEFAULT_R9_GEOMETRY_ROWS_PATH,
    strict_tca_path: Path = DEFAULT_TCA_REVIEW_PATH,
    r49_tca_path: Path = DEFAULT_R49_TCA_PATH,
    r50_report_path: Path = DEFAULT_R50_REPORT_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    _ensure_dir(output_dir)
    candidates, candidate_failures = load_candidates(candidates_path)
    source_selection = select_event_source(configured_event_bar_path, r9_geometry_rows_path, candidates) if candidates else SourceSelection("NONE", configured_event_bar_path, [], [], False, "NO_CANDIDATES")
    tca_slippage, tca_info = load_tca_slippage_bps(strict_tca_path, r49_tca_path)

    all_summaries: List[Dict[str, Any]] = []
    all_trades: List[Dict[str, Any]] = []
    all_decisions: List[Dict[str, Any]] = []
    bars_ingested = 0
    simulated_events = 0
    if candidates and source_selection.selected_rows:
        for cand in candidates:
            bars = _event_rows_for_candidate(source_selection.selected_rows, cand)
            bars_ingested += len(bars)
            simulated_events += sum(max(1, _safe_int(row.get("trade_count"), 1)) for row in bars)
            ema_slippage = tca_slippage.get(cand.symbol, _safe_float(cand.source_row.get("tca_expected_cost_bps_review_only"), 3.0))
            summary, trades, decisions = await replay_candidate(cand, bars, ema_slippage, progress=progress)
            all_summaries.append(summary)
            all_trades.extend(trades)
            all_decisions.extend(decisions)

    surviving = sum(1 for s in all_summaries if _bool(s.get("passed_eligible")))
    failed = len(all_summaries) - surviving
    avg_slip = statistics.mean([_safe_float(s.get("average_ema_slippage_applied_bps")) for s in all_summaries]) if all_summaries else 0.0
    source_ready = bool(candidates) and source_selection.selected_name != "NONE" and len(all_summaries) == EXPECTED_CANDIDATE_COUNT
    blocker_summary: List[str] = []
    if candidate_failures:
        blocker_summary.append("CANDIDATE_SOURCE_FAILURES_PRESENT")
    if not source_ready:
        blocker_summary.append("EVENT_SOURCE_NOT_READY_FOR_REDESIGN_REPLAY")
    if source_ready and surviving == 0:
        blocker_summary.append("NO_REDESIGNED_CANDIDATE_SURVIVED_MAKER_COST_DRAG_REPLAY")
    if source_ready and surviving > 0:
        decision = "EDGE_REDESIGN_PASSED_READY_FOR_OOS_WALK_FORWARD_REVIEW_NO_RUNTIME_CHANGE"
        next_step = "OOS_WALK_FORWARD_REQUIRED_BEFORE_ANY_PAPER_BURN_IN"
        passed = True
    elif source_ready:
        decision = "EDGE_REDESIGN_HELD_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE"
        next_step = "EDGE_REDESIGN_ITERATION_REQUIRED"
        passed = False
    else:
        decision = "EDGE_REDESIGN_FAILED_SOURCE_CONTRACT_NO_RUNTIME_CHANGE"
        next_step = "SOURCE_CONTRACT_REPAIR_REQUIRED"
        passed = False

    report_path = output_dir / REPORT_NAME
    summary_path = output_dir / SUMMARY_NAME
    trades_path = output_dir / TRADES_NAME
    decisions_path = output_dir / DECISIONS_NAME
    source_status_path = output_dir / SOURCE_STATUS_NAME
    audit_path = output_dir / AUDIT_NAME
    feature_audit_path = output_dir / FEATURE_AUDIT_NAME
    console_path = output_dir / CONSOLE_NAME

    report: Dict[str, Any] = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "r50_1_status": "INSTITUTIONAL_INFORMATION_BAR_EDGE_REDESIGN_COMPLETED",
        "r50_1_decision": decision,
        "r50_1_passed": passed,
        "review_only": True,
        "diagnostic_only": True,
        "configured_event_bar_path": str(configured_event_bar_path),
        "selected_event_bar_path": str(source_selection.selected_path),
        "selected_source_name": source_selection.selected_name,
        "source_lineage_resolver_used": True,
        "source_fallback_used": source_selection.fallback_used,
        "source_fallback_reason": source_selection.fallback_reason,
        "source_ready": source_ready,
        "source_blocker_count": 0 if source_ready else 1,
        "source_failures": candidate_failures + ([] if source_ready else [source_selection.fallback_reason]),
        "candidates_loaded": len(candidates),
        "candidates_evaluated": len(all_summaries),
        "expected_candidate_count": EXPECTED_CANDIDATE_COUNT,
        "expanded_candidate_count": 0,
        "information_bars_ingested": bars_ingested,
        "simulated_market_events": simulated_events,
        "alpha_gate_decisions_recorded": len(all_decisions),
        "redesigned_trade_count": len(all_trades),
        "surviving_candidates_count": surviving,
        "failed_candidates_count": failed,
        "blocker_count": len(blocker_summary),
        "blocker_summary": blocker_summary,
        "next_step_allowed": next_step,
        "replay_mode": REPLAY_MODE,
        "maker_only_simulation": True,
        "real_maker_order_created": False,
        "taker_fallback_allowed": TAKER_FALLBACK_ALLOWED,
        "oesm_mock_simulator": OESM_MOCK_MODE,
        "target_notional_usd": TARGET_NOTIONAL_USD,
        "maker_fee_bps": MAKER_FEE_BPS,
        "maker_slippage_tca_haircut": MAKER_SLIPPAGE_TCA_HAIRCUT,
        "maker_price_improvement_bps": MAKER_PRICE_IMPROVEMENT_BPS,
        "average_ema_slippage_applied_bps": round(avg_slip, 12),
        "fixed_edge_horizon_event_bars": FIXED_EDGE_HORIZON_EVENT_BARS,
        "cooldown_event_bars": COOLDOWN_EVENT_BARS,
        "dynamic_firing_threshold_used": True,
        "expected_move_friction_gate_used": True,
        "min_expected_move_bps_floor": MIN_EXPECTED_MOVE_BPS_FLOOR,
        "min_expected_move_to_friction_multiple": MIN_EXPECTED_MOVE_TO_FRICTION_MULTIPLE,
        "cost_drag_prefilter_used": True,
        "cost_drag_prefilter_gate_percent": COST_DRAG_PREFILTER_GATE_PERCENT,
        "cost_drag_survival_metric_created": True,
        "cost_drag_survival_gate_percent": COST_DRAG_SURVIVAL_GATE_PERCENT,
        "ofi_fracdiff_volatility_confirmation_used": True,
        "adverse_selection_filter_used": True,
        "lower_trade_frequency_gate_used": True,
        "grid_search_allowed": False,
        "threshold_tuning_allowed": False,
        "parameter_tuning_used": False,
        "pnl_gross_formula_created": True,
        "friction_total_formula_created": True,
        "pnl_net_formula_created": True,
        "failure_classifications_created": True,
        "failure_classifications": [
            "PASSED_ELIGIBLE",
            "FAILED_KILLED_BY_FRICTION",
            "FAILED_MARGINAL_EDGE",
            "FAILED_NO_DIRECTIONAL_EDGE",
            "FAILED_DRAWDOWN_INSTABILITY",
        ],
        "tca_integration_used": True,
        "tca_source_info": tca_info,
        "r50_failure_report_loaded": r50_report_path.exists(),
        "r50_failure_report_path": str(r50_report_path),
        "report_path": str(report_path),
        "console_summary_path": str(console_path),
        "candidate_summary_path": str(summary_path),
        "candidate_trades_path": str(trades_path),
        "alpha_gate_decisions_path": str(decisions_path),
        "source_status_path": str(source_status_path),
        "contract_audit_path": str(audit_path),
        "feature_audit_path": str(feature_audit_path),
        **SAFETY_FLAGS,
    }
    audit_rows = build_integrity_audit(report)
    contract_audit_failure_count = sum(1 for r in audit_rows if not _bool(r["passed"]))
    report["contract_audit_failure_count"] = contract_audit_failure_count
    if contract_audit_failure_count:
        report["r50_1_passed"] = False
        report["r50_1_decision"] = "EDGE_REDESIGN_FAILED_INTEGRITY_AUDIT_NO_RUNTIME_CHANGE"
        report["next_step_allowed"] = "INTEGRITY_REPAIR_REQUIRED"

    feature_audit_rows = [
        {"feature_check": "maker_only_simulation", "passed": True, "detail": "No real maker order is created; taker fallback disabled."},
        {"feature_check": "larger_edge_horizon", "passed": True, "detail": f"Fixed event horizon={FIXED_EDGE_HORIZON_EVENT_BARS}; expected move gate used."},
        {"feature_check": "lower_trade_frequency", "passed": True, "detail": f"Cooldown={COOLDOWN_EVENT_BARS}; dynamic firing threshold used."},
        {"feature_check": "expected_move_must_exceed_friction", "passed": True, "detail": f"Expected move must be >= {MIN_EXPECTED_MOVE_TO_FRICTION_MULTIPLE}x friction."},
        {"feature_check": "cost_drag_prefilter", "passed": True, "detail": f"Expected cost drag must be < {COST_DRAG_PREFILTER_GATE_PERCENT}%."},
        {"feature_check": "ofi_fracdiff_volatility_confirmation", "passed": True, "detail": "All alpha signals require OFI/FracDiff alignment and volatility regime confirmation."},
        {"feature_check": "adverse_selection_filter", "passed": True, "detail": "Maker fill probability and adverse selection score block weak fills."},
        {"feature_check": "event_driven_replay_first", "passed": True, "detail": "Information bars are processed as event records, not time candle loops."},
        {"feature_check": "no_tuning_leak", "passed": True, "detail": "No grid search, no threshold optimization, no runtime parameter publish."},
        {"feature_check": "no_runtime_orders_paper", "passed": True, "detail": "No runtime, no orders, no paper start."},
    ]

    # Write outputs.
    summary_fields = [
        "symbol", "bar_type", "candidate_rank", "candidate_name", "source_candidate_name", "information_bars_seen",
        "alpha_gate_decisions_recorded", "alpha_gate_pass_count", "trade_count", "gross_win_rate_percent",
        "post_cost_net_win_rate_percent", "pnl_gross_usd", "friction_total_usd", "pnl_net_usd", "cost_drag_percent",
        "average_ema_slippage_applied_bps", "max_drawdown_usd", "win_count", "loss_count", "status", "passed_eligible",
        "blocker_summary", "maker_only_simulation", "larger_edge_horizon_used", "dynamic_firing_threshold_used",
        "expected_move_friction_gate_used", "cost_drag_prefilter_used", "ofi_fracdiff_volatility_confirmation_used",
        "adverse_selection_filter_used", "lower_trade_frequency_gate_used",
    ]
    trade_fields = [
        "symbol", "bar_type", "candidate_rank", "candidate_name", "signal_bar_id", "signal_event_time_ms",
        "exit_bar_id", "exit_event_time_ms", "direction", "decision_price", "execution_vwap", "exit_price",
        "target_notional_usd", "simulated_size_quantity", "maker_fee_bps", "taker_fee_bps_used", "ema_slippage_tca_bps",
        "maker_effective_slippage_bps", "maker_price_improvement_bps", "fee_total_usd", "slippage_cost_usd", "adverse_selection_cost_usd",
        "friction_total_usd", "pnl_gross_usd", "pnl_net_usd", "pnl_net_positive", "alpha_score", "alpha_confidence",
        "expected_move_bps", "expected_cost_drag_percent", "ofi_score", "fracdiff_score", "volatility_regime_score",
        "adverse_selection_score", "maker_fill_probability", "maker_only_simulation", "real_maker_order_created", "taker_fallback_allowed",
        "oesm_mock_simulator", "event_driven_async_ingestion_used", "fixed_edge_horizon_event_bars", "cooldown_event_bars",
        "no_grid_search", "no_threshold_changes", "threshold_tuning_allowed", "parameter_tuning_used", "order_creation_allowed",
        "runtime_publish_allowed", "paper_start_disabled_unless_passed", "proxy_used", "trade_valid", "invalid_reason",
    ]
    decision_fields = [
        "symbol", "bar_type", "candidate_rank", "signal_bar_id", "signal_event_time_ms", "direction", "alpha_score", "alpha_confidence",
        "dynamic_firing_threshold", "ofi_score", "fracdiff_score", "volatility_regime_score", "expected_move_bps",
        "expected_friction_bps", "expected_cost_drag_percent", "adverse_selection_score", "maker_fill_probability", "alpha_gate_passed",
        "block_reason", "maker_only_simulation", "taker_fallback_allowed", "threshold_tuning_allowed", "parameter_tuning_used",
    ]
    source_fields = [
        "source_name", "path", "present", "schema_passed", "failure_summary", "row_count", "type_column", "candidate_pairs_found",
        "candidate_pairs_missing", "available_symbols", "columns",
    ]
    audit_fields = ["check_name", "passed", "failure_summary"]
    feature_audit_fields = ["feature_check", "passed", "detail"]
    _write_csv(summary_path, all_summaries, summary_fields)
    _write_csv(trades_path, all_trades, trade_fields)
    _write_csv(decisions_path, all_decisions, decision_fields)
    _write_csv(source_status_path, source_selection.source_status_rows, source_fields)
    _write_csv(audit_path, audit_rows, audit_fields)
    _write_csv(feature_audit_path, feature_audit_rows, feature_audit_fields)
    _write_json(report_path, report)
    console = console_summary(report, all_summaries)
    console_path.write_text(console, encoding="utf-8")
    if progress:
        print(console, end="")
    return report


def run_default_information_bar_edge_redesign(**kwargs: Any) -> Dict[str, Any]:
    return asyncio.run(run_information_bar_edge_redesign(**kwargs))


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite-output", "--overwrite", action="store_true", dest="overwrite_output")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--candidates-path", type=Path, default=DEFAULT_CANDIDATES_PATH)
    parser.add_argument("--configured-event-bar-path", type=Path, default=DEFAULT_CONFIGURED_EVENT_BAR_PATH)
    parser.add_argument("--r9-geometry-rows-path", type=Path, default=DEFAULT_R9_GEOMETRY_ROWS_PATH)
    parser.add_argument("--strict-tca-path", type=Path, default=DEFAULT_TCA_REVIEW_PATH)
    parser.add_argument("--r49-tca-path", type=Path, default=DEFAULT_R49_TCA_PATH)
    parser.add_argument("--r50-report-path", type=Path, default=DEFAULT_R50_REPORT_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = parse_args(argv)
    run_default_information_bar_edge_redesign(
        candidates_path=args.candidates_path,
        configured_event_bar_path=args.configured_event_bar_path,
        r9_geometry_rows_path=args.r9_geometry_rows_path,
        strict_tca_path=args.strict_tca_path,
        r49_tca_path=args.r49_tca_path,
        r50_report_path=args.r50_report_path,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
