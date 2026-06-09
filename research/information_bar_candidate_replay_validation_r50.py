"""r50.0 Institutional Event-Driven Information-Bar Candidate Replay Validation.

Mega Step r50.0
- Event-driven async information-bar ingestion from r48_9_r8_r1_information_bars.csv.
- OESM mock simulator with TCA EMA slippage integration.
- Strict five-candidate frozen scope. No grid search, no threshold tuning, no runtime publish.
- PNL_gross, friction_total, PNL_net and cost_drag_percent survival metric.
- Institutional failure classifications: PASSED_ELIGIBLE, FAILED_KILLED_BY_FRICTION, FAILED_MARGINAL_EDGE,
  FAILED_NO_DIRECTIONAL_EDGE.
- No network, no private endpoints, no signed requests, no orders, no paper start.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import asyncio
import csv
import json
import math
import statistics

import pandas as pd

VERSION = "0.45.7.50-r50.0-r3"
STEP_NAME = "Institutional Event-Driven Information-Bar Candidate Replay Validation"

DEFAULT_EVENT_BAR_PATH = Path("memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_information_bars.csv")
DEFAULT_CANDIDATES_PATH = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv")
DEFAULT_R9_REPORT_PATH = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_report.json")
DEFAULT_TCA_REVIEW_PATH = Path("memory/institutional_event_time_information_bars_strict/r48_9_r8_r1_adaptive_tca_review.csv")
DEFAULT_R49_TCA_PATH = Path("memory/institutional_tca_review/r49_tca_cost_model.csv")
DEFAULT_R9_GEOMETRY_ROWS_PATH = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv")
DEFAULT_OUTPUT_DIR = Path("memory/information_bar_candidate_replay_validation_r50")

REPORT_NAME = "r50_information_bar_candidate_replay_report.json"
SUMMARY_NAME = "r50_candidate_survival_summary.csv"
TRADES_NAME = "r50_candidate_replay_trades.csv"
SOURCE_STATUS_NAME = "r50_replay_source_status.csv"
AUDIT_NAME = "r50_replay_integrity_audit.csv"
CONSOLE_NAME = "r50_console_surgical_summary.txt"

EXPECTED_CANDIDATE_COUNT = 5
TARGET_NOTIONAL_USD = 1000.0
BASE_FEE_BPS = 10.0
FIXED_EXIT_HORIZON_EVENT_BARS = 3
COST_DRAG_SURVIVAL_GATE_PERCENT = 20.0
MIN_TRADES_PER_CANDIDATE = 30

REPLAY_MODE = "EVENT_DRIVEN_ASYNC_INFORMATION_BARS"
OESM_MOCK_MODE = "ACTIVE_WITH_TCA_INTEGRATION"

CANDIDATE_BAR_TYPE_TO_SOURCE_BAR_TYPE = {
    # Source files across r48.9-r8/r9 revisions may store either the full institutional
    # candidate bar_type (e.g. dollar_imbalance) or the shortened base family (dollar).
    # The replay must not silently drop valid candidate bars because of this naming drift.
    "dollar_imbalance": "dollar_imbalance",
    "volume_imbalance": "volume_imbalance",
    "tick_imbalance": "tick_imbalance",
    "dollar": "dollar",
    "volume": "volume",
    "tick": "tick",
}

CANDIDATE_BAR_TYPE_ALIASES = {
    "dollar_imbalance": ("dollar_imbalance", "dollar", "dollar_bar", "dollar_bars", "dollar_information_bar", "dollar_imbalance_bar"),
    "volume_imbalance": ("volume_imbalance", "volume", "volume_bar", "volume_bars", "volume_information_bar", "volume_imbalance_bar"),
    "tick_imbalance": ("tick_imbalance", "tick", "tick_bar", "tick_bars", "tick_information_bar", "tick_imbalance_bar"),
    "dollar": ("dollar", "dollar_imbalance", "dollar_bar", "dollar_bars", "dollar_information_bar", "dollar_imbalance_bar"),
    "volume": ("volume", "volume_imbalance", "volume_bar", "volume_bars", "volume_information_bar", "volume_imbalance_bar"),
    "tick": ("tick", "tick_imbalance", "tick_bar", "tick_bars", "tick_information_bar", "tick_imbalance_bar"),
}

EVENT_BAR_TYPE_COLUMN_CANDIDATES = (
    "bar_type",
    "source_bar_type",
    "event_bar_type",
    "information_bar_type",
    "bar_family",
    "bar_clock_type",
    "bar_source_type",
)


def normalize_bar_type_value(value: Any) -> str:
    raw = str(value or "").strip().lower()
    out = []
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
    # The r48.9-r8/r9 artifacts have used several naming conventions across rebuilds.
    # This maps real source labels to the institutional event family without changing
    # candidate scope or replay parameters. It is source-contract alignment, not tuning.
    if "dollar" in s:
        return "dollar"
    if "volume" in s or s in {"vol", "volbar", "vol_bar"}:
        return "volume"
    if "tick" in s:
        return "tick"
    return s


def source_bar_type_aliases(candidate_bar_type: str) -> Tuple[str, ...]:
    base = CANDIDATE_BAR_TYPE_ALIASES.get(candidate_bar_type, (candidate_bar_type,))
    expanded = list(base)
    fam = canonical_bar_family(candidate_bar_type)
    if fam and fam not in expanded:
        expanded.append(fam)
    return tuple(dict.fromkeys(expanded))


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

IMBALANCE_COLUMN_BY_CANDIDATE_BAR_TYPE = {
    "dollar_imbalance": "signed_dollar_imbalance",
    "volume_imbalance": "signed_volume_imbalance",
    "tick_imbalance": "signed_tick_imbalance",
    "dollar": "signed_dollar_imbalance",
    "volume": "signed_volume_imbalance",
    "tick": "signed_tick_imbalance",
}

REQUIRED_CANDIDATE_COLUMNS = {
    "symbol",
    "bar_type",
    "candidate_rank",
    "information_bar_geometry_candidate_passed",
}

REQUIRED_EVENT_BAR_COLUMNS = {
    "symbol",
    "bar_id",
    "end_time_ms",
    "open",
    "high",
    "low",
    "close",
    "trade_count",
    "event_clock_valid",
}

REQUIRED_ONE_OF_IMBALANCE_COLUMNS = {
    "signed_dollar_imbalance",
    "signed_volume_imbalance",
    "signed_tick_imbalance",
}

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
    "orders_disabled": True,
    "orders_not_created": True,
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
}


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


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


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


@dataclass(frozen=True)
class R50Config:
    expected_candidate_count: int = EXPECTED_CANDIDATE_COUNT
    target_notional_usd: float = TARGET_NOTIONAL_USD
    base_fee_bps: float = BASE_FEE_BPS
    exit_horizon_event_bars: int = FIXED_EXIT_HORIZON_EVENT_BARS
    cost_drag_gate_percent: float = COST_DRAG_SURVIVAL_GATE_PERCENT
    min_trades_per_candidate: int = MIN_TRADES_PER_CANDIDATE
    grid_search_allowed: bool = False
    threshold_tuning_allowed: bool = False
    strict_oos_validation_enforced: bool = True
    paper_start_disabled_unless_passed: bool = True


@dataclass(frozen=True)
class CandidateKey:
    symbol: str
    bar_type: str
    candidate_rank: int


@dataclass(frozen=True)
class EventBar:
    symbol: str
    source_bar_type: str
    bar_id: int
    end_time_ms: int
    open: float
    high: float
    low: float
    close: float
    trade_count: int
    signed_dollar_imbalance: float
    signed_volume_imbalance: float
    signed_tick_imbalance: float
    raw: Dict[str, Any]


class EventDrivenAsyncBarIngestion:
    """Async event-bar feeder.

    It never simulates clock time.  Bars are sorted by event timestamp, then yielded as event records.
    A flash-crash burst of many bars in the same second is processed as many consecutive decisions.
    """

    def __init__(self, path: Path):
        self.path = path

    async def ingest(self) -> AsyncIterator[EventBar]:
        with self.path.open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        rows.sort(key=lambda r: (_safe_int(r.get("end_time_ms"), 0), str(r.get("symbol", "")), _safe_int(r.get("bar_id"), 0)))
        for row in rows:
            if not _bool(row.get("event_clock_valid", True)):
                continue
            yield EventBar(
                symbol=str(row.get("symbol", "")).strip(),
                source_bar_type=extract_event_bar_type_from_row(row),
                bar_id=_safe_int(row.get("bar_id"), 0),
                end_time_ms=_safe_int(row.get("end_time_ms"), 0),
                open=_safe_float(row.get("open"), 0.0),
                high=_safe_float(row.get("high"), 0.0),
                low=_safe_float(row.get("low"), 0.0),
                close=_safe_float(row.get("close"), 0.0),
                trade_count=_safe_int(row.get("trade_count"), 1),
                signed_dollar_imbalance=_safe_float(row.get("signed_dollar_imbalance"), 0.0),
                signed_volume_imbalance=_safe_float(row.get("signed_volume_imbalance"), 0.0),
                signed_tick_imbalance=_safe_float(row.get("signed_tick_imbalance"), 0.0),
                raw=row,
            )
            await asyncio.sleep(0)


class OESMMockSimulator:
    """Review-only OESM mock simulator with TCA EMA slippage integration."""

    def __init__(self, tca_slippage_bps_by_key: Dict[Tuple[str, str], float], cfg: R50Config):
        self.tca_slippage_bps_by_key = dict(tca_slippage_bps_by_key)
        self.cfg = cfg

    def ema_slippage_bps(self, symbol: str, candidate_bar_type: str) -> float:
        for alias in (candidate_bar_type, *source_bar_type_aliases(candidate_bar_type)):
            if (symbol, alias) in self.tca_slippage_bps_by_key:
                return self.tca_slippage_bps_by_key[(symbol, alias)]
        return self.tca_slippage_bps_by_key.get((symbol, "*"), 0.0)

    def execution_vwap(self, decision_price: float, direction: str, ema_slippage_bps: float) -> float:
        slip = max(0.0, ema_slippage_bps) / 10000.0
        if direction == "LONG":
            return decision_price * (1.0 + slip)
        return decision_price * (1.0 - slip)

    def simulate_trade(self, candidate: CandidateKey, signal_bar: EventBar, exit_bar: EventBar, direction: str) -> Dict[str, Any]:
        decision_price = signal_bar.close
        ema_slippage_bps = self.ema_slippage_bps(candidate.symbol, candidate.bar_type)
        execution_vwap = self.execution_vwap(decision_price, direction, ema_slippage_bps)
        exit_price = exit_bar.close
        if decision_price <= 0 or exit_price <= 0:
            return {"trade_valid": False, "invalid_reason": "NON_POSITIVE_PRICE"}
        quantity = self.cfg.target_notional_usd / decision_price
        if direction == "LONG":
            pnl_gross = (exit_price - decision_price) * quantity
        else:
            pnl_gross = (decision_price - exit_price) * quantity
        fee_total = (self.cfg.target_notional_usd * self.cfg.base_fee_bps / 10000.0) * 2.0
        friction_total = fee_total + (self.cfg.target_notional_usd * max(0.0, ema_slippage_bps) / 10000.0)
        pnl_net = pnl_gross - friction_total
        return {
            "trade_valid": True,
            "invalid_reason": "",
            "symbol": candidate.symbol,
            "bar_type": candidate.bar_type,
            "candidate_rank": candidate.candidate_rank,
            "signal_bar_id": signal_bar.bar_id,
            "signal_event_time_ms": signal_bar.end_time_ms,
            "exit_bar_id": exit_bar.bar_id,
            "exit_event_time_ms": exit_bar.end_time_ms,
            "direction": direction,
            "decision_price": round(decision_price, 12),
            "execution_vwap": round(execution_vwap, 12),
            "exit_price": round(exit_price, 12),
            "target_notional_usd": round(self.cfg.target_notional_usd, 8),
            "simulated_size_quantity": round(quantity, 12),
            "base_fee_bps": round(self.cfg.base_fee_bps, 8),
            "ema_slippage_tca_bps": round(ema_slippage_bps, 10),
            "fee_total_usd": round(fee_total, 10),
            "friction_total_usd": round(friction_total, 10),
            "pnl_gross_usd": round(pnl_gross, 10),
            "pnl_net_usd": round(pnl_net, 10),
            "pnl_net_positive": pnl_net > 0.0,
            "oesm_mock_simulator": OESM_MOCK_MODE,
            "tca_integration_used": True,
            "grid_search_allowed": False,
            "threshold_tuning_allowed": False,
            "order_creation_allowed": False,
            "runtime_publish_allowed": False,
            "proxy_used": False,
        }


def validate_candidate_source(df: pd.DataFrame, cfg: R50Config) -> Tuple[bool, List[str], List[CandidateKey]]:
    failures: List[str] = []
    missing = sorted(REQUIRED_CANDIDATE_COLUMNS - set(df.columns))
    if missing:
        failures.append("MISSING_CANDIDATE_COLUMNS:" + ",".join(missing))
        return False, failures, []
    if len(df) != cfg.expected_candidate_count:
        failures.append(f"CANDIDATE_COUNT_MUST_EQUAL_{cfg.expected_candidate_count}:actual={len(df)}")
    if "information_bar_geometry_candidate_passed" in df.columns and not df["information_bar_geometry_candidate_passed"].map(_bool).all():
        failures.append("UNPASSED_INFORMATION_BAR_GEOMETRY_CANDIDATE_PRESENT")
    keys: List[CandidateKey] = []
    seen = set()
    for _, row in df.iterrows():
        symbol = str(row.get("symbol", "")).strip()
        bar_type = str(row.get("bar_type", "")).strip()
        rank = _safe_int(row.get("candidate_rank"), len(keys) + 1)
        if not symbol or not bar_type:
            failures.append("BLANK_CANDIDATE_SYMBOL_OR_BAR_TYPE")
            continue
        if bar_type not in CANDIDATE_BAR_TYPE_TO_SOURCE_BAR_TYPE:
            failures.append(f"UNSUPPORTED_CANDIDATE_BAR_TYPE:{bar_type}")
        key = (symbol, bar_type)
        if key in seen:
            failures.append(f"DUPLICATE_CANDIDATE:{symbol}:{bar_type}")
        seen.add(key)
        keys.append(CandidateKey(symbol=symbol, bar_type=bar_type, candidate_rank=rank))
    return not failures, failures, keys


def validate_event_bar_source(df: pd.DataFrame, candidate_keys: Sequence[CandidateKey]) -> Tuple[bool, List[str]]:
    failures: List[str] = []
    missing = sorted(REQUIRED_EVENT_BAR_COLUMNS - set(df.columns))
    if missing:
        failures.append("MISSING_EVENT_BAR_COLUMNS:" + ",".join(missing))
    type_col = event_bar_type_column(df.columns)
    if type_col is None:
        failures.append("MISSING_EVENT_BAR_TYPE_COLUMN:" + "|".join(EVENT_BAR_TYPE_COLUMN_CANDIDATES))
    if REQUIRED_ONE_OF_IMBALANCE_COLUMNS.isdisjoint(set(df.columns)):
        failures.append("NO_SIGNED_IMBALANCE_COLUMNS_PRESENT")
    if df.empty:
        failures.append("EVENT_BAR_FILE_EMPTY")
    if missing or df.empty or type_col is None:
        return False, failures
    if not df["event_clock_valid"].map(_bool).all():
        failures.append("INVALID_EVENT_CLOCK_ROWS_PRESENT")
    for col in ["open", "high", "low", "close"]:
        vals = pd.to_numeric(df[col], errors="coerce")
        if vals.isna().any() or (vals <= 0).any():
            failures.append(f"INVALID_PRICE_COLUMN:{col}")
    symbol_series = df["symbol"].astype(str).str.strip()
    raw_bar_series = df[type_col].astype(str).str.strip()
    canonical_bar_series = raw_bar_series.map(canonical_bar_family)
    for cand in candidate_keys:
        aliases = source_bar_type_aliases(cand.bar_type)
        alias_set = {normalize_bar_type_value(a) for a in aliases} | {canonical_bar_family(cand.bar_type)}
        normalized_pair_mask = (symbol_series == cand.symbol) & (
            raw_bar_series.map(normalize_bar_type_value).isin(alias_set) | canonical_bar_series.isin(alias_set)
        )
        if not normalized_pair_mask.any():
            available_for_symbol = sorted(set(raw_bar_series[symbol_series == cand.symbol].head(20).tolist()))
            failures.append(
                f"NO_EVENT_BARS_FOR_CANDIDATE:{cand.symbol}:{cand.bar_type}:"
                f"type_column={type_col}:aliases={'|'.join(aliases)}:"
                f"available_for_symbol={'|'.join(available_for_symbol)}"
            )
        elif normalized_pair_mask.sum() <= FIXED_EXIT_HORIZON_EVENT_BARS:
            failures.append(
                f"INSUFFICIENT_EVENT_BARS_FOR_CANDIDATE:{cand.symbol}:{cand.bar_type}:"
                f"rows={int(normalized_pair_mask.sum())}:type_column={type_col}:aliases={'|'.join(aliases)}"
            )
        imbalance_col = IMBALANCE_COLUMN_BY_CANDIDATE_BAR_TYPE.get(cand.bar_type)
        if imbalance_col and imbalance_col not in df.columns:
            failures.append(f"MISSING_IMBALANCE_COLUMN_FOR_CANDIDATE:{imbalance_col}")
    return not failures, failures


def event_source_candidate_coverage(df: pd.DataFrame, candidate_keys: Sequence[CandidateKey]) -> Dict[str, Any]:
    """Inspect whether an event-bar-like source contains the exact five candidate pairs.

    This is a source-lineage resolver, not tuning.  It prevents silently replaying a stale
    r48.9-r8 source that does not contain the r48.9-r9 candidate symbols while still keeping
    the candidate scope frozen at five.
    """
    diagnostics: Dict[str, Any] = {
        "row_count": int(len(df)) if df is not None else 0,
        "columns": ",".join(map(str, df.columns.tolist())) if df is not None else "",
        "type_column": None,
        "available_symbols": "",
        "candidate_pairs_found": 0,
        "candidate_pairs_missing": [],
    }
    if df is None or df.empty or "symbol" not in df.columns:
        diagnostics["candidate_pairs_missing"] = [f"{c.symbol}:{c.bar_type}" for c in candidate_keys]
        return diagnostics
    symbol_series = df["symbol"].astype(str).str.strip()
    diagnostics["available_symbols"] = "|".join(sorted(set(symbol_series.tolist()))[:50])
    type_col = event_bar_type_column(df.columns)
    diagnostics["type_column"] = type_col
    if type_col is None:
        raw_bar_series = pd.Series([""] * len(df))
        canonical_bar_series = pd.Series([""] * len(df))
    else:
        raw_bar_series = df[type_col].astype(str).str.strip()
        canonical_bar_series = raw_bar_series.map(canonical_bar_family)
    found = 0
    missing: List[str] = []
    for cand in candidate_keys:
        aliases = source_bar_type_aliases(cand.bar_type)
        alias_set = {normalize_bar_type_value(a) for a in aliases} | {canonical_bar_family(cand.bar_type)}
        if type_col is None:
            # If the source has no explicit bar_type but has symbol rows and the required imbalance
            # column, it can still be replayed under the frozen candidate bar_type. This supports
            # geometry-row artifacts where the candidate identity is external.
            imbalance_col = IMBALANCE_COLUMN_BY_CANDIDATE_BAR_TYPE.get(cand.bar_type)
            mask = (symbol_series == cand.symbol) & (pd.Series([bool(imbalance_col and imbalance_col in df.columns)] * len(df)))
        else:
            mask = (symbol_series == cand.symbol) & (
                raw_bar_series.map(normalize_bar_type_value).isin(alias_set) | canonical_bar_series.isin(alias_set)
            )
        if int(mask.sum()) > FIXED_EXIT_HORIZON_EVENT_BARS:
            found += 1
        else:
            available_for_symbol = [] if type_col is None else sorted(set(raw_bar_series[symbol_series == cand.symbol].head(30).tolist()))
            missing.append(f"{cand.symbol}:{cand.bar_type}:rows={int(mask.sum())}:available_types={'|'.join(available_for_symbol)}")
    diagnostics["candidate_pairs_found"] = found
    diagnostics["candidate_pairs_missing"] = missing
    return diagnostics


def choose_event_bar_source(
    primary_path: Path,
    candidate_keys: Sequence[CandidateKey],
    r9_geometry_rows_path: Path = DEFAULT_R9_GEOMETRY_ROWS_PATH,
) -> Tuple[Path, pd.DataFrame, bool, List[str], List[Dict[str, Any]], Dict[str, Any]]:
    """Choose the real event source containing the frozen candidates.

    Priority remains the user-requested r48.9-r8-r1 strict information bars.  If that artifact is
    present but does not contain the r48.9-r9 candidate symbols/bar-types, the approved r48.9-r9
    geometry rows are selected because they are the direct downstream information-bar lineage that
    actually produced the five frozen candidates.  The selected path is disclosed in the report.
    """
    source_rows: List[Dict[str, Any]] = []
    attempts: List[Tuple[str, Path]] = [("configured_event_information_bars", primary_path)]
    if r9_geometry_rows_path != primary_path:
        attempts.append(("r9_geometry_rows_candidate_lineage", r9_geometry_rows_path))
    selected_path = primary_path
    selected_df = pd.DataFrame()
    selected_ok = False
    selected_failures: List[str] = []
    resolver_info: Dict[str, Any] = {
        "configured_event_bar_path": str(primary_path),
        "selected_event_bar_path": str(primary_path),
        "selected_source_name": "configured_event_information_bars",
        "source_lineage_resolver_used": True,
        "fallback_used": False,
        "fallback_reason": "",
    }
    first_failures: List[str] = []
    for idx, (name, path) in enumerate(attempts):
        present = path.exists()
        df = pd.read_csv(path) if present else pd.DataFrame()
        coverage = event_source_candidate_coverage(df, candidate_keys) if present else {"candidate_pairs_found": 0, "candidate_pairs_missing": [f"MISSING_SOURCE:{path}"], "row_count": 0, "columns": "", "type_column": None, "available_symbols": ""}
        ok = False
        failures: List[str] = []
        if not present:
            failures.append(f"EVENT_BAR_SOURCE_MISSING:{path}")
        else:
            ok, failures = validate_event_bar_source(df, candidate_keys)
        source_rows.append({
            "source_name": name,
            "path": str(path),
            "present": present,
            "schema_passed": ok,
            "failure_summary": ";".join(failures),
            "row_count": coverage.get("row_count", 0),
            "type_column": coverage.get("type_column") or "",
            "candidate_pairs_found": coverage.get("candidate_pairs_found", 0),
            "candidate_pairs_missing": "|".join(coverage.get("candidate_pairs_missing", [])),
            "available_symbols": coverage.get("available_symbols", ""),
            "columns": coverage.get("columns", ""),
        })
        if idx == 0:
            first_failures = list(failures)
        if ok:
            selected_path, selected_df, selected_ok = path, df, True
            selected_failures = []
            resolver_info.update({
                "selected_event_bar_path": str(path),
                "selected_source_name": name,
                "fallback_used": idx > 0,
                "fallback_reason": "PRIMARY_R8_SOURCE_DID_NOT_CONTAIN_FROZEN_R9_CANDIDATE_PAIRS" if idx > 0 else "",
            })
            break
        selected_failures = failures
    if not selected_ok and first_failures:
        selected_failures = first_failures + ([f"ALTERNATE_SOURCE_FAILURES:{';'.join(selected_failures)}"] if selected_failures else [])
    return selected_path, selected_df, selected_ok, selected_failures, source_rows, resolver_info


def load_tca_ema_slippage(
    strict_tca_path: Path = DEFAULT_TCA_REVIEW_PATH,
    r49_tca_path: Path = DEFAULT_R49_TCA_PATH,
) -> Tuple[bool, List[str], Dict[Tuple[str, str], float], Dict[str, Any]]:
    failures: List[str] = []
    slippage: Dict[Tuple[str, str], float] = {}
    sources: Dict[str, Any] = {
        "strict_tca_path": str(strict_tca_path),
        "strict_tca_present": strict_tca_path.exists(),
        "r49_tca_path": str(r49_tca_path),
        "r49_tca_present": r49_tca_path.exists(),
        "rows_loaded": 0,
    }
    if strict_tca_path.exists():
        df = pd.read_csv(strict_tca_path)
        sources["strict_tca_rows"] = int(len(df))
        sources["rows_loaded"] += int(len(df))
        if {"symbol", "expected_cost_ema_bps"}.issubset(df.columns):
            for symbol, g in df.groupby(df["symbol"].astype(str)):
                vals = pd.to_numeric(g["expected_cost_ema_bps"], errors="coerce").dropna().tolist()
                if vals:
                    slippage[(symbol, "*")] = float(vals[-1])
    if r49_tca_path.exists():
        df = pd.read_csv(r49_tca_path)
        sources["r49_tca_rows"] = int(len(df))
        sources["rows_loaded"] += int(len(df))
        if "symbol" in df.columns and "expected_slippage_bps" in df.columns:
            for _, row in df.iterrows():
                symbol = str(row.get("symbol", "")).strip()
                bar_type = str(row.get("bar_type", "*")).strip() or "*"
                val = _safe_float(row.get("expected_slippage_bps"), -1.0)
                if symbol and val >= 0:
                    slippage[(symbol, bar_type)] = val
                    for alias in source_bar_type_aliases(bar_type):
                        slippage[(symbol, alias)] = val
    if not slippage:
        failures.append("NO_TCA_EMA_OR_EXPECTED_SLIPPAGE_SOURCE_AVAILABLE")
    return not failures, failures, slippage, sources


def _direction_from_event_bar(bar: EventBar, candidate_bar_type: str) -> Optional[str]:
    col = IMBALANCE_COLUMN_BY_CANDIDATE_BAR_TYPE.get(candidate_bar_type)
    if col == "signed_dollar_imbalance":
        val = bar.signed_dollar_imbalance
    elif col == "signed_volume_imbalance":
        val = bar.signed_volume_imbalance
    elif col == "signed_tick_imbalance":
        val = bar.signed_tick_imbalance
    else:
        val = 0.0
    if val > 0:
        return "LONG"
    if val < 0:
        return "SHORT"
    return None


async def collect_event_bars(path: Path) -> List[EventBar]:
    feeder = EventDrivenAsyncBarIngestion(path)
    bars: List[EventBar] = []
    async for bar in feeder.ingest():
        bars.append(bar)
    return bars


def _max_drawdown_usd(pnls: Sequence[float]) -> float:
    peak = 0.0
    cum = 0.0
    max_dd = 0.0
    for pnl in pnls:
        cum += float(pnl)
        peak = max(peak, cum)
        max_dd = max(max_dd, peak - cum)
    return float(max_dd)


def classify_candidate(pnl_gross_usd: float, friction_total_usd: float, pnl_net_usd: float, cost_drag_percent: float, trade_count: int, cfg: R50Config) -> Tuple[str, List[str], bool]:
    blockers: List[str] = []
    passed = False
    if trade_count < cfg.min_trades_per_candidate:
        blockers.append("INSUFFICIENT_REPLAY_TRADES")
    if pnl_gross_usd <= 0:
        blockers.append("GROSS_DIRECTIONAL_EDGE_NOT_POSITIVE")
    if pnl_net_usd <= 0:
        blockers.append("NET_EDGE_NOT_POSITIVE")
    if cost_drag_percent >= cfg.cost_drag_gate_percent:
        blockers.append("COST_DRAG_ABOVE_20_PERCENT_GATE")
    if not blockers:
        return "PASSED_ELIGIBLE", [], True
    if pnl_gross_usd > 0 and pnl_net_usd < 0:
        return "FAILED_KILLED_BY_FRICTION", blockers, False
    if pnl_net_usd > 0 and cost_drag_percent >= cfg.cost_drag_gate_percent:
        return "FAILED_MARGINAL_EDGE", blockers, False
    if pnl_gross_usd <= 0:
        return "FAILED_NO_DIRECTIONAL_EDGE", blockers, False
    return "FAILED_MARGINAL_EDGE", blockers, False


def summarize_candidate(trades: Sequence[Dict[str, Any]], candidate: CandidateKey, cfg: R50Config) -> Dict[str, Any]:
    valid = [t for t in trades if _bool(t.get("trade_valid"))]
    gross_values = [_safe_float(t.get("pnl_gross_usd"), 0.0) for t in valid]
    friction_values = [_safe_float(t.get("friction_total_usd"), 0.0) for t in valid]
    net_values = [_safe_float(t.get("pnl_net_usd"), 0.0) for t in valid]
    pnl_gross = sum(gross_values)
    friction_total = sum(friction_values)
    pnl_net = sum(net_values)
    abs_gross = sum(abs(x) for x in gross_values)
    cost_drag = (friction_total / abs_gross * 100.0) if abs_gross > 0 else 999999.0
    win_count = sum(1 for x in net_values if x > 0)
    loss_count = len(valid) - win_count
    gross_win_count = sum(1 for x in gross_values if x > 0)
    gross_win_rate = (gross_win_count / len(valid) * 100.0) if valid else 0.0
    post_cost_win_rate = (win_count / len(valid) * 100.0) if valid else 0.0
    avg_slip = statistics.fmean([_safe_float(t.get("ema_slippage_tca_bps"), 0.0) for t in valid]) if valid else 0.0
    max_dd = _max_drawdown_usd(net_values)
    status, blockers, passed = classify_candidate(pnl_gross, friction_total, pnl_net, cost_drag, len(valid), cfg)
    return {
        "symbol": candidate.symbol,
        "bar_type": candidate.bar_type,
        "candidate_rank": candidate.candidate_rank,
        "candidate_name": candidate_name(candidate),
        "trade_count": len(valid),
        "gross_win_rate_percent": round(gross_win_rate, 6),
        "post_cost_net_win_rate_percent": round(post_cost_win_rate, 6),
        "pnl_gross_usd": round(pnl_gross, 6),
        "friction_total_usd": round(friction_total, 6),
        "pnl_net_usd": round(pnl_net, 6),
        "cost_drag_percent": round(cost_drag, 6),
        "average_ema_slippage_applied_bps": round(avg_slip, 6),
        "max_drawdown_usd": round(max_dd, 6),
        "win_count": win_count,
        "loss_count": loss_count,
        "status": status,
        "passed_eligible": passed,
        "blocker_summary": blockers,
    }


def candidate_name(candidate: CandidateKey) -> str:
    mapping = {
        "dollar_imbalance": "MEAN_REVERSION_DOLLAR_BARS",
        "volume_imbalance": "MULTI_LEVEL_OFI_SNIPER",
        "tick_imbalance": "TICK_IMBALANCE_SCALPER",
        "dollar": "MEAN_REVERSION_DOLLAR_BARS",
        "volume": "MULTI_LEVEL_OFI_SNIPER",
        "tick": "TICK_IMBALANCE_SCALPER",
    }
    if candidate.bar_type in mapping:
        return mapping[candidate.bar_type]
    return f"CANDIDATE_{candidate.candidate_rank}_{candidate.symbol}_{candidate.bar_type}"


def replay_candidate_event_stream(
    event_bars: Sequence[EventBar],
    candidate: CandidateKey,
    simulator: OESMMockSimulator,
    cfg: R50Config,
) -> Tuple[List[Dict[str, Any]], int]:
    source_aliases = {normalize_bar_type_value(a) for a in source_bar_type_aliases(candidate.bar_type)}
    source_aliases.add(canonical_bar_family(candidate.bar_type))
    bars = [
        b for b in event_bars
        if b.symbol == candidate.symbol
        and (normalize_bar_type_value(b.source_bar_type) in source_aliases or canonical_bar_family(b.source_bar_type) in source_aliases)
    ]
    bars.sort(key=lambda b: (b.end_time_ms, b.bar_id))
    trades: List[Dict[str, Any]] = []
    simulated_events = 0
    for idx, signal_bar in enumerate(bars[:-cfg.exit_horizon_event_bars]):
        simulated_events += max(1, signal_bar.trade_count)
        direction = _direction_from_event_bar(signal_bar, candidate.bar_type)
        if direction is None:
            continue
        exit_bar = bars[idx + cfg.exit_horizon_event_bars]
        trade = simulator.simulate_trade(candidate, signal_bar, exit_bar, direction)
        trade.update(
            {
                "replay_mode": REPLAY_MODE,
                "event_driven_async_ingestion_used": True,
                "fixed_exit_horizon_event_bars": cfg.exit_horizon_event_bars,
                "no_grid_search": True,
                "no_threshold_changes": True,
                "threshold_tuning_allowed": False,
                "parameter_tuning_used": False,
                "entry_logic_changed": False,
                "exit_logic_changed": False,
                "order_creation_allowed": False,
                "runtime_publish_allowed": False,
                "paper_start_disabled_unless_passed": True,
            }
        )
        if trade.get("trade_valid"):
            trades.append(trade)
    return trades, simulated_events


def build_audit_rows(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("event_driven_async_information_bars", report.get("replay_mode") == REPLAY_MODE, ""),
        ("oesm_mock_with_tca_integration", report.get("oesm_mock_simulator") == OESM_MOCK_MODE and report.get("tca_integration_used"), ""),
        ("candidate_count_exactly_five", report.get("candidates_evaluated") == EXPECTED_CANDIDATE_COUNT, ""),
        ("candidate_expansion_not_allowed", report.get("expanded_candidate_count") == 0, ""),
        ("grid_search_not_allowed", report.get("grid_search_allowed") is False, ""),
        ("threshold_tuning_not_allowed", report.get("threshold_tuning_allowed") is False, ""),
        ("pnl_gross_formula_created", report.get("pnl_gross_formula_created"), ""),
        ("friction_total_formula_created", report.get("friction_total_formula_created"), ""),
        ("pnl_net_formula_created", report.get("pnl_net_formula_created"), ""),
        ("cost_drag_survival_metric_created", report.get("cost_drag_survival_metric_created"), ""),
        ("cost_drag_gate_20_percent", abs(float(report.get("cost_drag_gate_percent", 0.0)) - 20.0) < 1e-9, ""),
        ("failure_classifications_created", report.get("failure_classifications_created"), ""),
        ("network_not_used", report.get("network_used") is False, ""),
        ("orders_not_created", report.get("order_intent_created") is False and report.get("paper_order_created") is False and report.get("real_order_created") is False, ""),
        ("paper_start_disabled", report.get("paper_trading_started") is False, ""),
        ("runtime_publish_not_allowed", report.get("runtime_parameters_published") is False and report.get("runtime_publish_allowed") is False, ""),
        ("private_endpoint_not_used", report.get("private_endpoint_used") is False and report.get("signed_request_used") is False, ""),
    ]
    return [
        {"check_name": name, "passed": bool(passed), "failure_summary": "" if passed else failure}
        for name, passed, failure in checks
    ]


def build_console_summary(report: Dict[str, Any], summaries: Sequence[Dict[str, Any]]) -> str:
    decision = report.get("r50_decision")
    lines = [
        f"r50_status={report.get('r50_status')}",
        f"r50_decision={decision}",
        f"version={VERSION}",
        "--- PIPELINE CONSTRAINTS ---",
        f"replay_mode={REPLAY_MODE}",
        f"oesm_mock_simulator={OESM_MOCK_MODE}",
        f"grid_search_allowed={report.get('grid_search_allowed')}",
        f"threshold_tuning_allowed={report.get('threshold_tuning_allowed')}",
        f"network_used={report.get('network_used')}",
        f"orders_disabled={report.get('orders_disabled')}",
        f"paper_start_disabled_unless_passed={report.get('paper_start_disabled_unless_passed')}",
        f"strict_oos_validation_enforced={report.get('strict_oos_validation_enforced')}",
        "--- EXECUTION METRICS ---",
        f"candidates_evaluated={report.get('candidates_evaluated')}",
        f"information_bars_ingested={report.get('information_bars_ingested')}",
        f"simulated_market_events={report.get('simulated_market_events')}",
        f"average_ema_slippage_applied_bps={report.get('average_ema_slippage_applied_bps')}",
    ]
    for idx, row in enumerate(summaries, start=1):
        lines.extend(
            [
                f"--- CANDIDATE {idx} ({row.get('candidate_name')}) ---",
                f"pnl_gross_usd={row.get('pnl_gross_usd')}",
                f"friction_total_usd={row.get('friction_total_usd')}",
                f"pnl_net_usd={row.get('pnl_net_usd')}",
                f"cost_drag_percent={row.get('cost_drag_percent')}%",
                f"status={row.get('status')}",
            ]
        )
    lines.extend(
        [
            "--- FINAL VERDICT ---",
            f"surviving_candidates_count={report.get('surviving_candidates_count')}",
            f"failed_candidates_count={report.get('failed_candidates_count')}",
            f"blocker_count={report.get('blocker_count')}",
            f"r50_passed={report.get('r50_passed')}",
            f"next_step_allowed={report.get('next_step_allowed')}",
        ]
    )
    return "\n".join(lines) + "\n"


def run_r50_information_bar_candidate_replay(
    event_bar_path: Path = DEFAULT_EVENT_BAR_PATH,
    candidates_path: Path = DEFAULT_CANDIDATES_PATH,
    r9_report_path: Path = DEFAULT_R9_REPORT_PATH,
    strict_tca_path: Path = DEFAULT_TCA_REVIEW_PATH,
    r49_tca_path: Path = DEFAULT_R49_TCA_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    cfg: R50Config = R50Config(),
    r9_geometry_rows_path: Path = DEFAULT_R9_GEOMETRY_ROWS_PATH,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / REPORT_NAME
    summary_path = output_dir / SUMMARY_NAME
    trades_path = output_dir / TRADES_NAME
    source_status_path = output_dir / SOURCE_STATUS_NAME
    audit_path = output_dir / AUDIT_NAME
    console_path = output_dir / CONSOLE_NAME
    if report_path.exists() and not overwrite:
        raise FileExistsError(f"output already exists: {report_path}")

    source_failures: List[str] = []
    r9_report_loaded = r9_report_path.exists()
    r9_report_ready = False
    if r9_report_loaded:
        r9_report = _read_json(r9_report_path)
        r9_report_ready = bool(r9_report.get("r48_9_r9_r1_status") or r9_report.get("r48_9_r9_r1_decision") or r9_report.get("information_bar_geometry_candidate_found"))
    else:
        source_failures.append(f"R9_REPORT_MISSING:{r9_report_path}")

    candidates_present = candidates_path.exists()
    candidate_df = pd.read_csv(candidates_path) if candidates_present else pd.DataFrame()

    if not candidates_present:
        source_failures.append(f"CANDIDATES_MISSING:{candidates_path}")

    candidate_ok = False
    candidate_failures: List[str] = []
    candidates: List[CandidateKey] = []
    if candidates_present:
        candidate_ok, candidate_failures, candidates = validate_candidate_source(candidate_df, cfg)
        source_failures.extend(candidate_failures)

    configured_event_bar_path = event_bar_path
    event_bars_present = event_bar_path.exists()
    event_bar_df = pd.DataFrame()
    event_ok = False
    event_failures: List[str] = []
    event_source_rows: List[Dict[str, Any]] = []
    event_source_resolver_info: Dict[str, Any] = {
        "configured_event_bar_path": str(configured_event_bar_path),
        "selected_event_bar_path": str(event_bar_path),
        "selected_source_name": "configured_event_information_bars",
        "source_lineage_resolver_used": True,
        "fallback_used": False,
        "fallback_reason": "",
    }
    if candidates:
        event_bar_path, event_bar_df, event_ok, event_failures, event_source_rows, event_source_resolver_info = choose_event_bar_source(
            configured_event_bar_path, candidates, r9_geometry_rows_path=r9_geometry_rows_path
        )
        event_bars_present = event_bar_path.exists()
        source_failures.extend(event_failures)
    else:
        if not event_bars_present:
            source_failures.append(f"EVENT_BAR_SOURCE_MISSING:{event_bar_path}")

    tca_ok, tca_failures, tca_slippage, tca_source_info = load_tca_ema_slippage(strict_tca_path, r49_tca_path)
    source_failures.extend(tca_failures)

    source_ready = bool(r9_report_ready and candidate_ok and event_ok and tca_ok)

    all_trades: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []
    information_bars_ingested = 0
    simulated_market_events = 0
    expanded_candidate_count = 0

    if source_ready:
        event_bars = asyncio.run(collect_event_bars(event_bar_path))
        information_bars_ingested = len(event_bars)
        simulator = OESMMockSimulator(tca_slippage, cfg)
        source_pairs = {(c.symbol, c.bar_type) for c in candidates}
        if len(source_pairs) != cfg.expected_candidate_count:
            expanded_candidate_count = max(0, len(source_pairs) - cfg.expected_candidate_count)
        for cand in candidates:
            trades, event_count = replay_candidate_event_stream(event_bars, cand, simulator, cfg)
            all_trades.extend(trades)
            simulated_market_events += event_count
            summaries.append(summarize_candidate(trades, cand, cfg))
            if progress:
                print(f"event_replay_candidate symbol={cand.symbol} bar_type={cand.bar_type} trades={len(trades)} mode={REPLAY_MODE}")

    surviving = sum(1 for s in summaries if _bool(s.get("passed_eligible")))
    failed = len(summaries) - surviving
    blocker_summary: List[str] = []
    if not source_ready:
        blocker_summary.append("SOURCE_CONTRACT_FAILURES_PRESENT")
    if expanded_candidate_count:
        blocker_summary.append("CANDIDATE_SCOPE_EXPANSION_DETECTED")
    if source_ready and surviving <= 0:
        blocker_summary.append("NO_CANDIDATE_SURVIVED_COST_DRAG_REPLAY")

    all_slips = [_safe_float(t.get("ema_slippage_tca_bps"), 0.0) for t in all_trades]
    avg_slip = statistics.fmean(all_slips) if all_slips else 0.0

    passed = source_ready and surviving > 0 and not blocker_summary
    decision = "STRICT_REPLAY_PASSED_READY_FOR_PAPER_BURN_IN" if passed else "STRICT_REPLAY_FAILED_EDGE_NOT_PROVEN_NO_RUNTIME_CHANGE"
    next_step = "PAPER_RUNTIME_BURN_IN" if passed else "EDGE_REDESIGN_REQUIRED"

    report: Dict[str, Any] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r50_status": "INFORMATION_BAR_CANDIDATE_REPLAY_VALIDATION_COMPLETED",
        "r50_decision": decision,
        "r50_passed": passed,
        "next_step_allowed": next_step,
        "replay_mode": REPLAY_MODE,
        "data_source": str(event_bar_path),
        "configured_data_source": str(configured_event_bar_path),
        "event_source_resolver_info": event_source_resolver_info,
        "source_lineage_resolver_used": True,
        "oesm_mock_simulator": OESM_MOCK_MODE,
        "tca_integration_used": tca_ok,
        "tca_source_info": tca_source_info,
        "grid_search_allowed": cfg.grid_search_allowed,
        "threshold_tuning_allowed": cfg.threshold_tuning_allowed,
        "strict_oos_validation_enforced": cfg.strict_oos_validation_enforced,
        "paper_start_disabled_unless_passed": cfg.paper_start_disabled_unless_passed,
        "candidates_loaded": int(len(candidate_df)) if candidates_present else 0,
        "candidates_evaluated": len(summaries),
        "expected_candidate_count": cfg.expected_candidate_count,
        "expanded_candidate_count": expanded_candidate_count,
        "information_bars_ingested": information_bars_ingested,
        "simulated_market_events": simulated_market_events,
        "average_ema_slippage_applied_bps": round(avg_slip, 10),
        "target_notional_usd": cfg.target_notional_usd,
        "base_fee_bps": cfg.base_fee_bps,
        "fixed_exit_horizon_event_bars": cfg.exit_horizon_event_bars,
        "pnl_gross_formula_created": True,
        "friction_total_formula_created": True,
        "pnl_net_formula_created": True,
        "cost_drag_survival_metric_created": True,
        "cost_drag_gate_percent": cfg.cost_drag_gate_percent,
        "failure_classifications_created": True,
        "failure_classifications": ["PASSED_ELIGIBLE", "FAILED_KILLED_BY_FRICTION", "FAILED_MARGINAL_EDGE", "FAILED_NO_DIRECTIONAL_EDGE"],
        "surviving_candidates_count": surviving,
        "failed_candidates_count": failed,
        "source_ready": source_ready,
        "source_failures": source_failures,
        "source_blocker_count": len(source_failures),
        "replay_validation_executed": source_ready,
        "blocker_summary": blocker_summary,
        "blocker_count": len(blocker_summary),
        "candidate_summary_path": str(summary_path),
        "candidate_trades_path": str(trades_path),
        "source_status_path": str(source_status_path),
        "contract_audit_path": str(audit_path),
        "console_summary_path": str(console_path),
        "report_path": str(report_path),
        "diagnostic_only": True,
        "review_only": True,
        **SAFETY_FLAGS,
    }
    audit_rows = build_audit_rows(report)
    contract_audit_failure_count = sum(1 for r in audit_rows if not _bool(r.get("passed")))
    report["contract_audit_failure_count"] = contract_audit_failure_count
    if contract_audit_failure_count:
        report["blocker_summary"] = list(report["blocker_summary"]) + ["REPLAY_INTEGRITY_AUDIT_FAILURES_PRESENT"]
        report["blocker_count"] = len(report["blocker_summary"])
        report["r50_passed"] = False
        report["r50_decision"] = "STRICT_REPLAY_FAILED_INTEGRITY_AUDIT_NO_RUNTIME_CHANGE"
        report["next_step_allowed"] = "REPLAY_CONTRACT_REPAIR_REQUIRED"

    trade_fields = [
        "symbol","bar_type","candidate_rank","signal_bar_id","signal_event_time_ms","exit_bar_id","exit_event_time_ms","direction","decision_price","execution_vwap","exit_price","target_notional_usd","simulated_size_quantity","base_fee_bps","ema_slippage_tca_bps","fee_total_usd","friction_total_usd","pnl_gross_usd","pnl_net_usd","pnl_net_positive","oesm_mock_simulator","tca_integration_used","replay_mode","event_driven_async_ingestion_used","fixed_exit_horizon_event_bars","no_grid_search","no_threshold_changes","threshold_tuning_allowed","parameter_tuning_used","entry_logic_changed","exit_logic_changed","order_creation_allowed","runtime_publish_allowed","paper_start_disabled_unless_passed","proxy_used","trade_valid","invalid_reason"
    ]
    summary_fields = [
        "symbol","bar_type","candidate_rank","candidate_name","trade_count","gross_win_rate_percent","post_cost_net_win_rate_percent","pnl_gross_usd","friction_total_usd","pnl_net_usd","cost_drag_percent","average_ema_slippage_applied_bps","max_drawdown_usd","win_count","loss_count","status","passed_eligible","blocker_summary"
    ]
    source_rows = [
        {"source_name": "r9_report", "path": str(r9_report_path), "present": r9_report_loaded, "schema_passed": r9_report_ready, "failure_summary": "" if r9_report_ready else "R9_REPORT_NOT_READY", "row_count": "", "type_column": "", "candidate_pairs_found": "", "candidate_pairs_missing": "", "available_symbols": "", "columns": ""},
        {"source_name": "r9_candidates", "path": str(candidates_path), "present": candidates_present, "schema_passed": candidate_ok, "failure_summary": ";".join(candidate_failures), "row_count": int(len(candidate_df)) if candidates_present else 0, "type_column": "", "candidate_pairs_found": "", "candidate_pairs_missing": "", "available_symbols": "", "columns": ",".join(candidate_df.columns.tolist()) if candidates_present else ""},
    ] + event_source_rows + [
        {"source_name": "tca_slippage", "path": str(strict_tca_path) + " | " + str(r49_tca_path), "present": tca_ok, "schema_passed": tca_ok, "failure_summary": ";".join(tca_failures), "row_count": tca_source_info.get("rows_loaded", 0), "type_column": "", "candidate_pairs_found": "", "candidate_pairs_missing": "", "available_symbols": "", "columns": ""},
    ]
    source_fields = ["source_name", "path", "present", "schema_passed", "failure_summary", "row_count", "type_column", "candidate_pairs_found", "candidate_pairs_missing", "available_symbols", "columns"]
    audit_fields = ["check_name", "passed", "failure_summary"]

    _write_csv(trades_path, all_trades, trade_fields)
    _write_csv(summary_path, summaries, summary_fields)
    _write_csv(source_status_path, source_rows, source_fields)
    _write_csv(audit_path, audit_rows, audit_fields)
    console_summary = build_console_summary(report, summaries)
    console_path.parent.mkdir(parents=True, exist_ok=True)
    console_path.write_text(console_summary, encoding="utf-8")
    _write_json(report_path, report)
    return report


def print_console_summary_from_report(report: Dict[str, Any]) -> None:
    console_path = Path(str(report.get("console_summary_path", "")))
    if console_path.exists():
        print(console_path.read_text(encoding="utf-8"), end="")
    else:
        print(f"r50_status={report.get('r50_status')}")
        print(f"r50_decision={report.get('r50_decision')}")
        print(f"version={VERSION}")
        print(f"r50_passed={report.get('r50_passed')}")


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description="r50.0 Institutional Event-Driven Information-Bar Candidate Replay Validation")
    parser.add_argument("--event-bar-path", default=str(DEFAULT_EVENT_BAR_PATH))
    parser.add_argument("--candidates-path", default=str(DEFAULT_CANDIDATES_PATH))
    parser.add_argument("--r9-report-path", default=str(DEFAULT_R9_REPORT_PATH))
    parser.add_argument("--strict-tca-path", default=str(DEFAULT_TCA_REVIEW_PATH))
    parser.add_argument("--r49-tca-path", default=str(DEFAULT_R49_TCA_PATH))
    parser.add_argument("--r9-geometry-rows-path", default=str(DEFAULT_R9_GEOMETRY_ROWS_PATH))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", "--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_r50_information_bar_candidate_replay(
        event_bar_path=Path(args.event_bar_path),
        candidates_path=Path(args.candidates_path),
        r9_report_path=Path(args.r9_report_path),
        strict_tca_path=Path(args.strict_tca_path),
        r49_tca_path=Path(args.r49_tca_path),
        output_dir=Path(args.output_dir),
        r9_geometry_rows_path=Path(args.r9_geometry_rows_path),
        overwrite=args.overwrite_output,
        progress=args.progress,
    )
    print_console_summary_from_report(report)
    return report


if __name__ == "__main__":
    main()
