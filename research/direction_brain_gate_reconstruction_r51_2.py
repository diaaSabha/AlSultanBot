"""r51.2 Direction + r48 Brain Gate Reconstruction Diagnostic.

Mega Step r51.2
- Starts only after r51.1 proves the replay sample is statistically sufficient but edge failed.
- Replays direction variants on the same event-bar evidence using ATR SL/TP mechanics.
- Tests whether the failed r51 direction logic is the primary blocker.
- Attempts r48 brain gate reconstruction with strict source-alignment reporting.

Hard exclusions:
- No network calls.
- No runtime parameter publishing.
- No paper start.
- No paper or real orders.
- No private endpoints, signed requests, account endpoints, or order endpoints.
- No ML training, no XGBoost retraining, no grid search, no parameter tuning.
- No activation even if a diagnostic variant appears profitable.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, DefaultDict, Dict, Iterable, List, Optional, Sequence, Tuple

from research.edge_evidence_reconstruction_r51 import (
    BAR_FAMILIES,
    CALIBRATED_ADVERSE_SELECTION_CEILING,
    CALIBRATED_CANCEL_FILL_PROBABILITY_FLOOR,
    CALIBRATED_OFI_CANCEL_CEILING,
    CANCEL_FAST_APPROACH_BPS,
    DEFAULT_EVENT_ROWS,
    DEFAULT_EXTENDED_EVENT_ROWS,
    DEFAULT_TCA_SLIPPAGE_BPS,
    MAX_ATR_EXIT_HORIZON_EVENT_BARS,
    MIN_EXPECTANCY_R_FOR_EDGE,
    MIN_PROFIT_FACTOR_FOR_EDGE,
    PRICE_EXTENSION_BPS_THRESHOLD,
    TARGET_REWARD_R,
    TAKER_FEE_BPS,
    MAKER_FEE_BPS,
    _bar_price,
    _bool,
    _execution_allowed,
    _price_extension_bps,
    _profit_factor,
    _read_csv,
    _read_json,
    _rows_by_symbol_family,
    _safe_float,
    _safe_int,
    _stop_price,
    _target_price,
    _write_csv,
    _write_json,
    choose_event_rows_path,
)

VERSION = "0.45.7.51-r51.2"
STEP_NAME = "Direction + r48 Brain Gate Reconstruction Diagnostic"

DEFAULT_R51_1_REPORT = Path("memory/edge_evidence_post_replay_triage_r51_1/r51_1_post_replay_triage_report.json")
DEFAULT_R51_0_REPORT = Path("memory/edge_evidence_reconstruction_r51/r51_0_edge_evidence_reconstruction_report.json")
DEFAULT_R51_0_TRADES = Path("memory/edge_evidence_reconstruction_r51/r51_0_atr_sltp_replay_trades.csv")
DEFAULT_R48_REGIME = Path("memory/dynamic_regime_classifier_state_stability/r48_1_regime_timeline.csv")
DEFAULT_R48_NO_TRADE = Path("memory/no_trade_intelligence_core/r48_3_no_trade_decisions.csv")
DEFAULT_R48_ENTRY = Path("memory/adaptive_entry_intelligence_mtf/r48_4_entry_timeline.csv")
DEFAULT_R48_XGB = Path("memory/xgboost_probability_gate/r48_5_xgb_predictions.csv")
DEFAULT_OUTPUT_DIR = Path("memory/direction_brain_gate_reconstruction_r51_2")

REPORT_NAME = "r51_2_direction_brain_gate_reconstruction_report.json"
CONSOLE_NAME = "r51_2_console_summary.txt"
VARIANT_SUMMARY_NAME = "r51_2_direction_variant_replay_summary.csv"
VARIANT_TRADES_NAME = "r51_2_direction_variant_replay_trades.csv"
BRAIN_ALIGNMENT_NAME = "r51_2_brain_source_alignment_audit.csv"
GATE_ATTRIBUTION_NAME = "r51_2_gate_rejection_attribution.csv"
DIRECTION_SOURCE_ATTRIBUTION_NAME = "r51_2_direction_source_attribution.csv"
INTEGRITY_AUDIT_NAME = "r51_2_integrity_audit.csv"

EXECUTION_MODES = ("MAKER_CALIBRATED_CANCEL_GUARD", "TAKER_DIAGNOSTIC_BASELINE")
VARIANTS = (
    "ORIGINAL_MEAN_REVERSION",
    "FLIPPED_MOMENTUM",
    "BRAIN_FILTERED_MEAN_REVERSION",
    "BRAIN_ALIGNED_DIRECTION",
)
CHAOS_STATES = {"CHAOS", "CHAOS_OR_UNCLEAR", "UNKNOWN", "UNCLEAR", "DEFENSIVE", "MARKET_STATE_DEFENSIVE"}
TREND_BULL_STATES = {"TREND_BULL", "BULL", "BREAKOUT_EXPANSION"}
TREND_BEAR_STATES = {"TREND_BEAR", "BEAR", "BREAKDOWN_EXPANSION"}
RANGE_STATES = {"RANGE", "SIDEWAYS", "MEAN_REVERSION_RANGE"}
MIN_REPLAY_TRADES_PER_VARIANT = 200
MIN_WIN_RATE_MARGIN_PERCENT = 2.0
XGB_PROBABILITY_GATE = 0.55
ENTRY_SCORE_GATE = 0.65
R48_MIN_TEMPORAL_ALIGNMENT_SHARE = 0.25
MAX_REPLAY_ROWS_PER_SYMBOL_FAMILY = 0  # 0 = full available evidence

SAFETY_FLAGS = {
    "public_data_only": True,
    "diagnostic_only": True,
    "review_only": True,
    "direction_reconstruction_only": True,
    "r48_brain_runtime_activated": False,
    "network_used": False,
    "public_network_requests_executed": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "strategy_runtime_enabled": False,
    "paper_start_allowed": False,
    "xgb_retrained": False,
    "model_weights_persisted": False,
    "model_artifact_candidate_created": False,
    "grid_search_allowed": False,
    "threshold_tuning_allowed": False,
    "parameter_tuning_used": False,
    "orders_disabled": True,
    "orders_not_created": True,
    "risk_engine_final_authority": True,
}


@dataclass(frozen=True)
class R512Config:
    target_reward_r: float = TARGET_REWARD_R
    max_atr_exit_horizon_event_bars: int = MAX_ATR_EXIT_HORIZON_EVENT_BARS
    price_extension_bps_threshold: float = PRICE_EXTENSION_BPS_THRESHOLD
    taker_fee_bps: float = TAKER_FEE_BPS
    maker_fee_bps: float = MAKER_FEE_BPS
    default_tca_slippage_bps: float = DEFAULT_TCA_SLIPPAGE_BPS
    cancel_fill_probability_floor: float = CALIBRATED_CANCEL_FILL_PROBABILITY_FLOOR
    ofi_cancel_hard_ceiling: float = CALIBRATED_OFI_CANCEL_CEILING
    adverse_selection_ceiling: float = CALIBRATED_ADVERSE_SELECTION_CEILING
    cancel_fast_approach_bps: float = CANCEL_FAST_APPROACH_BPS
    min_replay_trades_per_variant: int = MIN_REPLAY_TRADES_PER_VARIANT
    min_expectancy_r_for_edge: float = MIN_EXPECTANCY_R_FOR_EDGE
    min_profit_factor_for_edge: float = MIN_PROFIT_FACTOR_FOR_EDGE
    min_win_rate_margin_percent: float = MIN_WIN_RATE_MARGIN_PERCENT
    xgb_probability_gate: float = XGB_PROBABILITY_GATE
    entry_score_gate: float = ENTRY_SCORE_GATE
    r48_min_temporal_alignment_share: float = R48_MIN_TEMPORAL_ALIGNMENT_SHARE
    max_replay_rows_per_symbol_family: int = MAX_REPLAY_ROWS_PER_SYMBOL_FAMILY


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _mean(values: Sequence[float]) -> float:
    vals = [v for v in values if not math.isnan(v) and not math.isinf(v)]
    return statistics.fmean(vals) if vals else 0.0


def _median(values: Sequence[float], default: float = 0.0) -> float:
    vals = [v for v in values if not math.isnan(v) and not math.isinf(v)]
    return statistics.median(vals) if vals else default


def _breakeven_win_rate(target_reward_r: float) -> float:
    return 100.0 / (1.0 + max(target_reward_r, 1e-12))


def _normalize_dir(value: Any) -> str:
    s = str(value or "").strip().upper()
    if s in {"1", "BUY", "LONG", "BULL", "UP"}:
        return "LONG"
    if s in {"-1", "SELL", "SHORT", "BEAR", "DOWN"}:
        return "SHORT"
    return ""


def _dir_int(value: str) -> int:
    value = _normalize_dir(value)
    if value == "LONG":
        return 1
    if value == "SHORT":
        return -1
    return 0


def _timestamp(row: Dict[str, Any]) -> int:
    for col in ("signal_event_time_ms", "end_time_ms", "timestamp", "evaluation_timestamp", "bar_index", "bar_id"):
        if col in row:
            v = _safe_int(row.get(col), 0)
            if v:
                return v
    return 0


def _event_key(row: Dict[str, Any]) -> Tuple[str, int]:
    return (str(row.get("symbol", "")).strip().upper(), _timestamp(row))


def derive_original_mean_reversion(rows: Sequence[Dict[str, str]], idx: int, cfg: R512Config) -> Tuple[int, str, float]:
    ext = _price_extension_bps(rows, idx)
    if ext >= cfg.price_extension_bps_threshold:
        return -1, "ORIGINAL_MEAN_REVERSION_SHORT_AFTER_EXTENSION", ext
    if ext <= -cfg.price_extension_bps_threshold:
        return 1, "ORIGINAL_MEAN_REVERSION_LONG_AFTER_EXTENSION", ext
    return 0, "PRICE_EXTENSION_GATE_NOT_MET", ext


class BrainStore:
    def __init__(
        self,
        regime_rows: Sequence[Dict[str, str]],
        no_trade_rows: Sequence[Dict[str, str]],
        entry_rows: Sequence[Dict[str, str]],
        xgb_rows: Sequence[Dict[str, str]],
    ) -> None:
        self.regime_rows = list(regime_rows)
        self.no_trade_rows = list(no_trade_rows)
        self.entry_rows = list(entry_rows)
        self.xgb_rows = list(xgb_rows)
        self.regime_by_symbol_time: Dict[Tuple[str, int], Dict[str, str]] = {}
        self.no_trade_by_symbol_direction: Dict[Tuple[str, str], Dict[str, str]] = {}
        self.entry_by_symbol_direction: Dict[Tuple[str, str], List[Dict[str, str]]] = defaultdict(list)
        self.xgb_by_symbol: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.xgb_by_symbol_index: Dict[Tuple[str, int], Dict[str, str]] = {}
        self.regime_symbol_counts: DefaultDict[str, DefaultDict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._build()

    def _build(self) -> None:
        for row in self.regime_rows:
            sym, ts = _event_key(row)
            state = str(row.get("final_state") or row.get("proposed_state") or row.get("regime") or "").strip().upper()
            if sym:
                if ts:
                    self.regime_by_symbol_time[(sym, ts)] = row
                if state:
                    self.regime_symbol_counts[sym][state] += 1
        for row in self.no_trade_rows:
            sym = str(row.get("symbol", "")).strip().upper()
            direction = _normalize_dir(row.get("proposed_direction") or row.get("direction"))
            if sym and direction:
                # Keep any hard block for the symbol+direction; otherwise latest row is enough for diagnostics.
                key = (sym, direction)
                existing = self.no_trade_by_symbol_direction.get(key)
                if existing is None or (not _bool(row.get("trade_allowed"))):
                    self.no_trade_by_symbol_direction[key] = row
        for row in self.entry_rows:
            sym = str(row.get("symbol", "")).strip().upper()
            direction = _normalize_dir(row.get("direction"))
            if sym and direction:
                self.entry_by_symbol_direction[(sym, direction)].append(row)
        for row in self.xgb_rows:
            sym = str(row.get("symbol", "")).strip().upper()
            if not sym:
                continue
            self.xgb_by_symbol[sym].append(row)
            bar_index = _safe_int(row.get("bar_index"), -1)
            if bar_index >= 0:
                self.xgb_by_symbol_index[(sym, bar_index)] = row

    def dominant_regime(self, symbol: str) -> str:
        counts = self.regime_symbol_counts.get(symbol.upper(), {})
        if not counts:
            return ""
        return max(counts.items(), key=lambda kv: kv[1])[0]

    def regime_for_event(self, event_row: Dict[str, str], signal_idx: int) -> Tuple[str, str, bool]:
        sym = str(event_row.get("symbol", "")).strip().upper()
        ts = _timestamp(event_row)
        row = self.regime_by_symbol_time.get((sym, ts))
        if row:
            state = str(row.get("final_state") or row.get("proposed_state") or "").strip().upper()
            return state, "EXACT_SYMBOL_TIMESTAMP", True
        # r48.1 often uses a synthetic sequential timestamp. Try bar_id/signal index as a weak diagnostic match.
        bar_id = _safe_int(event_row.get("bar_id"), -1)
        for candidate_ts in (bar_id, signal_idx):
            row = self.regime_by_symbol_time.get((sym, candidate_ts))
            if row:
                state = str(row.get("final_state") or row.get("proposed_state") or "").strip().upper()
                return state, "SYMBOL_BAR_INDEX_DIAGNOSTIC", False
        state = self.dominant_regime(sym)
        return state, "SYMBOL_DOMINANT_FALLBACK", False

    def xgb_for_event(self, event_row: Dict[str, str], signal_idx: int) -> Tuple[float, str, str, bool]:
        sym = str(event_row.get("symbol", "")).strip().upper()
        bar_id = _safe_int(event_row.get("bar_id"), -1)
        for candidate_index in (bar_id, signal_idx):
            row = self.xgb_by_symbol_index.get((sym, candidate_index))
            if row:
                return _safe_float(row.get("probability"), 0.0), _normalize_dir(row.get("direction")), "SYMBOL_BAR_INDEX_DIAGNOSTIC", False
        rows = self.xgb_by_symbol.get(sym, [])
        if not rows:
            return 0.0, "", "MISSING", False
        probs = [_safe_float(r.get("probability"), 0.0) for r in rows]
        # Use the strongest median-like direction diagnostic without tuning.
        long_votes = sum(1 for r in rows if _normalize_dir(r.get("direction")) == "LONG")
        short_votes = sum(1 for r in rows if _normalize_dir(r.get("direction")) == "SHORT")
        direction = "LONG" if long_votes >= short_votes else "SHORT"
        return _median(probs, 0.0), direction, "SYMBOL_MEDIAN_FALLBACK", False

    def no_trade_gate(self, symbol: str, direction: str) -> Tuple[bool, str]:
        row = self.no_trade_by_symbol_direction.get((symbol.upper(), _normalize_dir(direction)))
        if not row:
            return True, "NO_R48_3_ROW_FOR_SYMBOL_DIRECTION"
        allowed = _bool(row.get("trade_allowed"))
        reason = str(row.get("primary_reason") or row.get("blocking_layer") or "")
        return allowed, reason

    def entry_score(self, symbol: str, direction: str) -> Tuple[float, str]:
        rows = self.entry_by_symbol_direction.get((symbol.upper(), _normalize_dir(direction)), [])
        if not rows:
            return 0.0, "NO_R48_4_ENTRY_ROW_FOR_SYMBOL_DIRECTION"
        scores = [_safe_float(r.get("entry_score"), 0.0) for r in rows]
        return _median(scores, 0.0), "SYMBOL_DIRECTION_MEDIAN_ENTRY_SCORE"


def _brain_alignment_audit(brain: BrainStore, event_rows: Sequence[Dict[str, str]], cfg: R512Config) -> List[Dict[str, Any]]:
    sample = list(event_rows[: min(len(event_rows), 10000)])
    symbols_in_events = sorted({str(r.get("symbol", "")).strip().upper() for r in sample if str(r.get("symbol", "")).strip()})
    exact_regime_matches = 0
    checked = 0
    for idx, row in enumerate(sample):
        if not str(row.get("symbol", "")).strip():
            continue
        checked += 1
        _state, mode, exact = brain.regime_for_event(row, idx)
        if exact or mode == "EXACT_SYMBOL_TIMESTAMP":
            exact_regime_matches += 1
    share = exact_regime_matches / checked if checked else 0.0
    xgb_symbols = sorted(set(brain.xgb_by_symbol.keys()))
    regime_symbols = sorted(set(brain.regime_symbol_counts.keys()))
    no_trade_symbols = sorted({k[0] for k in brain.no_trade_by_symbol_direction.keys()})
    entry_symbols = sorted({k[0] for k in brain.entry_by_symbol_direction.keys()})
    event_symbol_set = set(symbols_in_events)

    def coverage(symbols: Sequence[str]) -> float:
        if not event_symbol_set:
            return 0.0
        return len(event_symbol_set.intersection(set(symbols))) / len(event_symbol_set)

    rows = [
        {
            "source_name": "r48_1_regime_timeline",
            "row_count": len(brain.regime_rows),
            "symbol_coverage_share": round(coverage(regime_symbols), 6),
            "exact_temporal_alignment_share": round(share, 6),
            "alignment_passed": share >= cfg.r48_min_temporal_alignment_share,
            "alignment_mode": "TEMPORAL" if share >= cfg.r48_min_temporal_alignment_share else "SYMBOL_FALLBACK_ONLY",
            "warning": "" if share >= cfg.r48_min_temporal_alignment_share else "R48_REGIME_TIMESTAMPS_NOT_ALIGNED_WITH_R51_EVENT_BARS",
        },
        {
            "source_name": "r48_5_xgb_predictions",
            "row_count": len(brain.xgb_rows),
            "symbol_coverage_share": round(coverage(xgb_symbols), 6),
            "exact_temporal_alignment_share": 0.0,
            "alignment_passed": False,
            "alignment_mode": "SYMBOL_PROBABILITY_FALLBACK_ONLY" if brain.xgb_rows else "MISSING",
            "warning": "XGB_PREDICTIONS_REQUIRE_R51_EVENT_BAR_ALIGNMENT_BEFORE_RUNTIME_USE" if brain.xgb_rows else "R48_5_XGB_SOURCE_MISSING",
        },
        {
            "source_name": "r48_3_no_trade_decisions",
            "row_count": len(brain.no_trade_rows),
            "symbol_coverage_share": round(coverage(no_trade_symbols), 6),
            "exact_temporal_alignment_share": 0.0,
            "alignment_passed": False,
            "alignment_mode": "SYMBOL_DIRECTION_FALLBACK_ONLY" if brain.no_trade_rows else "MISSING",
            "warning": "NO_TRADE_DECISIONS_REQUIRE_R51_EVENT_BAR_ALIGNMENT_BEFORE_RUNTIME_USE" if brain.no_trade_rows else "R48_3_NO_TRADE_SOURCE_MISSING",
        },
        {
            "source_name": "r48_4_entry_timeline",
            "row_count": len(brain.entry_rows),
            "symbol_coverage_share": round(coverage(entry_symbols), 6),
            "exact_temporal_alignment_share": 0.0,
            "alignment_passed": False,
            "alignment_mode": "SYMBOL_DIRECTION_FALLBACK_ONLY" if brain.entry_rows else "MISSING",
            "warning": "ENTRY_TIMELINE_REQUIRES_R51_EVENT_BAR_ALIGNMENT_BEFORE_RUNTIME_USE" if brain.entry_rows else "R48_4_ENTRY_SOURCE_MISSING",
        },
    ]
    return rows


def _brain_gate_decision(brain: BrainStore, event_row: Dict[str, str], signal_idx: int, proposed_direction: str, cfg: R512Config) -> Tuple[bool, Dict[str, Any]]:
    symbol = str(event_row.get("symbol", "")).strip().upper()
    regime, regime_alignment, regime_exact = brain.regime_for_event(event_row, signal_idx)
    xgb_prob, xgb_direction, xgb_alignment, xgb_exact = brain.xgb_for_event(event_row, signal_idx)
    no_trade_allowed, no_trade_reason = brain.no_trade_gate(symbol, proposed_direction)
    entry_score, entry_reason = brain.entry_score(symbol, proposed_direction)
    reasons: List[str] = []
    if not regime:
        reasons.append("R48_1_REGIME_MISSING")
    if regime in CHAOS_STATES:
        reasons.append("R48_1_CHAOS_OR_UNCLEAR_REGIME_BLOCK")
    if xgb_prob and xgb_prob < cfg.xgb_probability_gate:
        reasons.append("R48_5_XGB_PROBABILITY_BELOW_GATE")
    if xgb_direction and xgb_direction != _normalize_dir(proposed_direction):
        reasons.append("R48_5_XGB_DIRECTION_DISAGREES")
    if not no_trade_allowed:
        reasons.append("R48_3_NO_TRADE_BLOCK:" + no_trade_reason)
    if entry_score and entry_score < cfg.entry_score_gate:
        reasons.append("R48_4_ENTRY_SCORE_BELOW_GATE")
    if entry_score == 0.0:
        reasons.append("R48_4_ENTRY_SCORE_MISSING")
    return not reasons, {
        "r48_regime": regime,
        "r48_regime_alignment": regime_alignment,
        "r48_regime_exact_temporal_match": regime_exact,
        "r48_xgb_probability": round(xgb_prob, 9),
        "r48_xgb_direction": xgb_direction,
        "r48_xgb_alignment": xgb_alignment,
        "r48_xgb_exact_temporal_match": xgb_exact,
        "r48_no_trade_allowed": no_trade_allowed,
        "r48_no_trade_reason": no_trade_reason,
        "r48_entry_score": round(entry_score, 9),
        "r48_entry_score_source": entry_reason,
        "brain_gate_passed": not reasons,
        "brain_gate_reject_reason": ";".join(reasons),
    }


def _brain_aligned_direction(brain: BrainStore, event_row: Dict[str, str], signal_idx: int, original_direction: int, cfg: R512Config) -> Tuple[int, str, Dict[str, Any]]:
    symbol = str(event_row.get("symbol", "")).strip().upper()
    regime, regime_alignment, regime_exact = brain.regime_for_event(event_row, signal_idx)
    xgb_prob, xgb_direction, xgb_alignment, xgb_exact = brain.xgb_for_event(event_row, signal_idx)
    source = ""
    direction = 0
    if regime in CHAOS_STATES:
        direction = 0
        source = "R48_REGIME_CHAOS_OR_UNCLEAR_NO_TRADE"
    elif xgb_direction and xgb_prob >= cfg.xgb_probability_gate:
        direction = _dir_int(xgb_direction)
        source = "R48_5_XGB_DIRECTION"
    elif regime in TREND_BULL_STATES:
        direction = 1
        source = "R48_1_REGIME_TREND_BULL_LONG"
    elif regime in TREND_BEAR_STATES:
        direction = -1
        source = "R48_1_REGIME_TREND_BEAR_SHORT"
    elif regime in RANGE_STATES and original_direction != 0:
        direction = original_direction
        source = "R48_1_RANGE_USES_MEAN_REVERSION"
    else:
        direction = original_direction
        source = "BRAIN_FALLBACK_ORIGINAL_DIRECTION"
    diag = {
        "r48_regime": regime,
        "r48_regime_alignment": regime_alignment,
        "r48_regime_exact_temporal_match": regime_exact,
        "r48_xgb_probability": round(xgb_prob, 9),
        "r48_xgb_direction": xgb_direction,
        "r48_xgb_alignment": xgb_alignment,
        "r48_xgb_exact_temporal_match": xgb_exact,
        "brain_direction_source": source,
        "symbol": symbol,
    }
    return direction, source, diag


def _simulate_variant_trade(
    rows: Sequence[Dict[str, str]],
    idx: int,
    symbol: str,
    family: str,
    execution_mode: str,
    variant: str,
    brain: BrainStore,
    cfg: R512Config,
) -> Optional[Dict[str, Any]]:
    signal = rows[idx]
    original_direction, original_reason, ext_bps = derive_original_mean_reversion(rows, idx, cfg)
    if original_direction == 0:
        return None
    direction = original_direction
    direction_source = original_reason
    brain_diag: Dict[str, Any] = {}
    gate_diag: Dict[str, Any] = {}

    if variant == "FLIPPED_MOMENTUM":
        direction = -original_direction
        direction_source = "FLIPPED_MOMENTUM_OPPOSITE_OF_R51_MEAN_REVERSION"
    elif variant == "BRAIN_FILTERED_MEAN_REVERSION":
        proposed = "LONG" if original_direction > 0 else "SHORT"
        allowed, gate_diag = _brain_gate_decision(brain, signal, idx, proposed, cfg)
        brain_diag = gate_diag
        if not allowed:
            return {
                "trade_valid": False,
                "invalid_reason": "R48_BRAIN_GATE_BLOCKED",
                "symbol": symbol,
                "bar_family": family,
                "execution_mode": execution_mode,
                "variant": variant,
                "signal_bar_id": signal.get("bar_id", ""),
                "signal_event_time_ms": signal.get("end_time_ms", ""),
                "direction": proposed,
                "direction_reason": original_reason,
                "price_extension_bps": round(ext_bps, 12),
                **brain_diag,
            }
    elif variant == "BRAIN_ALIGNED_DIRECTION":
        direction, direction_source, brain_diag = _brain_aligned_direction(brain, signal, idx, original_direction, cfg)
        if direction == 0:
            return {
                "trade_valid": False,
                "invalid_reason": "R48_BRAIN_DIRECTION_NO_TRADE",
                "symbol": symbol,
                "bar_family": family,
                "execution_mode": execution_mode,
                "variant": variant,
                "signal_bar_id": signal.get("bar_id", ""),
                "signal_event_time_ms": signal.get("end_time_ms", ""),
                "direction": "",
                "direction_reason": direction_source,
                "price_extension_bps": round(ext_bps, 12),
                **brain_diag,
            }
        proposed = "LONG" if direction > 0 else "SHORT"
        allowed, gate_diag = _brain_gate_decision(brain, signal, idx, proposed, cfg)
        brain_diag = {**brain_diag, **gate_diag}
        if not allowed:
            return {
                "trade_valid": False,
                "invalid_reason": "R48_BRAIN_GATE_BLOCKED",
                "symbol": symbol,
                "bar_family": family,
                "execution_mode": execution_mode,
                "variant": variant,
                "signal_bar_id": signal.get("bar_id", ""),
                "signal_event_time_ms": signal.get("end_time_ms", ""),
                "direction": proposed,
                "direction_reason": direction_source,
                "price_extension_bps": round(ext_bps, 12),
                **brain_diag,
            }
    elif variant != "ORIGINAL_MEAN_REVERSION":
        return None

    allowed, exec_diag = _execution_allowed(execution_mode, rows, idx, family, direction, cfg)  # type: ignore[arg-type]
    proposed_direction = "LONG" if direction > 0 else "SHORT"
    if not allowed:
        return {
            "trade_valid": False,
            "invalid_reason": "EXECUTION_COVERAGE_GUARD_BLOCKED",
            "symbol": symbol,
            "bar_family": family,
            "execution_mode": execution_mode,
            "variant": variant,
            "signal_bar_id": signal.get("bar_id", ""),
            "signal_event_time_ms": signal.get("end_time_ms", ""),
            "direction": proposed_direction,
            "direction_reason": direction_source,
            "price_extension_bps": round(ext_bps, 12),
            **exec_diag,
            **brain_diag,
        }

    entry_close = _bar_price(signal, "close")
    if entry_close <= 0:
        return None
    fee_bps = cfg.taker_fee_bps if execution_mode == "TAKER_DIAGNOSTIC_BASELINE" else cfg.maker_fee_bps
    slip_bps = cfg.default_tca_slippage_bps if execution_mode == "TAKER_DIAGNOSTIC_BASELINE" else max(0.0, cfg.default_tca_slippage_bps * 0.25)
    execution_vwap = entry_close * (1.0 + slip_bps / 10000.0) if direction > 0 else entry_close * (1.0 - slip_bps / 10000.0)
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
        "variant": variant,
        "signal_bar_id": signal.get("bar_id", ""),
        "signal_event_time_ms": signal.get("end_time_ms", ""),
        "exit_bar_id": exit_bar.get("bar_id", ""),
        "exit_event_time_ms": exit_bar.get("end_time_ms", ""),
        "bars_held": bars_held,
        "direction": proposed_direction,
        "direction_reason": direction_source,
        "original_r51_direction": "LONG" if original_direction > 0 else "SHORT",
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
        **brain_diag,
    }


def replay_variants(pair_rows: Dict[Tuple[str, str], List[Dict[str, str]]], brain: BrainStore, cfg: R512Config) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    trades: List[Dict[str, Any]] = []
    blocked: List[Dict[str, Any]] = []
    for (symbol, family), rows in sorted(pair_rows.items()):
        usable_rows = rows
        if cfg.max_replay_rows_per_symbol_family and len(rows) > cfg.max_replay_rows_per_symbol_family:
            usable_rows = rows[: cfg.max_replay_rows_per_symbol_family]
        if len(usable_rows) <= cfg.max_atr_exit_horizon_event_bars + 6:
            continue
        for idx in range(5, len(usable_rows) - cfg.max_atr_exit_horizon_event_bars):
            for execution_mode in EXECUTION_MODES:
                for variant in VARIANTS:
                    result = _simulate_variant_trade(usable_rows, idx, symbol, family, execution_mode, variant, brain, cfg)
                    if not result:
                        continue
                    if _bool(result.get("trade_valid")):
                        trades.append(result)
                    else:
                        blocked.append(result)
    return trades, blocked


def summarize_trade_group(rows: Sequence[Dict[str, Any]], cfg: R512Config) -> Dict[str, Any]:
    valid = [r for r in rows if _bool(r.get("trade_valid"))]
    pnls_r = [_safe_float(r.get("pnl_net_r"), 0.0) for r in valid]
    pnls_usd = [_safe_float(r.get("pnl_net_usd"), 0.0) for r in valid]
    wins = sum(1 for x in pnls_usd if x > 0)
    losses = len(valid) - wins
    win_rate = wins / len(valid) * 100.0 if valid else 0.0
    pf = _profit_factor(pnls_usd)
    expectancy = _mean(pnls_r)
    breakeven = _breakeven_win_rate(cfg.target_reward_r)
    sample_pass = len(valid) >= cfg.min_replay_trades_per_variant
    edge_pass = sample_pass and win_rate >= breakeven + cfg.min_win_rate_margin_percent and expectancy >= cfg.min_expectancy_r_for_edge and pf >= cfg.min_profit_factor_for_edge
    blockers: List[str] = []
    if not sample_pass:
        blockers.append("VARIANT_REPLAY_TRADE_COUNT_BELOW_GATE")
    if win_rate < breakeven + cfg.min_win_rate_margin_percent:
        blockers.append("WIN_RATE_BELOW_BREAKEVEN_PLUS_MARGIN")
    if expectancy < cfg.min_expectancy_r_for_edge:
        blockers.append("EXPECTANCY_R_BELOW_GATE")
    if pf < cfg.min_profit_factor_for_edge:
        blockers.append("PROFIT_FACTOR_BELOW_GATE")
    return {
        "trade_count": len(valid),
        "win_count": wins,
        "loss_count": losses,
        "net_win_rate_percent": round(win_rate, 6),
        "atr_rr_breakeven_win_rate_percent": round(breakeven, 6),
        "breakeven_plus_margin_percent": round(breakeven + cfg.min_win_rate_margin_percent, 6),
        "expectancy_r": round(expectancy, 9),
        "profit_factor": round(pf, 9),
        "net_pnl_usd": round(sum(pnls_usd), 9),
        "average_cost_r": round(_mean([_safe_float(r.get("cost_r"), 0.0) for r in valid]), 9),
        "edge_metric_gate_passed": edge_pass,
        "sample_gate_passed": sample_pass,
        "status": "DIAGNOSTIC_EDGE_CANDIDATE_REVIEW_ONLY" if edge_pass else "EDGE_NOT_PROVEN_REVIEW_ONLY",
        "blocker_summary": blockers,
    }


def build_variant_summary(trades: Sequence[Dict[str, Any]], blocked: Sequence[Dict[str, Any]], cfg: R512Config) -> List[Dict[str, Any]]:
    grouped: DefaultDict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    blocked_counts: DefaultDict[Tuple[str, str], int] = defaultdict(int)
    for row in trades:
        grouped[(str(row.get("execution_mode", "")), str(row.get("variant", "")))].append(row)
    for row in blocked:
        blocked_counts[(str(row.get("execution_mode", "")), str(row.get("variant", "")))] += 1
    out: List[Dict[str, Any]] = []
    for execution_mode in EXECUTION_MODES:
        for variant in VARIANTS:
            key = (execution_mode, variant)
            rec = {"execution_mode": execution_mode, "variant": variant, "blocked_or_cancel_count": blocked_counts.get(key, 0)}
            rec.update(summarize_trade_group(grouped.get(key, []), cfg))
            out.append(rec)
    return out


def build_gate_attribution(blocked: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: DefaultDict[Tuple[str, str, str], int] = defaultdict(int)
    for row in blocked:
        reason = str(row.get("invalid_reason") or row.get("brain_gate_reject_reason") or row.get("cancel_reason") or "UNKNOWN")
        execution_mode = str(row.get("execution_mode", ""))
        variant = str(row.get("variant", ""))
        for part in reason.split(";") if ";" in reason else [reason]:
            grouped[(execution_mode, variant, part or "UNKNOWN")] += 1
    return [
        {"execution_mode": k[0], "variant": k[1], "rejection_reason": k[2], "count": v}
        for k, v in sorted(grouped.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


def build_direction_source_attribution(trades: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: DefaultDict[Tuple[str, str, str, str], List[Dict[str, Any]]] = defaultdict(list)
    for row in trades:
        key = (
            str(row.get("execution_mode", "")),
            str(row.get("variant", "")),
            str(row.get("direction", "")),
            str(row.get("direction_reason") or row.get("brain_direction_source") or ""),
        )
        grouped[key].append(row)
    rows: List[Dict[str, Any]] = []
    for key, vals in sorted(grouped.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        # Use a permissive cfg only for group metrics; sample gate not relevant here.
        cfg = R512Config(min_replay_trades_per_variant=1)
        rec = {"execution_mode": key[0], "variant": key[1], "direction": key[2], "direction_source": key[3]}
        rec.update(summarize_trade_group(vals, cfg))
        rows.append(rec)
    return rows


def build_integrity_audit(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("source_r51_1_report_loaded", report.get("source_r51_1_report_loaded") is True),
        ("source_event_rows_loaded", report.get("source_event_rows_loaded", 0) > 0),
        ("atr_sltp_exit_preserved", report.get("atr_sltp_exit_used") is True and report.get("fixed_three_bar_exit_used") is False),
        ("no_network", report.get("network_used") is False and report.get("public_network_requests_executed") is False),
        ("orders_not_created", report.get("paper_order_created") is False and report.get("real_order_created") is False),
        ("runtime_not_published", report.get("runtime_parameters_published") is False and report.get("runtime_publish_allowed") is False),
        ("no_activation", report.get("paper_start_allowed") is False and report.get("strategy_runtime_enabled") is False),
        ("no_ml_training", report.get("xgb_retrained") is False and report.get("model_weights_persisted") is False),
    ]
    return [{"check_name": name, "passed": passed, "failure_summary": "" if passed else f"{name}_FAILED"} for name, passed in checks]


def build_console_summary(report: Dict[str, Any], summary: Sequence[Dict[str, Any]]) -> str:
    lines = [
        f"r51_2_status={report.get('r51_2_status')}",
        f"r51_2_decision={report.get('r51_2_decision')}",
        f"version={report.get('version')}",
        f"source_r51_1_report_loaded={report.get('source_r51_1_report_loaded')}",
        f"source_event_rows_loaded={report.get('source_event_rows_loaded')}",
        f"source_r51_1_primary_conclusion={report.get('source_r51_1_primary_conclusion')}",
        f"r51_1_confirmed_sample_sufficient_edge_failed={report.get('r51_1_confirmed_sample_sufficient_edge_failed')}",
        f"brain_source_temporal_alignment_passed={report.get('brain_source_temporal_alignment_passed')}",
        f"best_variant={report.get('best_variant')}",
        f"best_execution_mode={report.get('best_execution_mode')}",
        f"best_variant_trade_count={report.get('best_variant_trade_count')}",
        f"best_variant_win_rate_percent={report.get('best_variant_win_rate_percent')}",
        f"best_variant_expectancy_r={report.get('best_variant_expectancy_r')}",
        f"best_variant_profit_factor={report.get('best_variant_profit_factor')}",
        f"diagnostic_edge_candidate_found={report.get('diagnostic_edge_candidate_found')}",
        f"edge_evidence_approved_for_activation={report.get('edge_evidence_approved_for_activation')}",
        f"next_step_allowed={report.get('next_step_allowed')}",
        f"paper_start_allowed={report.get('paper_start_allowed')}",
        f"real_order_created={report.get('real_order_created')}",
        f"runtime_parameters_published={report.get('runtime_parameters_published')}",
        f"blocker_summary={report.get('blocker_summary')}",
        "--- VARIANT SUMMARY ---",
    ]
    for row in summary:
        lines.append(
            f"{row.get('execution_mode')} / {row.get('variant')}: trades={row.get('trade_count')} "
            f"win_rate={row.get('net_win_rate_percent')} expectancy_r={row.get('expectancy_r')} "
            f"pf={row.get('profit_factor')} status={row.get('status')} blockers={row.get('blocker_summary')}"
        )
    return "\n".join(lines) + "\n"


def run_direction_brain_gate_reconstruction(
    r51_1_report_path: Path = DEFAULT_R51_1_REPORT,
    r51_0_report_path: Path = DEFAULT_R51_0_REPORT,
    event_rows_path: Path = DEFAULT_EXTENDED_EVENT_ROWS,
    fallback_event_rows_path: Path = DEFAULT_EVENT_ROWS,
    r48_regime_path: Path = DEFAULT_R48_REGIME,
    r48_no_trade_path: Path = DEFAULT_R48_NO_TRADE,
    r48_entry_path: Path = DEFAULT_R48_ENTRY,
    r48_xgb_path: Path = DEFAULT_R48_XGB,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    config: Optional[R512Config] = None,
) -> Dict[str, Any]:
    cfg = config or R512Config()
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory exists and is not empty: {output_dir}")
    _ensure_dir(output_dir)

    r51_1_report = _read_json(Path(r51_1_report_path))
    r51_0_report = _read_json(Path(r51_0_report_path))
    selected_event_path = choose_event_rows_path(Path(event_rows_path), Path(fallback_event_rows_path))
    event_rows = _read_csv(selected_event_path)
    pair_rows = _rows_by_symbol_family(event_rows)

    brain = BrainStore(
        regime_rows=_read_csv(Path(r48_regime_path)),
        no_trade_rows=_read_csv(Path(r48_no_trade_path)),
        entry_rows=_read_csv(Path(r48_entry_path)),
        xgb_rows=_read_csv(Path(r48_xgb_path)),
    )
    alignment_rows = _brain_alignment_audit(brain, event_rows, cfg)
    temporal_alignment_passed = any(_bool(r.get("alignment_passed")) for r in alignment_rows if r.get("source_name") == "r48_1_regime_timeline")

    precondition = (
        bool(r51_1_report)
        and _bool(r51_1_report.get("actual_replay_trade_sample_sufficiency_passed"))
        and not _bool(r51_1_report.get("edge_evidence_passed_after_triage"))
        and str(r51_1_report.get("primary_conclusion")) == "REPLAY_SAMPLE_SUFFICIENT_EDGE_FAILED_AFTER_ATR_SLTP"
    )
    trades: List[Dict[str, Any]] = []
    blocked: List[Dict[str, Any]] = []
    if precondition and event_rows:
        trades, blocked = replay_variants(pair_rows, brain, cfg)

    variant_summary = build_variant_summary(trades, blocked, cfg)
    best = max(variant_summary, key=lambda r: (_safe_float(r.get("expectancy_r"), -999.0), _safe_float(r.get("profit_factor"), 0.0), _safe_float(r.get("net_win_rate_percent"), 0.0)), default={})
    diagnostic_edge_candidate_found = any(_bool(r.get("edge_metric_gate_passed")) for r in variant_summary)
    brain_variant_edge_found = any(_bool(r.get("edge_metric_gate_passed")) and str(r.get("variant", "")).startswith("BRAIN") for r in variant_summary)
    flipped_variant_edge_found = any(_bool(r.get("edge_metric_gate_passed")) and str(r.get("variant", "")) == "FLIPPED_MOMENTUM" for r in variant_summary)

    blockers: List[str] = []
    if not r51_1_report:
        blockers.append("R51_1_REPORT_NOT_LOADED")
    if not precondition:
        blockers.append("R51_1_PRECONDITION_NOT_MET")
    if not event_rows:
        blockers.append("EVENT_ROWS_NOT_LOADED")
    if not temporal_alignment_passed:
        blockers.append("R48_BRAIN_TEMPORAL_ALIGNMENT_NOT_PROVEN")
    if not diagnostic_edge_candidate_found:
        blockers.append("NO_DIRECTION_OR_BRAIN_VARIANT_PROVED_EDGE")
    if diagnostic_edge_candidate_found:
        blockers.append("DIAGNOSTIC_EDGE_CANDIDATE_REQUIRES_TRUE_ALIGNMENT_AND_SHADOW_REPLAY")
    if flipped_variant_edge_found:
        blockers.append("DIRECTION_SIGN_INVERSION_CANDIDATE_REQUIRES_SEPARATE_VALIDATION")
    if brain_variant_edge_found and not temporal_alignment_passed:
        blockers.append("BRAIN_VARIANT_EDGE_CANNOT_BE_APPROVED_WITH_SYMBOL_FALLBACK_ALIGNMENT")

    if not r51_1_report or not event_rows:
        decision = "DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_MISSING_INPUTS_NO_ACTIVATION"
        next_step = "R51_1_OR_EVENT_SOURCE_REPAIR_REQUIRED"
    elif not precondition:
        decision = "DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_PRECONDITION_NOT_MET_NO_ACTIVATION"
        next_step = "R51_1_TRIAGE_REVIEW_REQUIRED"
    elif diagnostic_edge_candidate_found and temporal_alignment_passed:
        decision = "DIRECTION_BRAIN_GATE_RECONSTRUCTION_DIAGNOSTIC_CANDIDATE_READY_FOR_SHADOW_REPLAY_NO_ACTIVATION"
        next_step = "R51_3_CANDIDATE_SHADOW_REPLAY_WITH_TRUE_R48_BRAIN_ALIGNMENT_NO_ACTIVATION"
    elif diagnostic_edge_candidate_found and not temporal_alignment_passed:
        decision = "DIRECTION_BRAIN_GATE_RECONSTRUCTION_DIAGNOSTIC_CANDIDATE_HELD_FOR_BRAIN_ALIGNMENT_NO_ACTIVATION"
        next_step = "R51_3_TRUE_R48_BRAIN_FEATURE_ALIGNMENT_THEN_SHADOW_REPLAY_NO_ACTIVATION"
    else:
        decision = "DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_NO_EDGE_VARIANT_NO_ACTIVATION"
        next_step = "R51_3_ALPHA_DIRECTION_FEATURE_REBUILD_REQUIRED_NO_ACTIVATION"

    report: Dict[str, Any] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r51_2_status": "DIRECTION_BRAIN_GATE_RECONSTRUCTION_COMPLETED",
        "r51_2_decision": decision,
        "r51_2_passed": bool(precondition and event_rows and diagnostic_edge_candidate_found),
        "source_r51_1_report_loaded": bool(r51_1_report),
        "source_r51_0_report_loaded": bool(r51_0_report),
        "source_event_rows_path": str(selected_event_path),
        "source_event_rows_loaded": len(event_rows),
        "symbol_family_pair_count": len(pair_rows),
        "source_r51_1_primary_conclusion": r51_1_report.get("primary_conclusion"),
        "source_r51_1_next_step_allowed": r51_1_report.get("next_step_allowed"),
        "r51_1_confirmed_sample_sufficient_edge_failed": precondition,
        "atr_sltp_exit_used": True,
        "fixed_three_bar_exit_used": False,
        "direction_variants_tested": list(VARIANTS),
        "execution_modes_tested": list(EXECUTION_MODES),
        "variant_trade_count": len(trades),
        "variant_blocked_or_cancel_count": len(blocked),
        "brain_source_temporal_alignment_passed": temporal_alignment_passed,
        "r48_regime_rows_loaded": len(brain.regime_rows),
        "r48_no_trade_rows_loaded": len(brain.no_trade_rows),
        "r48_entry_rows_loaded": len(brain.entry_rows),
        "r48_xgb_rows_loaded": len(brain.xgb_rows),
        "diagnostic_edge_candidate_found": diagnostic_edge_candidate_found,
        "brain_variant_edge_found": brain_variant_edge_found,
        "flipped_direction_edge_found": flipped_variant_edge_found,
        "edge_evidence_approved_for_activation": False,
        "paper_start_allowed": False,
        "best_execution_mode": best.get("execution_mode", ""),
        "best_variant": best.get("variant", ""),
        "best_variant_trade_count": _safe_int(best.get("trade_count"), 0),
        "best_variant_win_rate_percent": _safe_float(best.get("net_win_rate_percent"), 0.0),
        "best_variant_expectancy_r": _safe_float(best.get("expectancy_r"), 0.0),
        "best_variant_profit_factor": _safe_float(best.get("profit_factor"), 0.0),
        "target_reward_r": cfg.target_reward_r,
        "atr_rr_breakeven_win_rate_percent": round(_breakeven_win_rate(cfg.target_reward_r), 6),
        "xgb_probability_gate_review_only": cfg.xgb_probability_gate,
        "entry_score_gate_review_only": cfg.entry_score_gate,
        "min_replay_trades_per_variant": cfg.min_replay_trades_per_variant,
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
        "blocker_count": len(blockers),
        "variant_summary_path": str(output_dir / VARIANT_SUMMARY_NAME),
        "variant_trade_path": str(output_dir / VARIANT_TRADES_NAME),
        "brain_alignment_audit_path": str(output_dir / BRAIN_ALIGNMENT_NAME),
        "gate_rejection_attribution_path": str(output_dir / GATE_ATTRIBUTION_NAME),
        "direction_source_attribution_path": str(output_dir / DIRECTION_SOURCE_ATTRIBUTION_NAME),
        "integrity_audit_path": str(output_dir / INTEGRITY_AUDIT_NAME),
        "console_summary_path": str(output_dir / CONSOLE_NAME),
        "report_path": str(output_dir / REPORT_NAME),
        **SAFETY_FLAGS,
    }

    integrity = build_integrity_audit(report)
    integrity_failures = sum(1 for row in integrity if not _bool(row.get("passed")))
    report["integrity_audit_failure_count"] = integrity_failures
    if integrity_failures:
        report["r51_2_passed"] = False
        report["r51_2_decision"] = "DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_INTEGRITY_AUDIT_NO_ACTIVATION"
        report["blocker_summary"] = list(report["blocker_summary"]) + ["INTEGRITY_AUDIT_FAILURES_PRESENT"]
        report["blocker_count"] = len(report["blocker_summary"])

    trade_fields = [
        "trade_valid", "invalid_reason", "symbol", "bar_family", "execution_mode", "variant", "signal_bar_id", "signal_event_time_ms",
        "exit_bar_id", "exit_event_time_ms", "bars_held", "direction", "direction_reason", "original_r51_direction", "price_extension_bps",
        "decision_price", "execution_vwap", "stop_price", "target_price", "target_reward_r", "stop_distance_pct", "stop_source",
        "exit_price", "exit_reason", "risk_usd", "fee_bps_per_side", "slippage_bps_applied", "friction_usd", "cost_r",
        "pnl_gross_usd", "pnl_net_usd", "pnl_net_r", "pnl_net_positive", "ofi_abs", "adverse_selection_score",
        "maker_fill_probability", "cancel_guard_passed", "cancel_reason", "atr_sltp_exit_used", "fixed_three_bar_exit_used",
        "r48_regime", "r48_regime_alignment", "r48_regime_exact_temporal_match", "r48_xgb_probability", "r48_xgb_direction",
        "r48_xgb_alignment", "r48_xgb_exact_temporal_match", "r48_no_trade_allowed", "r48_no_trade_reason", "r48_entry_score",
        "r48_entry_score_source", "brain_gate_passed", "brain_gate_reject_reason", "brain_direction_source", "order_creation_allowed", "runtime_publish_allowed",
    ]
    blocked_fields = [
        "trade_valid", "invalid_reason", "symbol", "bar_family", "execution_mode", "variant", "signal_bar_id", "signal_event_time_ms",
        "direction", "direction_reason", "price_extension_bps", "ofi_abs", "adverse_selection_score", "maker_fill_probability",
        "cancel_guard_passed", "cancel_reason", "r48_regime", "r48_regime_alignment", "r48_regime_exact_temporal_match",
        "r48_xgb_probability", "r48_xgb_direction", "r48_xgb_alignment", "r48_xgb_exact_temporal_match", "r48_no_trade_allowed",
        "r48_no_trade_reason", "r48_entry_score", "r48_entry_score_source", "brain_gate_passed", "brain_gate_reject_reason", "brain_direction_source",
    ]
    summary_fields = [
        "execution_mode", "variant", "trade_count", "blocked_or_cancel_count", "win_count", "loss_count", "net_win_rate_percent",
        "atr_rr_breakeven_win_rate_percent", "breakeven_plus_margin_percent", "expectancy_r", "profit_factor", "net_pnl_usd",
        "average_cost_r", "edge_metric_gate_passed", "sample_gate_passed", "status", "blocker_summary",
    ]
    alignment_fields = ["source_name", "row_count", "symbol_coverage_share", "exact_temporal_alignment_share", "alignment_passed", "alignment_mode", "warning"]
    gate_fields = ["execution_mode", "variant", "rejection_reason", "count"]
    direction_source_fields = [
        "execution_mode", "variant", "direction", "direction_source", "trade_count", "win_count", "loss_count", "net_win_rate_percent",
        "atr_rr_breakeven_win_rate_percent", "breakeven_plus_margin_percent", "expectancy_r", "profit_factor", "net_pnl_usd",
        "average_cost_r", "edge_metric_gate_passed", "sample_gate_passed", "status", "blocker_summary",
    ]
    _write_csv(output_dir / VARIANT_SUMMARY_NAME, variant_summary, summary_fields)
    _write_csv(output_dir / VARIANT_TRADES_NAME, trades, trade_fields)
    _write_csv(output_dir / ("r51_2_direction_variant_blocked_or_cancelled.csv"), blocked, blocked_fields)
    _write_csv(output_dir / BRAIN_ALIGNMENT_NAME, alignment_rows, alignment_fields)
    _write_csv(output_dir / GATE_ATTRIBUTION_NAME, build_gate_attribution(blocked), gate_fields)
    _write_csv(output_dir / DIRECTION_SOURCE_ATTRIBUTION_NAME, build_direction_source_attribution(trades), direction_source_fields)
    _write_csv(output_dir / INTEGRITY_AUDIT_NAME, integrity, ["check_name", "passed", "failure_summary"])
    (output_dir / CONSOLE_NAME).write_text(build_console_summary(report, variant_summary), encoding="utf-8")
    _write_json(output_dir / REPORT_NAME, report)

    if progress:
        print(build_console_summary(report, variant_summary), end="")
    return report


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description="r51.2 Direction + r48 Brain Gate Reconstruction / No Activation")
    parser.add_argument("--r51-1-report", default=str(DEFAULT_R51_1_REPORT))
    parser.add_argument("--r51-0-report", default=str(DEFAULT_R51_0_REPORT))
    parser.add_argument("--event-rows", default=str(DEFAULT_EXTENDED_EVENT_ROWS))
    parser.add_argument("--fallback-event-rows", default=str(DEFAULT_EVENT_ROWS))
    parser.add_argument("--r48-regime", default=str(DEFAULT_R48_REGIME))
    parser.add_argument("--r48-no-trade", default=str(DEFAULT_R48_NO_TRADE))
    parser.add_argument("--r48-entry", default=str(DEFAULT_R48_ENTRY))
    parser.add_argument("--r48-xgb", default=str(DEFAULT_R48_XGB))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", "--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--max-replay-rows-per-symbol-family", type=int, default=MAX_REPLAY_ROWS_PER_SYMBOL_FAMILY)
    args = parser.parse_args(argv)
    cfg = R512Config(max_replay_rows_per_symbol_family=max(0, int(args.max_replay_rows_per_symbol_family)))
    report = run_direction_brain_gate_reconstruction(
        r51_1_report_path=Path(args.r51_1_report),
        r51_0_report_path=Path(args.r51_0_report),
        event_rows_path=Path(args.event_rows),
        fallback_event_rows_path=Path(args.fallback_event_rows),
        r48_regime_path=Path(args.r48_regime),
        r48_no_trade_path=Path(args.r48_no_trade),
        r48_entry_path=Path(args.r48_entry),
        r48_xgb_path=Path(args.r48_xgb),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        config=cfg,
    )
    if not args.progress:
        path = Path(str(report.get("console_summary_path", "")))
        if path.exists():
            print(path.read_text(encoding="utf-8"), end="")
    return report


if __name__ == "__main__":
    main()
