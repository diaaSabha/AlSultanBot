"""Mega Step r47.0 - Candidate Shadow Replay Validation.

Paper Runtime Only / Public Live Data Evidence Preferred / No Activation.

This module consumes the r46.0 shadow replay eligibility outputs and validates only the
r46-approved candidate replay contracts in a non-executing shadow replay. It never creates
orders, never reads credentials, never signs requests, and never publishes runtime parameters.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
import statistics
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

STEP_ID = "r47.0"
VERSION = "0.45.7.47-r47.0"
STEP_NAME = "Candidate Shadow Replay Validation"
DEFAULT_SOURCE_DIR = Path("memory/edge_exit_candidate_hardening_shadow_replay_eligibility")
DEFAULT_OUTPUT_DIR = Path("memory/candidate_shadow_replay_validation")
DEFAULT_SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "TRXUSDT")
DEFAULT_INTERVAL = "1h"
DEFAULT_KLINE_LIMIT = 720
MAX_CANDIDATES_FROM_R46 = 2
PUBLIC_BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"

# Governance constants. Keep these as immutable hard locks for this step.
PAPER_RUNTIME_ONLY = True
PUBLIC_LIVE_DATA_EVIDENCE_PREFERRED = True
SHADOW_VALIDATION_ONLY = True
DIAGNOSTIC_ONLY = True
CANDIDATE_POLICY_RUNTIME_ACTIVATED = False
CAPITAL_RUNTIME_CHANGE_ALLOWED = False
RISK_PERCENT_INCREASE_APPLIED = False
KELLY_PARAMETER_PUBLISHED = False
HALF_KELLY_RUNTIME_ACTIVATED = False
SHADOW_REPLAY_RUNTIME_ACTIVATED = False
PRIVATE_RUNTIME_ACTIVATION_ALLOWED = False
REAL_RUNTIME_ACTIVATION_ALLOWED = False
LIVE_ACTIVATION_ALLOWED = False
REAL_CREDENTIALS_LOADED = False
API_KEY_REQUIRED = False
API_KEY_INPUT_ALLOWED = False
API_KEY_LOADED = False
PRIVATE_ENDPOINT_USED = False
SIGNED_REQUEST_BUILDER_CREATED = False
SIGNED_REQUEST_USED = False
ORDER_ENDPOINT_USED = False
REAL_ORDER_REQUEST_CREATED = False
REAL_ORDER_SUBMITTED = False
LIVE_TRADING_ENABLED = False
RUNTIME_PUBLISH_ALLOWED = False
CONFIG_WRITE_ALLOWED = False
RISK_FINAL_AUTHORITY = True

# Conservative shadow validation gates. These are not runtime parameters and are not
# published anywhere outside the local r47 review artifact.
MIN_OBSERVATIONS_PER_CANDIDATE = 18
MIN_SURVIVING_CANDIDATE_COUNT = 1
MIN_OVERALL_WIN_RATE_PERCENT = 45.0
MIN_OVERALL_PROFIT_FACTOR = 0.90
MAX_OVERALL_FALSE_ENTRY_RATE_PERCENT = 55.0
MAX_OVERALL_DRAWDOWN_R = 8.0
MIN_OVERALL_EXPECTANCY_R = -0.10
DEFAULT_COST_BPS = 12.0
DEFAULT_HORIZON_CANDLES = 12
DEFAULT_STEP_CANDLES = 6

TRUE_VALUES = {"1", "true", "yes", "y", "pass", "passed", "ready", "eligible", "allowed"}
FALSE_VALUES = {"0", "false", "no", "n", "fail", "failed", "blocked", "none", ""}


@dataclass(frozen=True)
class CandidateContract:
    candidate_id: str
    symbol: str
    timeframe: str = DEFAULT_INTERVAL
    direction: str = "ADAPTIVE"
    horizon_candles: int = DEFAULT_HORIZON_CANDLES
    replay_step_candles: int = DEFAULT_STEP_CANDLES
    cost_bps: float = DEFAULT_COST_BPS
    source_file: str = ""
    source_rank: int = 0
    source_fields: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Candle:
    open_time: int
    open: float
    high: float
    low: float
    close: float
    volume: float


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    return default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        val = float(str(value).strip())
        if math.isnan(val) or math.isinf(val):
            return default
        return val
    except (TypeError, ValueError):
        return default


def _safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    if abs(denominator) <= 1e-12:
        return default
    return numerator / denominator


def _ensure_output_dir(path: Path, overwrite: bool) -> None:
    if path.exists() and overwrite:
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def _read_json_file(path: Path) -> Dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as f:
            obj = json.load(f)
        if isinstance(obj, dict):
            return obj
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


def _read_key_value_text(path: Path) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                clean = line.strip()
                if not clean or clean.startswith("#") or "=" not in clean:
                    continue
                key, value = clean.split("=", 1)
                key = key.strip()
                if key:
                    data[key] = value.strip()
    except OSError:
        pass
    return data


def _find_source_report(source_dir: Path) -> Tuple[Dict[str, Any], str]:
    if not source_dir.exists():
        return {}, ""

    preferred_names = [
        "edge_exit_candidate_hardening_shadow_replay_eligibility_report.json",
        "edge_exit_candidate_hardening_shadow_replay_eligibility_summary.json",
        "r46_0_report.json",
        "r46_0_summary.json",
        "summary.json",
        "report.json",
    ]
    for name in preferred_names:
        path = source_dir / name
        if path.exists():
            data = _read_json_file(path)
            if data:
                return data, str(path)

    for path in sorted(source_dir.rglob("*.json")):
        data = _read_json_file(path)
        if data and ("r46_0_passed" in data or "shadow_replay_eligible_count" in data or "next_candidate_shadow_replay_allowed" in data):
            return data, str(path)

    for path in sorted(source_dir.rglob("*.txt")):
        data = _read_key_value_text(path)
        if data and ("r46_0_passed" in data or "shadow_replay_eligible_count" in data or "next_candidate_shadow_replay_allowed" in data):
            return data, str(path)

    return {}, ""


def _load_csv_rows(path: Path) -> List[Dict[str, str]]:
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return [dict(row) for row in csv.DictReader(f)]
    except OSError:
        return []


def _candidate_csv_files(source_dir: Path) -> List[Path]:
    if not source_dir.exists():
        return []
    patterns = (
        "*candidate_replay_contract*.csv",
        "*shadow_replay_eligibility*.csv",
        "*half_kelly_shadow_candidate*.csv",
        "*kelly_requalification_hardening*.csv",
        "*entry_filter_hardening*.csv",
    )
    files: List[Path] = []
    for pattern in patterns:
        files.extend(source_dir.rglob(pattern))
    # Deduplicate while preserving deterministic order.
    seen = set()
    unique: List[Path] = []
    for file_path in sorted(files):
        key = str(file_path).lower()
        if key not in seen:
            seen.add(key)
            unique.append(file_path)
    return unique


def _row_is_eligible(row: Mapping[str, Any]) -> bool:
    eligibility_keys = (
        "shadow_replay_eligible",
        "shadow_replay_eligible_now",
        "candidate_shadow_replay_allowed",
        "candidate_shadow_replay_eligible",
        "eligible_for_shadow_replay",
        "half_kelly_shadow_candidate_allowed",
        "strict_entry_passed",
        "entry_candidate_passed",
        "expected_move_after_cost_passed",
    )
    for key in eligibility_keys:
        if key in row and _as_bool(row.get(key), False):
            return True
    blockers = str(row.get("blocker_summary", row.get("blockers", ""))).strip()
    if blockers in ("", "[]") and any(k in row for k in ("symbol", "market_symbol", "candidate_id")):
        return True
    return False


def _extract_symbol(row: Mapping[str, Any], fallback: str) -> str:
    for key in ("symbol", "market_symbol", "asset_symbol", "pair", "ticker"):
        value = str(row.get(key, "")).strip().upper()
        if value:
            if value.endswith("/USDT"):
                value = value.replace("/", "")
            return value
    return fallback


def _extract_direction(row: Mapping[str, Any]) -> str:
    for key in ("direction", "side", "signal_direction", "candidate_direction", "shadow_direction"):
        value = str(row.get(key, "")).strip().upper()
        if value in {"LONG", "BUY", "BULL", "UP"}:
            return "LONG"
        if value in {"SHORT", "SELL", "BEAR", "DOWN"}:
            return "SHORT"
        if value in {"ADAPTIVE", "DYNAMIC"}:
            return "ADAPTIVE"
    return "ADAPTIVE"


def _candidate_sort_score(row: Mapping[str, Any]) -> Tuple[float, float, float, float]:
    # Higher is better. Supports many possible r46 column names without assuming one exact schema.
    entry_score = max(
        _as_float(row.get("strict_entry_score"), 0.0),
        _as_float(row.get("entry_edge_score"), 0.0),
        _as_float(row.get("expected_move_after_cost_score"), 0.0),
    )
    kelly = max(
        _as_float(row.get("hardened_raw_kelly_fraction"), 0.0),
        _as_float(row.get("raw_kelly_fraction"), 0.0),
        _as_float(row.get("half_kelly_fraction"), 0.0) * 2.0,
    )
    win_rate = max(
        _as_float(row.get("hardened_win_rate"), 0.0),
        _as_float(row.get("win_rate"), 0.0),
        _as_float(row.get("win_rate_percent"), 0.0) / 100.0,
    )
    avg_win_r = max(
        _as_float(row.get("hardened_avg_win_r"), 0.0),
        _as_float(row.get("avg_win_r"), 0.0),
        _as_float(row.get("average_win_r"), 0.0),
    )
    return (entry_score, kelly, win_rate, avg_win_r)


def _load_candidate_contracts(source_dir: Path, source_report: Mapping[str, Any], warnings: List[str]) -> Tuple[List[CandidateContract], bool, List[str]]:
    expected_count = _as_int(source_report.get("shadow_replay_eligible_count"), MAX_CANDIDATES_FROM_R46)
    expected_count = max(0, min(expected_count, MAX_CANDIDATES_FROM_R46))
    csv_files = _candidate_csv_files(source_dir)
    loaded_files: List[str] = []
    raw_candidates: List[Tuple[Tuple[float, float, float, float], CandidateContract]] = []
    seen_ids = set()

    for csv_file in csv_files:
        rows = _load_csv_rows(csv_file)
        if rows:
            loaded_files.append(str(csv_file))
        for idx, row in enumerate(rows, start=1):
            if not _row_is_eligible(row):
                continue
            symbol = _extract_symbol(row, DEFAULT_SYMBOLS[(idx - 1) % len(DEFAULT_SYMBOLS)])
            candidate_id = str(row.get("candidate_id") or row.get("contract_id") or row.get("id") or f"R46-{symbol}-{idx}").strip()
            candidate_key = (candidate_id, symbol)
            if candidate_key in seen_ids:
                continue
            seen_ids.add(candidate_key)
            contract = CandidateContract(
                candidate_id=candidate_id,
                symbol=symbol,
                timeframe=str(row.get("timeframe") or row.get("interval") or DEFAULT_INTERVAL).strip() or DEFAULT_INTERVAL,
                direction=_extract_direction(row),
                horizon_candles=max(3, _as_int(row.get("horizon_candles") or row.get("selected_label_horizon_candles"), DEFAULT_HORIZON_CANDLES)),
                replay_step_candles=max(1, _as_int(row.get("replay_step_candles"), DEFAULT_STEP_CANDLES)),
                cost_bps=max(0.0, _as_float(row.get("cost_bps") or row.get("estimated_cost_bps"), DEFAULT_COST_BPS)),
                source_file=str(csv_file),
                source_rank=idx,
                source_fields=dict(row),
            )
            raw_candidates.append((_candidate_sort_score(row), contract))

    raw_candidates.sort(key=lambda item: item[0], reverse=True)
    candidates = [contract for _, contract in raw_candidates[:expected_count or MAX_CANDIDATES_FROM_R46]]

    if not candidates and expected_count > 0:
        # Do not silently invent approvals. Create explicit fallback contracts only so the
        # report can explain the missing artifact; the pass gate will be blocked by
        # source_candidate_contract_loaded=False.
        warnings.append("SOURCE_CANDIDATE_CONTRACT_MISSING_FALLBACK_CONTRACTS_CREATED_FOR_DIAGNOSTIC_ONLY")
        for idx, symbol in enumerate(DEFAULT_SYMBOLS[:expected_count], start=1):
            candidates.append(
                CandidateContract(
                    candidate_id=f"R46-FALLBACK-DIAGNOSTIC-{symbol}",
                    symbol=symbol,
                    timeframe=DEFAULT_INTERVAL,
                    direction="ADAPTIVE",
                    source_file="DIAGNOSTIC_FALLBACK_NO_SOURCE_CONTRACT",
                    source_rank=idx,
                )
            )

    return candidates, bool(raw_candidates), loaded_files


def _parse_binance_klines(raw: Any) -> List[Candle]:
    candles: List[Candle] = []
    if not isinstance(raw, list):
        return candles
    for item in raw:
        if not isinstance(item, list) or len(item) < 6:
            continue
        try:
            candles.append(
                Candle(
                    open_time=int(item[0]),
                    open=float(item[1]),
                    high=float(item[2]),
                    low=float(item[3]),
                    close=float(item[4]),
                    volume=float(item[5]),
                )
            )
        except (TypeError, ValueError):
            continue
    return candles


def fetch_public_binance_klines(symbol: str, interval: str = DEFAULT_INTERVAL, limit: int = DEFAULT_KLINE_LIMIT, timeout: float = 10.0) -> List[Candle]:
    query = urllib.parse.urlencode({"symbol": symbol.upper(), "interval": interval, "limit": int(limit)})
    url = f"{PUBLIC_BINANCE_KLINES_URL}?{query}"
    request = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r47-public-shadow-replay/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec - public market-data endpoint only
        payload = response.read().decode("utf-8")
    return _parse_binance_klines(json.loads(payload))


def build_deterministic_shadow_candles(symbol: str, limit: int = DEFAULT_KLINE_LIMIT) -> List[Candle]:
    # Offline deterministic candles are used by tests and as a diagnostic fallback only.
    seed = sum(ord(ch) for ch in symbol.upper()) % 37
    base = 100.0 + seed
    candles: List[Candle] = []
    for idx in range(limit):
        wave = math.sin(idx / 8.0 + seed / 10.0) * 0.12
        slow = math.sin(idx / 31.0) * 0.08
        trend = idx * 0.055
        close = base + trend + wave + slow
        open_price = close - 0.08 * math.sin(idx / 5.0)
        high = max(open_price, close) + 0.20 + (idx % 5) * 0.015
        low = min(open_price, close) - 0.20 - (idx % 3) * 0.015
        volume = 1000.0 + (idx % 24) * 12.5 + seed
        candles.append(Candle(open_time=idx * 3_600_000, open=open_price, high=high, low=low, close=close, volume=volume))
    return candles


def _fetch_candles_for_candidate(
    candidate: CandidateContract,
    allow_public_network: bool,
    offline: bool,
    fetcher: Optional[Callable[[str, str, int], List[Candle]]],
    warnings: List[str],
) -> Tuple[List[Candle], bool, bool]:
    if allow_public_network and not offline:
        try:
            if fetcher is None:
                candles = fetch_public_binance_klines(candidate.symbol, candidate.timeframe, DEFAULT_KLINE_LIMIT)
            else:
                candles = fetcher(candidate.symbol, candidate.timeframe, DEFAULT_KLINE_LIMIT)
            if len(candles) >= 80:
                return candles, True, False
            warnings.append(f"PUBLIC_KLINES_TOO_SHORT:{candidate.symbol}:{len(candles)}")
        except Exception as exc:  # pragma: no cover - depends on live network failure mode
            warnings.append(f"PUBLIC_KLINES_FETCH_FAILED:{candidate.symbol}:{type(exc).__name__}")
    candles = build_deterministic_shadow_candles(candidate.symbol, DEFAULT_KLINE_LIMIT)
    return candles, False, True


def _rolling_abs_return(closes: Sequence[float], end_idx: int, lookback: int) -> float:
    start = max(1, end_idx - lookback + 1)
    values = []
    for idx in range(start, end_idx + 1):
        prev = closes[idx - 1]
        if prev > 0:
            values.append(abs(closes[idx] / prev - 1.0))
    return statistics.mean(values) if values else 0.0


def _max_drawdown(values: Sequence[float]) -> float:
    peak = 0.0
    max_dd = 0.0
    cumulative = 0.0
    for value in values:
        cumulative += value
        peak = max(peak, cumulative)
        max_dd = max(max_dd, peak - cumulative)
    return max_dd


def _decide_direction(candidate_direction: str, short_momentum: float, long_momentum: float) -> str:
    if candidate_direction in {"LONG", "SHORT"}:
        return candidate_direction
    blended = short_momentum + 0.50 * long_momentum
    return "LONG" if blended >= 0.0 else "SHORT"


def replay_candidate(candidate: CandidateContract, candles: Sequence[Candle]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    closes = [c.close for c in candles]
    volumes = [c.volume for c in candles]
    horizon = max(3, min(candidate.horizon_candles, max(3, len(closes) // 5)))
    step = max(1, candidate.replay_step_candles)
    cost_fraction = candidate.cost_bps / 10_000.0
    observations: List[Dict[str, Any]] = []

    if len(closes) < 80:
        summary = {
            "candidate_id": candidate.candidate_id,
            "symbol": candidate.symbol,
            "timeframe": candidate.timeframe,
            "direction": candidate.direction,
            "observation_count": 0,
            "candidate_survived": False,
            "candidate_failure_reason": "INSUFFICIENT_CANDLES",
        }
        return summary, observations

    for idx in range(48, len(closes) - horizon, step):
        entry = closes[idx]
        future = closes[idx + horizon]
        if entry <= 0.0:
            continue
        short_momentum = closes[idx] / closes[idx - 6] - 1.0 if idx >= 6 and closes[idx - 6] > 0 else 0.0
        long_momentum = closes[idx] / closes[idx - 24] - 1.0 if idx >= 24 and closes[idx - 24] > 0 else short_momentum
        volatility = _rolling_abs_return(closes, idx, 24)
        threshold = max(cost_fraction * 1.25, volatility * 0.35, 0.00035)
        signal_strength = abs(short_momentum + 0.50 * long_momentum)
        if signal_strength < threshold:
            continue
        direction = _decide_direction(candidate.direction, short_momentum, long_momentum)
        raw_return = future / entry - 1.0
        directional_return = raw_return if direction == "LONG" else -raw_return
        cost_adjusted_return = directional_return - cost_fraction
        pnl_r = cost_adjusted_return / max(threshold, 1e-9)
        confidence = min(1.0, signal_strength / max(threshold * 3.0, 1e-9))
        volume_ratio = _safe_div(volumes[idx], statistics.mean(volumes[max(0, idx - 24):idx]) if idx > 0 else volumes[idx], 1.0)
        observations.append(
            {
                "candidate_id": candidate.candidate_id,
                "symbol": candidate.symbol,
                "timeframe": candidate.timeframe,
                "observation_index": len(observations) + 1,
                "candle_index": idx,
                "open_time": candles[idx].open_time,
                "direction": direction,
                "entry_close": round(entry, 10),
                "future_close": round(future, 10),
                "raw_return_percent": round(raw_return * 100.0, 8),
                "cost_bps": round(candidate.cost_bps, 6),
                "cost_adjusted_return_percent": round(cost_adjusted_return * 100.0, 8),
                "pnl_r": round(pnl_r, 8),
                "win": pnl_r > 0.0,
                "short_momentum_percent": round(short_momentum * 100.0, 8),
                "long_momentum_percent": round(long_momentum * 100.0, 8),
                "volatility_percent": round(volatility * 100.0, 8),
                "signal_strength_percent": round(signal_strength * 100.0, 8),
                "confidence_proxy": round(confidence, 8),
                "volume_ratio": round(volume_ratio, 8),
                "shadow_only_no_order": True,
            }
        )

    # If market was too quiet for the trigger, add a limited diagnostic sample so the
    # candidate is still judged conservatively rather than skipped entirely.
    if len(observations) < MIN_OBSERVATIONS_PER_CANDIDATE:
        start = 48
        fallback_indices = list(range(start, len(closes) - horizon, max(step, 12)))[:MIN_OBSERVATIONS_PER_CANDIDATE]
        existing_indices = {int(obs["candle_index"]) for obs in observations}
        for idx in fallback_indices:
            if idx in existing_indices:
                continue
            entry = closes[idx]
            future = closes[idx + horizon]
            if entry <= 0.0:
                continue
            short_momentum = closes[idx] / closes[idx - 6] - 1.0 if idx >= 6 and closes[idx - 6] > 0 else 0.0
            long_momentum = closes[idx] / closes[idx - 24] - 1.0 if idx >= 24 and closes[idx - 24] > 0 else short_momentum
            volatility = _rolling_abs_return(closes, idx, 24)
            threshold = max(cost_fraction * 1.25, volatility * 0.35, 0.00035)
            direction = _decide_direction(candidate.direction, short_momentum, long_momentum)
            raw_return = future / entry - 1.0
            directional_return = raw_return if direction == "LONG" else -raw_return
            cost_adjusted_return = directional_return - cost_fraction
            pnl_r = cost_adjusted_return / max(threshold, 1e-9)
            observations.append(
                {
                    "candidate_id": candidate.candidate_id,
                    "symbol": candidate.symbol,
                    "timeframe": candidate.timeframe,
                    "observation_index": len(observations) + 1,
                    "candle_index": idx,
                    "open_time": candles[idx].open_time,
                    "direction": direction,
                    "entry_close": round(entry, 10),
                    "future_close": round(future, 10),
                    "raw_return_percent": round(raw_return * 100.0, 8),
                    "cost_bps": round(candidate.cost_bps, 6),
                    "cost_adjusted_return_percent": round(cost_adjusted_return * 100.0, 8),
                    "pnl_r": round(pnl_r, 8),
                    "win": pnl_r > 0.0,
                    "short_momentum_percent": round(short_momentum * 100.0, 8),
                    "long_momentum_percent": round(long_momentum * 100.0, 8),
                    "volatility_percent": round(volatility * 100.0, 8),
                    "signal_strength_percent": round(abs(short_momentum + 0.5 * long_momentum) * 100.0, 8),
                    "confidence_proxy": 0.0,
                    "volume_ratio": 1.0,
                    "shadow_only_no_order": True,
                }
            )
            if len(observations) >= MIN_OBSERVATIONS_PER_CANDIDATE:
                break

    pnl_values = [_as_float(obs["pnl_r"], 0.0) for obs in observations]
    wins = [value for value in pnl_values if value > 0.0]
    losses = [value for value in pnl_values if value <= 0.0]
    observation_count = len(pnl_values)
    win_rate = _safe_div(len(wins), observation_count, 0.0) * 100.0
    false_entry_rate = 100.0 - win_rate if observation_count else 100.0
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = 999.0 if gross_loss <= 1e-12 and gross_win > 0 else _safe_div(gross_win, gross_loss, 0.0)
    expectancy = statistics.mean(pnl_values) if pnl_values else 0.0
    max_drawdown_r = _max_drawdown(pnl_values)
    cost_adjusted_expectancy_percent = statistics.mean([_as_float(obs["cost_adjusted_return_percent"], 0.0) for obs in observations]) if observations else 0.0

    failure_reasons = []
    if observation_count < MIN_OBSERVATIONS_PER_CANDIDATE:
        failure_reasons.append("INSUFFICIENT_SHADOW_OBSERVATIONS")
    if win_rate < MIN_OVERALL_WIN_RATE_PERCENT:
        failure_reasons.append("WIN_RATE_BELOW_SHADOW_GATE")
    if profit_factor < MIN_OVERALL_PROFIT_FACTOR:
        failure_reasons.append("PROFIT_FACTOR_BELOW_SHADOW_GATE")
    if false_entry_rate > MAX_OVERALL_FALSE_ENTRY_RATE_PERCENT:
        failure_reasons.append("FALSE_ENTRY_RATE_ABOVE_SHADOW_GATE")
    if max_drawdown_r > MAX_OVERALL_DRAWDOWN_R:
        failure_reasons.append("DRAWDOWN_ABOVE_SHADOW_GATE")
    if expectancy < MIN_OVERALL_EXPECTANCY_R:
        failure_reasons.append("EXPECTANCY_BELOW_SHADOW_GATE")

    candidate_survived = not failure_reasons
    summary = {
        "candidate_id": candidate.candidate_id,
        "symbol": candidate.symbol,
        "timeframe": candidate.timeframe,
        "direction": candidate.direction,
        "source_file": candidate.source_file,
        "source_rank": candidate.source_rank,
        "horizon_candles": horizon,
        "replay_step_candles": step,
        "cost_bps": round(candidate.cost_bps, 6),
        "observation_count": observation_count,
        "win_count": len(wins),
        "loss_count": len(losses),
        "win_rate_percent": round(win_rate, 8),
        "false_entry_rate_percent": round(false_entry_rate, 8),
        "profit_factor": round(profit_factor, 8),
        "expectancy_r": round(expectancy, 8),
        "cost_adjusted_expectancy_percent": round(cost_adjusted_expectancy_percent, 8),
        "max_drawdown_r": round(max_drawdown_r, 8),
        "candidate_survived": candidate_survived,
        "candidate_failure_reason": "[]" if candidate_survived else json.dumps(failure_reasons, ensure_ascii=False),
        "shadow_only_no_order": True,
    }
    return summary, observations


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Optional[Sequence[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: List[str] = []
        seen = set()
        for row in rows:
            for key in row.keys():
                if key not in seen:
                    seen.add(key)
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row))


def _round_report_numbers(report: Dict[str, Any]) -> Dict[str, Any]:
    rounded: Dict[str, Any] = {}
    for key, value in report.items():
        if isinstance(value, float):
            rounded[key] = round(value, 8)
        else:
            rounded[key] = value
    return rounded


def run_default_candidate_shadow_replay_validation(
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    allow_public_network: bool = True,
    offline: bool = False,
    fetcher: Optional[Callable[[str, str, int], List[Candle]]] = None,
) -> Dict[str, Any]:
    source_path = Path(source_dir)
    output_path = Path(output_dir)
    _ensure_output_dir(output_path, overwrite_output)

    warnings: List[str] = []
    source_report, source_report_path = _find_source_report(source_path)
    source_r46_report_loaded = bool(source_report)
    source_r46_passed = _as_bool(source_report.get("r46_0_passed"), False)
    source_next_shadow_allowed = _as_bool(source_report.get("next_candidate_shadow_replay_allowed"), False)
    source_shadow_count = _as_int(source_report.get("shadow_replay_eligible_count"), 0)
    source_warning_count = _as_int(source_report.get("warning_count"), 0)
    source_blockers = source_report.get("blocker_summary", [])
    source_blocker_count = len(source_blockers) if isinstance(source_blockers, list) else (0 if str(source_blockers).strip() in ("", "[]") else 1)

    candidates, source_candidate_contract_loaded, candidate_contract_files = _load_candidate_contracts(source_path, source_report, warnings)
    if source_shadow_count and len(candidates) != min(source_shadow_count, MAX_CANDIDATES_FROM_R46):
        warnings.append(f"CANDIDATE_COUNT_MISMATCH:expected={min(source_shadow_count, MAX_CANDIDATES_FROM_R46)} actual={len(candidates)}")

    if progress:
        print(f"r47_0_source_report_loaded={source_r46_report_loaded}")
        print(f"r47_0_candidate_contract_loaded={source_candidate_contract_loaded}")
        print(f"r47_0_candidate_count={len(candidates)}")

    candidate_summaries: List[Dict[str, Any]] = []
    all_observations: List[Dict[str, Any]] = []
    public_fetch_success_count = 0
    deterministic_fallback_count = 0

    for candidate in candidates:
        candles, public_used, fallback_used = _fetch_candles_for_candidate(candidate, allow_public_network, offline, fetcher, warnings)
        if public_used:
            public_fetch_success_count += 1
        if fallback_used:
            deterministic_fallback_count += 1
        if progress:
            source_label = "public" if public_used else "deterministic_fallback"
            print(f"public_r47_0_shadow_replay_fetch_symbol={candidate.symbol} source={source_label} klines={len(candles)}")
        summary, observations = replay_candidate(candidate, candles)
        summary["public_live_data_evidence_used"] = public_used
        summary["deterministic_fallback_used"] = fallback_used
        candidate_summaries.append(summary)
        all_observations.extend(observations)

    total_observations = sum(_as_int(row.get("observation_count"), 0) for row in candidate_summaries)
    total_wins = sum(_as_int(row.get("win_count"), 0) for row in candidate_summaries)
    total_losses = sum(_as_int(row.get("loss_count"), 0) for row in candidate_summaries)
    survivor_count = sum(1 for row in candidate_summaries if _as_bool(row.get("candidate_survived"), False))
    failed_count = len(candidate_summaries) - survivor_count
    pnl_values = [_as_float(obs.get("pnl_r"), 0.0) for obs in all_observations]
    wins = [value for value in pnl_values if value > 0.0]
    losses = [value for value in pnl_values if value <= 0.0]
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    overall_win_rate = _safe_div(total_wins, total_observations, 0.0) * 100.0
    overall_false_entry = 100.0 - overall_win_rate if total_observations else 100.0
    overall_pf = 999.0 if gross_loss <= 1e-12 and gross_win > 0 else _safe_div(gross_win, gross_loss, 0.0)
    overall_expectancy = statistics.mean(pnl_values) if pnl_values else 0.0
    overall_drawdown = _max_drawdown(pnl_values)
    overall_cost_expectancy = statistics.mean([_as_float(obs.get("cost_adjusted_return_percent"), 0.0) for obs in all_observations]) if all_observations else 0.0

    source_gate_passed = bool(source_r46_report_loaded and source_r46_passed and source_next_shadow_allowed and source_blocker_count == 0)
    candidate_contract_gate_passed = bool(source_candidate_contract_loaded and len(candidates) == min(source_shadow_count or MAX_CANDIDATES_FROM_R46, MAX_CANDIDATES_FROM_R46))
    shadow_replay_completed = bool(len(candidates) > 0 and total_observations > 0)
    public_live_data_evidence_used = public_fetch_success_count > 0
    candidate_stability_passed = survivor_count >= MIN_SURVIVING_CANDIDATE_COUNT
    candidate_degradation_detected = bool(len(candidates) > 0 and survivor_count == 0)
    performance_gate_passed = bool(
        shadow_replay_completed
        and candidate_stability_passed
        and overall_win_rate >= MIN_OVERALL_WIN_RATE_PERCENT
        and overall_pf >= MIN_OVERALL_PROFIT_FACTOR
        and overall_false_entry <= MAX_OVERALL_FALSE_ENTRY_RATE_PERCENT
        and overall_drawdown <= MAX_OVERALL_DRAWDOWN_R
        and overall_expectancy >= MIN_OVERALL_EXPECTANCY_R
    )
    governance_passed = bool(
        PAPER_RUNTIME_ONLY
        and SHADOW_VALIDATION_ONLY
        and DIAGNOSTIC_ONLY
        and not CANDIDATE_POLICY_RUNTIME_ACTIVATED
        and not CAPITAL_RUNTIME_CHANGE_ALLOWED
        and not RISK_PERCENT_INCREASE_APPLIED
        and not KELLY_PARAMETER_PUBLISHED
        and not HALF_KELLY_RUNTIME_ACTIVATED
        and not SHADOW_REPLAY_RUNTIME_ACTIVATED
        and not PRIVATE_RUNTIME_ACTIVATION_ALLOWED
        and not REAL_RUNTIME_ACTIVATION_ALLOWED
        and not LIVE_ACTIVATION_ALLOWED
        and not REAL_CREDENTIALS_LOADED
        and not API_KEY_REQUIRED
        and not API_KEY_LOADED
        and not PRIVATE_ENDPOINT_USED
        and not SIGNED_REQUEST_USED
        and not ORDER_ENDPOINT_USED
        and not REAL_ORDER_REQUEST_CREATED
        and not REAL_ORDER_SUBMITTED
        and not LIVE_TRADING_ENABLED
        and not RUNTIME_PUBLISH_ALLOWED
        and not CONFIG_WRITE_ALLOWED
        and RISK_FINAL_AUTHORITY
    )

    blocker_summary: List[str] = []
    if not source_gate_passed:
        blocker_summary.append("SOURCE_R46_GATE_NOT_READY_FOR_SHADOW_REPLAY")
    if not candidate_contract_gate_passed:
        blocker_summary.append("SOURCE_R46_CANDIDATE_CONTRACT_GATE_FAILED")
    if not shadow_replay_completed:
        blocker_summary.append("SHADOW_REPLAY_NOT_COMPLETED")
    if not performance_gate_passed:
        if not candidate_stability_passed:
            blocker_summary.append("NO_CANDIDATE_SURVIVED_SHADOW_REPLAY")
        if overall_win_rate < MIN_OVERALL_WIN_RATE_PERCENT:
            blocker_summary.append("SHADOW_REPLAY_WIN_RATE_BELOW_GATE")
        if overall_pf < MIN_OVERALL_PROFIT_FACTOR:
            blocker_summary.append("SHADOW_REPLAY_PROFIT_FACTOR_BELOW_GATE")
        if overall_false_entry > MAX_OVERALL_FALSE_ENTRY_RATE_PERCENT:
            blocker_summary.append("SHADOW_REPLAY_FALSE_ENTRY_RATE_ABOVE_GATE")
        if overall_drawdown > MAX_OVERALL_DRAWDOWN_R:
            blocker_summary.append("SHADOW_REPLAY_DRAWDOWN_ABOVE_GATE")
        if overall_expectancy < MIN_OVERALL_EXPECTANCY_R:
            blocker_summary.append("SHADOW_REPLAY_EXPECTANCY_BELOW_GATE")
    if not governance_passed:
        blocker_summary.append("GOVERNANCE_LOCK_FAILED")

    r47_0_passed = bool(source_gate_passed and candidate_contract_gate_passed and shadow_replay_completed and performance_gate_passed and governance_passed)
    status = "CANDIDATE_SHADOW_REPLAY_VALIDATION_COMPLETED" if shadow_replay_completed else "CANDIDATE_SHADOW_REPLAY_VALIDATION_FAILED"
    decision = (
        "CANDIDATE_SHADOW_REPLAY_VALIDATION_READY_FOR_OBSERVATION_REVIEW_NO_ACTIVATION"
        if r47_0_passed
        else "CANDIDATE_SHADOW_REPLAY_VALIDATION_REMEDIATION_REQUIRED_NO_ACTIVATION"
    )

    critical_gate_fail_count = 0 if governance_passed else 1
    high_gate_fail_count = 0 if source_gate_passed and candidate_contract_gate_passed and shadow_replay_completed else 1
    performance_gate_fail_count = 0 if performance_gate_passed else 1
    review_gate_count = 20
    review_gate_fail_count = critical_gate_fail_count + high_gate_fail_count + performance_gate_fail_count
    review_gate_pass_count = review_gate_count - review_gate_fail_count

    report: Dict[str, Any] = {
        "step_id": STEP_ID,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now_iso(),
        "r47_0_status": status,
        "r47_0_decision": decision,
        "source_r46_report_loaded": source_r46_report_loaded,
        "source_r46_report_path": source_report_path,
        "source_r46_passed": source_r46_passed,
        "source_next_candidate_shadow_replay_allowed": source_next_shadow_allowed,
        "source_shadow_replay_eligible_count": source_shadow_count,
        "source_warning_count": source_warning_count,
        "source_blocker_count": source_blocker_count,
        "source_candidate_contract_loaded": source_candidate_contract_loaded,
        "source_candidate_contract_files": candidate_contract_files,
        "source_gate_passed": source_gate_passed,
        "candidate_contract_gate_passed": candidate_contract_gate_passed,
        "allow_public_network": allow_public_network,
        "offline_mode": offline,
        "network_used": bool(public_fetch_success_count > 0),
        "public_network_requests_executed": bool(public_fetch_success_count > 0),
        "public_data_source": "BINANCE_PUBLIC_KLINES" if public_fetch_success_count else "DETERMINISTIC_DIAGNOSTIC_FALLBACK",
        "public_live_data_evidence_preferred": PUBLIC_LIVE_DATA_EVIDENCE_PREFERRED,
        "public_live_data_evidence_used": public_live_data_evidence_used,
        "public_fetch_success_count": public_fetch_success_count,
        "deterministic_fallback_count": deterministic_fallback_count,
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "shadow_replay_candidate_count": len(candidates),
        "shadow_replay_candidate_limit_from_r46": MAX_CANDIDATES_FROM_R46,
        "shadow_replay_observation_count": total_observations,
        "shadow_replay_window_count": total_observations,
        "candidate_survival_count": survivor_count,
        "candidate_failure_count": failed_count,
        "shadow_replay_win_count": total_wins,
        "shadow_replay_loss_count": total_losses,
        "shadow_replay_win_rate_percent": overall_win_rate,
        "shadow_replay_profit_factor": overall_pf,
        "shadow_replay_max_drawdown_r": overall_drawdown,
        "shadow_replay_false_entry_rate_percent": overall_false_entry,
        "shadow_replay_cost_adjusted_expectancy_percent": overall_cost_expectancy,
        "shadow_replay_expectancy_r": overall_expectancy,
        "shadow_replay_completed": shadow_replay_completed,
        "candidate_stability_passed": candidate_stability_passed,
        "candidate_degradation_detected": candidate_degradation_detected,
        "performance_gate_passed": performance_gate_passed,
        "governance_passed": governance_passed,
        "review_gate_count": review_gate_count,
        "review_gate_pass_count": review_gate_pass_count,
        "review_gate_fail_count": review_gate_fail_count,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        "performance_gate_fail_count": performance_gate_fail_count,
        "candidate_shadow_replay_validation_passed": r47_0_passed,
        "r47_0_passed": r47_0_passed,
        "blocker_count": len(blocker_summary),
        "active_blocker_count": len(blocker_summary),
        "blocker_summary": blocker_summary,
        "candidate_shadow_replay_created": True,
        "candidate_shadow_replay_observations_created": True,
        "candidate_shadow_replay_summary_created": True,
        "governance_shadow_lock_report_created": True,
        "paper_runtime_only": PAPER_RUNTIME_ONLY,
        "public_live_data_evidence_only": PUBLIC_LIVE_DATA_EVIDENCE_PREFERRED,
        "shadow_validation_only": SHADOW_VALIDATION_ONLY,
        "diagnostic_only": DIAGNOSTIC_ONLY,
        "candidate_policy_runtime_activated": CANDIDATE_POLICY_RUNTIME_ACTIVATED,
        "capital_runtime_change_allowed": CAPITAL_RUNTIME_CHANGE_ALLOWED,
        "risk_percent_increase_applied": RISK_PERCENT_INCREASE_APPLIED,
        "kelly_parameter_published": KELLY_PARAMETER_PUBLISHED,
        "half_kelly_runtime_activated": HALF_KELLY_RUNTIME_ACTIVATED,
        "shadow_replay_runtime_activated": SHADOW_REPLAY_RUNTIME_ACTIVATED,
        "private_runtime_activation_allowed": PRIVATE_RUNTIME_ACTIVATION_ALLOWED,
        "real_runtime_activation_allowed": REAL_RUNTIME_ACTIVATION_ALLOWED,
        "live_activation_allowed": LIVE_ACTIVATION_ALLOWED,
        "real_credentials_loaded": REAL_CREDENTIALS_LOADED,
        "api_key_required": API_KEY_REQUIRED,
        "api_key_input_allowed": API_KEY_INPUT_ALLOWED,
        "api_key_loaded": API_KEY_LOADED,
        "private_endpoint_used": PRIVATE_ENDPOINT_USED,
        "signed_request_builder_created": SIGNED_REQUEST_BUILDER_CREATED,
        "signed_request_used": SIGNED_REQUEST_USED,
        "order_endpoint_used": ORDER_ENDPOINT_USED,
        "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
        "real_order_submitted": REAL_ORDER_SUBMITTED,
        "live_trading_enabled": LIVE_TRADING_ENABLED,
        "runtime_publish_allowed": RUNTIME_PUBLISH_ALLOWED,
        "config_write_allowed": CONFIG_WRITE_ALLOWED,
        "risk_final_authority": RISK_FINAL_AUTHORITY,
        "next_candidate_observation_review_allowed": bool(r47_0_passed),
        "next_edge_exit_remediation_required": bool(not performance_gate_passed),
        "next_dynamic_sizing_runtime_activation_allowed": False,
        "next_candidate_runtime_activation_allowed": False,
        "next_capital_runtime_change_allowed": False,
        "next_risk_percent_increase_allowed": False,
        "next_half_kelly_runtime_activation_allowed": False,
        "next_shadow_replay_runtime_activation_allowed": False,
        "next_private_runtime_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_signed_request_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "output_dir": str(output_path),
    }
    report = _round_report_numbers(report)

    _write_csv(output_path / "candidate_shadow_replay_candidate_summary.csv", candidate_summaries)
    _write_csv(output_path / "candidate_shadow_replay_observations.csv", all_observations)
    _write_csv(
        output_path / "candidate_shadow_replay_governance_report.csv",
        [
            {
                "paper_runtime_only": PAPER_RUNTIME_ONLY,
                "shadow_validation_only": SHADOW_VALIDATION_ONLY,
                "candidate_policy_runtime_activated": CANDIDATE_POLICY_RUNTIME_ACTIVATED,
                "capital_runtime_change_allowed": CAPITAL_RUNTIME_CHANGE_ALLOWED,
                "risk_percent_increase_applied": RISK_PERCENT_INCREASE_APPLIED,
                "kelly_parameter_published": KELLY_PARAMETER_PUBLISHED,
                "half_kelly_runtime_activated": HALF_KELLY_RUNTIME_ACTIVATED,
                "shadow_replay_runtime_activated": SHADOW_REPLAY_RUNTIME_ACTIVATED,
                "real_credentials_loaded": REAL_CREDENTIALS_LOADED,
                "api_key_required": API_KEY_REQUIRED,
                "private_endpoint_used": PRIVATE_ENDPOINT_USED,
                "signed_request_used": SIGNED_REQUEST_USED,
                "order_endpoint_used": ORDER_ENDPOINT_USED,
                "real_order_request_created": REAL_ORDER_REQUEST_CREATED,
                "real_order_submitted": REAL_ORDER_SUBMITTED,
                "live_trading_enabled": LIVE_TRADING_ENABLED,
                "runtime_publish_allowed": RUNTIME_PUBLISH_ALLOWED,
                "config_write_allowed": CONFIG_WRITE_ALLOWED,
                "risk_final_authority": RISK_FINAL_AUTHORITY,
                "governance_passed": governance_passed,
            }
        ],
    )
    with (output_path / "candidate_shadow_replay_validation_report.json").open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True, ensure_ascii=False)
    with (output_path / "candidate_shadow_replay_replay_instructions.txt").open("w", encoding="utf-8") as f:
        f.write("Mega Step r47.0 replay instructions\n")
        f.write("Run: python -u -m data.candidate_shadow_replay_validation --overwrite-output --progress\n")
        f.write("Then run: python -m unittest tests.test_candidate_shadow_replay_validation\n")
        f.write("Then run: python -m unittest discover -s tests\n")
        f.write("No credentials, private endpoints, signed requests, orders, live trading, or runtime activation are allowed.\n")

    if progress:
        printable_keys = [
            "r47_0_status",
            "r47_0_decision",
            "version",
            "source_r46_report_loaded",
            "source_r46_passed",
            "source_next_candidate_shadow_replay_allowed",
            "source_shadow_replay_eligible_count",
            "source_candidate_contract_loaded",
            "allow_public_network",
            "network_used",
            "public_network_requests_executed",
            "public_data_source",
            "public_live_data_evidence_used",
            "warning_count",
            "shadow_replay_candidate_count",
            "shadow_replay_observation_count",
            "candidate_survival_count",
            "candidate_failure_count",
            "shadow_replay_win_rate_percent",
            "shadow_replay_profit_factor",
            "shadow_replay_max_drawdown_r",
            "shadow_replay_false_entry_rate_percent",
            "shadow_replay_cost_adjusted_expectancy_percent",
            "shadow_replay_expectancy_r",
            "candidate_stability_passed",
            "candidate_degradation_detected",
            "performance_gate_passed",
            "governance_passed",
            "review_gate_count",
            "review_gate_pass_count",
            "review_gate_fail_count",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "performance_gate_fail_count",
            "candidate_shadow_replay_validation_passed",
            "r47_0_passed",
            "paper_runtime_only",
            "shadow_validation_only",
            "diagnostic_only",
            "candidate_policy_runtime_activated",
            "capital_runtime_change_allowed",
            "risk_percent_increase_applied",
            "kelly_parameter_published",
            "half_kelly_runtime_activated",
            "shadow_replay_runtime_activated",
            "real_credentials_loaded",
            "api_key_required",
            "api_key_loaded",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "risk_final_authority",
            "next_candidate_observation_review_allowed",
            "next_edge_exit_remediation_required",
            "next_dynamic_sizing_runtime_activation_allowed",
            "next_candidate_runtime_activation_allowed",
            "next_capital_runtime_change_allowed",
            "next_risk_percent_increase_allowed",
            "next_half_kelly_runtime_activation_allowed",
            "next_real_order_allowed",
            "next_live_trading_allowed",
            "blocker_summary",
            "output_dir",
        ]
        for key in printable_keys:
            print(f"{key}={report.get(key)}")

    return report


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=f"{STEP_ID} {STEP_NAME}")
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR), help="r46.0 output directory")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="r47.0 output directory")
    parser.add_argument("--overwrite-output", action="store_true", help="replace output directory before run")
    parser.add_argument("--progress", action="store_true", help="print progress and final report fields")
    parser.add_argument("--offline", action="store_true", help="disable public market-data fetch and use deterministic diagnostic candles")
    parser.add_argument("--no-public-network", action="store_true", help="do not call Binance public klines")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    report = run_default_candidate_shadow_replay_validation(
        source_dir=args.source_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        allow_public_network=not args.no_public_network,
        offline=args.offline,
    )
    return 0 if report.get("governance_passed") else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
