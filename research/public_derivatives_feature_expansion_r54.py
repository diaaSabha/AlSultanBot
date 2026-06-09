
"""
AlSultanBot r54.0 - Public Derivatives Feature Expansion.

Purpose:
    Extend the r53.0 label-first 1h public-kline dataset with public Binance
    USD-M derivatives context: funding rate, open interest, global long/short
    account ratio, and taker long/short ratio. This is a dataset-expansion step
    only. It does not choose a strategy, run OOS validation, publish runtime
    parameters, start paper trading, or create any order route.

Scope:
    - Reads r53.0 feature/label dataset as the OHLCV baseline.
    - Fetches Binance public futures endpoints only, no API key.
    - Aligns derivatives features causally to 1h feature rows.
    - Preserves r53.0 triple-barrier labels without relabeling or tuning.
    - No information bars, no r50/r51 signal path, no activation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import bisect
import csv
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "0.45.7.54-r54.0"
STEP_NAME = "Public Derivatives Feature Expansion / 1h Label-First Dataset / No Activation"

R53_OUTPUT_DIR = Path("memory/label_first_signal_quality_rebuild_r53_0")
R53_REPORT_PATH = R53_OUTPUT_DIR / "r53_0_label_first_signal_quality_rebuild_report.json"
R53_FEATURE_DATASET_PATH = R53_OUTPUT_DIR / "r53_0_label_first_feature_dataset.csv"
DEFAULT_OUTPUT_DIR = Path("memory/public_derivatives_feature_expansion_r54_0")

DEFAULT_SYMBOLS: Tuple[str, ...] = (
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT",
)
DEFAULT_INTERVAL = "1h"
FAPI_PUBLIC_BASE_URLS: Tuple[str, ...] = ("https://fapi.binance.com",)
FUNDING_RATE_PATH = "/fapi/v1/fundingRate"
OPEN_INTEREST_HIST_PATH = "/futures/data/openInterestHist"
GLOBAL_LONG_SHORT_RATIO_PATH = "/futures/data/globalLongShortAccountRatio"
TAKER_LONG_SHORT_RATIO_PATH = "/futures/data/takerlongshortRatio"
PERIOD = "1h"
REQUEST_TIMEOUT_SECONDS = 20
DERIVATIVE_LIMIT_PER_REQUEST = 500
FUNDING_LIMIT_PER_REQUEST = 1000
ONE_HOUR_MS = 60 * 60 * 1000
ONE_DAY_MS = 24 * ONE_HOUR_MS
FUNDING_EXTREME_ABS_RATE = 0.001  # 0.10%
LS_CROWDED_LONG = 1.8
LS_CROWDED_SHORT = 0.7
TAKER_AGGRESSIVE_BUY = 0.60
TAKER_AGGRESSIVE_SELL = 0.40
ZSCORE_WINDOW = 30
MIN_SOURCE_FEATURE_ROWS = 50_000
MIN_USABLE_SYMBOLS = 9
MIN_DERIVATIVE_COVERAGE_SHARE = 0.70
MIN_ALL_DERIVATIVE_COVERAGE_SHARE = 0.50
MAX_PUBLIC_FETCH_FAILURES_ALLOWED = 0

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "public_data_only": True,
    "binance_public_futures_endpoints_only": True,
    "requested_interval": DEFAULT_INTERVAL,
    "label_first_dataset_extension_only": True,
    "ohlcv_source": "r53.0_label_first_dataset",
    "funding_rate_feature_created": True,
    "open_interest_feature_created": True,
    "long_short_ratio_feature_created": True,
    "taker_buy_ratio_feature_created": True,
    "triple_barrier_labels_preserved": True,
    "strategy_selected": False,
    "signal_candidate_selected": False,
    "walk_forward_validation_used": False,
    "oos_validation_used": False,
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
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
    "runtime_parameters_published": False,
    "sizing_modified": False,
    "xgb_retrained": False,
    "parameter_tuning_on_oos": False,
}


@dataclass(frozen=True)
class DerivativePoint:
    symbol: str
    endpoint: str
    timestamp_ms: int
    value_a: float
    value_b: float = 0.0
    value_c: float = 0.0


@dataclass(frozen=True)
class DerivativeFetchManifestRow:
    symbol: str
    endpoint: str
    requested_start_time_utc: str
    requested_end_time_utc: str
    row_count: int
    request_count: int
    successful_public_response_count: int
    fetch_failure_count: int
    usable: bool
    reason: str


@dataclass(frozen=True)
class DerivativeCoverageRow:
    symbol: str
    source_rows: int
    funding_rows_covered: int
    oi_rows_covered: int
    ls_rows_covered: int
    taker_rows_covered: int
    all_derivative_rows_covered: int
    funding_coverage_share: float
    oi_coverage_share: float
    ls_coverage_share: float
    taker_coverage_share: float
    all_derivative_coverage_share: float
    median_funding_rate_8h: float
    median_oi_usd: float
    median_ls_ratio: float
    median_taker_buy_ratio: float


@dataclass(frozen=True)
class R54Report:
    r54_0_status: str
    r54_0_decision: str
    version: str
    step_name: str
    source_r53_0_report_loaded: bool
    source_r53_0_dataset_contract_passed: bool
    source_r53_0_feature_dataset_loaded: bool
    source_feature_row_count: int
    augmented_feature_row_count: int
    requested_interval: str
    usable_symbol_count: int
    public_derivatives_endpoints_used: bool
    binance_futures_public_data_used: bool
    funding_rate_endpoint_used: bool
    open_interest_endpoint_used: bool
    global_long_short_endpoint_used: bool
    taker_long_short_endpoint_used: bool
    public_network_request_count: int
    successful_public_response_count: int
    fetch_failure_count: int
    funding_rate_feature_created: bool
    open_interest_feature_created: bool
    long_short_ratio_feature_created: bool
    taker_buy_ratio_feature_created: bool
    funding_coverage_share: float
    oi_coverage_share: float
    ls_coverage_share: float
    taker_coverage_share: float
    all_derivative_coverage_share: float
    derivative_coverage_contract_passed: bool
    label_first_dataset_extension_created: bool
    triple_barrier_labels_preserved: bool
    ohlcv_features_preserved: bool
    strategy_selected: bool
    signal_candidate_selected: bool
    walk_forward_validation_used: bool
    oos_validation_used: bool
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
    dataset_contract_passed: bool
    next_step_allowed: str
    paper_start_allowed: bool
    edge_evidence_approved_for_activation: bool
    runtime_parameters_published: bool
    real_order_created: bool
    blocker_summary: List[str]
    warning_summary: List[str]
    output_dir: str
    report_path: str
    augmented_dataset_path: str
    derivative_fetch_manifest_path: str
    derivative_coverage_path: str
    feature_dictionary_path: str
    public_data_only: bool
    binance_public_futures_endpoints_only: bool
    real_credentials_loaded: bool
    api_key_required: bool
    api_key_used: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_order_created: bool
    paper_trading_started: bool
    live_trading: bool
    sizing_modified: bool
    xgb_retrained: bool
    parameter_tuning_on_oos: bool


def _round(value: float, digits: int = 8) -> float:
    try:
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return 0.0
        return round(value, digits)
    except Exception:
        return 0.0


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return default
        return number
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value in (None, ""):
            return default
        return int(float(value))
    except Exception:
        return default


def _safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    return numerator / denominator if denominator not in (0, 0.0) else default


def _median(values: Sequence[float]) -> float:
    clean = sorted(float(v) for v in values if not math.isnan(float(v)) and not math.isinf(float(v)))
    if not clean:
        return 0.0
    mid = len(clean) // 2
    if len(clean) % 2:
        return clean[mid]
    return (clean[mid - 1] + clean[mid]) / 2.0


def _stdev(values: Sequence[float]) -> float:
    clean = [float(v) for v in values if not math.isnan(float(v)) and not math.isinf(float(v))]
    if len(clean) < 2:
        return 0.0
    mean = sum(clean) / len(clean)
    return math.sqrt(sum((v - mean) ** 2 for v in clean) / (len(clean) - 1))


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).isoformat() if ms else ""


def _hour_bucket(timestamp_ms: int) -> int:
    if timestamp_ms <= 0:
        return 0
    return int(timestamp_ms) - (int(timestamp_ms) % ONE_HOUR_MS)


def _validate_symbol(symbol: str) -> str:
    cleaned = symbol.strip().upper()
    if not cleaned or not cleaned.endswith("USDT") or not cleaned.replace("USDT", "").isalnum():
        raise ValueError(f"Invalid Binance public derivatives symbol: {symbol!r}")
    return cleaned


def _validate_public_base_url(base_url: str) -> str:
    cleaned = base_url.rstrip("/")
    allowed = tuple(url.rstrip("/") for url in FAPI_PUBLIC_BASE_URLS)
    if cleaned not in allowed:
        raise ValueError("Only approved Binance public futures market-data URLs are allowed")
    return cleaned


def _public_get_json(path: str, params: Dict[str, Any], base_urls: Sequence[str] = FAPI_PUBLIC_BASE_URLS, timeout_seconds: int = REQUEST_TIMEOUT_SECONDS) -> Any:
    if path not in {FUNDING_RATE_PATH, OPEN_INTEREST_HIST_PATH, GLOBAL_LONG_SHORT_RATIO_PATH, TAKER_LONG_SHORT_RATIO_PATH}:
        raise ValueError("r54.0 only allows approved Binance public futures data endpoints")
    encoded = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    last_error: Optional[BaseException] = None
    for raw_base_url in base_urls:
        base_url = _validate_public_base_url(raw_base_url)
        url = f"{base_url}{path}?{encoded}"
        request = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r54.0-public-derivatives-feature-builder"})
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            continue
    raise RuntimeError(f"PUBLIC_BINANCE_FUTURES_FETCH_FAILED:{path}:{params.get('symbol')}:{last_error}")


def _parse_funding(symbol: str, payload: Any) -> List[DerivativePoint]:
    points: List[DerivativePoint] = []
    if not isinstance(payload, list):
        return points
    for row in payload:
        if not isinstance(row, dict):
            continue
        timestamp = _safe_int(row.get("fundingTime"), 0)
        rate = _safe_float(row.get("fundingRate"), 0.0)
        if timestamp > 0:
            points.append(DerivativePoint(symbol=symbol, endpoint="fundingRate", timestamp_ms=timestamp, value_a=rate))
    return points


def _parse_oi(symbol: str, payload: Any) -> List[DerivativePoint]:
    points: List[DerivativePoint] = []
    if not isinstance(payload, list):
        return points
    for row in payload:
        if not isinstance(row, dict):
            continue
        timestamp = _safe_int(row.get("timestamp"), 0)
        oi_contracts = _safe_float(row.get("sumOpenInterest"), 0.0)
        oi_usd = _safe_float(row.get("sumOpenInterestValue"), 0.0)
        if timestamp > 0:
            points.append(DerivativePoint(symbol=symbol, endpoint="openInterestHist", timestamp_ms=timestamp, value_a=oi_usd, value_b=oi_contracts))
    return points


def _parse_ls(symbol: str, payload: Any) -> List[DerivativePoint]:
    points: List[DerivativePoint] = []
    if not isinstance(payload, list):
        return points
    for row in payload:
        if not isinstance(row, dict):
            continue
        timestamp = _safe_int(row.get("timestamp"), 0)
        ratio = _safe_float(row.get("longShortRatio"), 0.0)
        long_account = _safe_float(row.get("longAccount"), 0.0)
        short_account = _safe_float(row.get("shortAccount"), 0.0)
        if timestamp > 0:
            points.append(DerivativePoint(symbol=symbol, endpoint="globalLongShortAccountRatio", timestamp_ms=timestamp, value_a=ratio, value_b=long_account, value_c=short_account))
    return points


def _parse_taker(symbol: str, payload: Any) -> List[DerivativePoint]:
    points: List[DerivativePoint] = []
    if not isinstance(payload, list):
        return points
    for row in payload:
        if not isinstance(row, dict):
            continue
        timestamp = _safe_int(row.get("timestamp"), 0)
        buy_sell_ratio = _safe_float(row.get("buySellRatio"), 0.0)
        buy_vol = _safe_float(row.get("buyVol"), 0.0)
        sell_vol = _safe_float(row.get("sellVol"), 0.0)
        if timestamp > 0:
            if buy_vol > 0 or sell_vol > 0:
                buy_ratio = _safe_div(buy_vol, buy_vol + sell_vol, 0.5)
            elif buy_sell_ratio > 0:
                buy_ratio = _safe_div(buy_sell_ratio, 1.0 + buy_sell_ratio, 0.5)
            else:
                buy_ratio = 0.5
            points.append(DerivativePoint(symbol=symbol, endpoint="takerlongshortRatio", timestamp_ms=timestamp, value_a=buy_ratio, value_b=buy_sell_ratio))
    return points


def fetch_periodic_derivative_points(
    symbol: str,
    path: str,
    start_time_ms: int,
    end_time_ms: int,
    progress: bool = False,
    sleep_seconds: float = 0.02,
    base_urls: Sequence[str] = FAPI_PUBLIC_BASE_URLS,
) -> Tuple[List[DerivativePoint], DerivativeFetchManifestRow]:
    symbol = _validate_symbol(symbol)
    parser = {
        FUNDING_RATE_PATH: _parse_funding,
        OPEN_INTEREST_HIST_PATH: _parse_oi,
        GLOBAL_LONG_SHORT_RATIO_PATH: _parse_ls,
        TAKER_LONG_SHORT_RATIO_PATH: _parse_taker,
    }[path]
    endpoint_name = path.rsplit("/", 1)[-1]
    limit = FUNDING_LIMIT_PER_REQUEST if path == FUNDING_RATE_PATH else DERIVATIVE_LIMIT_PER_REQUEST
    cursor = int(start_time_ms)
    latest_allowed = int(end_time_ms)
    points_by_time: Dict[int, DerivativePoint] = {}
    request_count = 0
    success_count = 0
    failure_count = 0
    reason = "OK"
    while cursor <= latest_allowed:
        params: Dict[str, Any] = {"symbol": symbol, "startTime": cursor, "endTime": latest_allowed, "limit": limit}
        if path != FUNDING_RATE_PATH:
            params["period"] = PERIOD
        try:
            payload = _public_get_json(path=path, params=params, base_urls=base_urls)
            request_count += 1
            success_count += 1
            page_points = parser(symbol, payload)
            if not page_points:
                if not points_by_time:
                    reason = "EMPTY_PUBLIC_DERIVATIVE_PAGE"
                break
            for point in page_points:
                points_by_time[point.timestamp_ms] = point
            max_time = max(p.timestamp_ms for p in page_points)
            next_cursor = max_time + 1
            if next_cursor <= cursor:
                reason = "PAGINATION_STALLED"
                break
            cursor = next_cursor
            if progress:
                print(f"r54_0_progress=fetched_derivatives:{symbol}:{endpoint_name}:{len(points_by_time)}:{reason}")
            if len(page_points) < limit:
                break
            if sleep_seconds > 0:
                time.sleep(sleep_seconds)
        except Exception:
            request_count += 1
            failure_count += 1
            reason = "PUBLIC_DERIVATIVE_FETCH_FAILURE"
            break
    points = sorted(points_by_time.values(), key=lambda p: p.timestamp_ms)
    usable = bool(points) and failure_count == 0
    manifest = DerivativeFetchManifestRow(
        symbol=symbol,
        endpoint=endpoint_name,
        requested_start_time_utc=_iso(start_time_ms),
        requested_end_time_utc=_iso(end_time_ms),
        row_count=len(points),
        request_count=request_count,
        successful_public_response_count=success_count,
        fetch_failure_count=failure_count,
        usable=usable,
        reason=reason,
    )
    return points, manifest


def _read_json(path: str | Path) -> Dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _read_csv_dicts(path: str | Path) -> List[Dict[str, str]]:
    with Path(path).open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_csv(path: str | Path, rows: Sequence[Any], fieldnames: Optional[List[str]] = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        if fieldnames is None:
            fieldnames = []
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
        return
    dict_rows: List[Dict[str, Any]] = []
    for row in rows:
        dict_rows.append(asdict(row) if hasattr(row, "__dataclass_fields__") else dict(row))
    if fieldnames is None:
        keys: List[str] = []
        for row in dict_rows:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(dict_rows)


def _write_json(path: str | Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    serializable = asdict(payload) if hasattr(payload, "__dataclass_fields__") else payload
    with path.open("w", encoding="utf-8") as fh:
        json.dump(serializable, fh, indent=2, sort_keys=True)


def _group_by_symbol(rows: Sequence[Dict[str, str]]) -> Dict[str, List[Dict[str, str]]]:
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for row in rows:
        symbol = str(row.get("symbol", "")).upper()
        if not symbol:
            continue
        grouped.setdefault(symbol, []).append(row)
    for symbol in grouped:
        grouped[symbol].sort(key=lambda r: _safe_int(r.get("open_time_ms"), 0))
    return grouped


def _points_map(points: Sequence[DerivativePoint]) -> Dict[int, DerivativePoint]:
    return {_hour_bucket(p.timestamp_ms): p for p in points}


def _funding_time_series(points: Sequence[DerivativePoint]) -> Tuple[List[int], List[DerivativePoint]]:
    ordered = sorted(points, key=lambda p: p.timestamp_ms)
    return [p.timestamp_ms for p in ordered], ordered


def _latest_funding_at(times: Sequence[int], points: Sequence[DerivativePoint], timestamp_ms: int) -> Tuple[float, bool]:
    if not times:
        return 0.0, False
    idx = bisect.bisect_right(times, timestamp_ms) - 1
    if idx < 0:
        return 0.0, False
    return float(points[idx].value_a), True


def _rolling_zscores(values: Sequence[float], window: int = ZSCORE_WINDOW) -> List[float]:
    zscores: List[float] = []
    history: List[float] = []
    for value in values:
        if len(history) >= 3:
            recent = history[-window:]
            mean = sum(recent) / len(recent)
            sd = _stdev(recent)
            zscores.append(_round((value - mean) / sd, 8) if sd > 0 else 0.0)
        else:
            zscores.append(0.0)
        history.append(float(value))
    return zscores


def _funding_flag(rate: float) -> str:
    if rate >= FUNDING_EXTREME_ABS_RATE:
        return "CROWDED_LONG"
    if rate <= -FUNDING_EXTREME_ABS_RATE:
        return "CROWDED_SHORT"
    return "NEUTRAL"


def _oi_price_divergence(close: float, prev_close: float, oi_usd: float, prev_oi_usd: float) -> str:
    price_change = _safe_div(close - prev_close, prev_close, 0.0)
    oi_change = _safe_div(oi_usd - prev_oi_usd, prev_oi_usd, 0.0)
    if price_change > 0 and oi_change > 0:
        return "PRICE_UP_OI_UP"
    if price_change > 0 and oi_change < 0:
        return "PRICE_UP_OI_DOWN"
    if price_change < 0 and oi_change > 0:
        return "PRICE_DOWN_OI_UP"
    if price_change < 0 and oi_change < 0:
        return "PRICE_DOWN_OI_DOWN"
    return "FLAT_OR_MIXED"


def _augment_symbol_rows(
    symbol_rows: Sequence[Dict[str, str]],
    funding_points: Sequence[DerivativePoint],
    oi_points: Sequence[DerivativePoint],
    ls_points: Sequence[DerivativePoint],
    taker_points: Sequence[DerivativePoint],
) -> Tuple[List[Dict[str, Any]], DerivativeCoverageRow]:
    funding_times, funding_ordered = _funding_time_series(funding_points)
    oi_map = _points_map(oi_points)
    ls_map = _points_map(ls_points)
    taker_map = _points_map(taker_points)
    augmented: List[Dict[str, Any]] = []
    funding_rates: List[float] = []
    oi_values: List[float] = []
    prev_close = 0.0
    prev_oi_usd = 0.0
    counts = {"funding": 0, "oi": 0, "ls": 0, "taker": 0, "all": 0}
    for row in symbol_rows:
        out: Dict[str, Any] = dict(row)
        open_time_ms = _safe_int(row.get("open_time_ms"), 0)
        hour_key = _hour_bucket(open_time_ms)
        close = _safe_float(row.get("close"), 0.0)
        funding_rate, funding_ok = _latest_funding_at(funding_times, funding_ordered, open_time_ms)
        oi = oi_map.get(hour_key)
        ls = ls_map.get(hour_key)
        taker = taker_map.get(hour_key)
        oi_usd = float(oi.value_a) if oi else 0.0
        oi_contracts = float(oi.value_b) if oi else 0.0
        ls_ratio = float(ls.value_a) if ls else 0.0
        ls_long_account = float(ls.value_b) if ls else 0.0
        ls_short_account = float(ls.value_c) if ls else 0.0
        taker_buy_ratio = float(taker.value_a) if taker else 0.0
        taker_buy_sell_ratio = float(taker.value_b) if taker else 0.0
        funding_rates.append(funding_rate)
        oi_values.append(oi_usd)
        oi_change_pct = _safe_div(oi_usd - prev_oi_usd, prev_oi_usd, 0.0) if prev_oi_usd > 0 and oi else 0.0
        oi_divergence = _oi_price_divergence(close, prev_close, oi_usd, prev_oi_usd) if prev_close > 0 and oi and prev_oi_usd > 0 else "INSUFFICIENT_HISTORY"
        if funding_ok:
            counts["funding"] += 1
        if oi:
            counts["oi"] += 1
        if ls:
            counts["ls"] += 1
        if taker:
            counts["taker"] += 1
        if funding_ok and oi and ls and taker:
            counts["all"] += 1
        out.update({
            "funding_rate_8h": _round(funding_rate, 10),
            "funding_extreme_flag": _funding_flag(funding_rate),
            "funding_available": bool(funding_ok),
            "oi_usd": _round(oi_usd, 4),
            "oi_contracts": _round(oi_contracts, 8),
            "oi_change_pct_1h": _round(oi_change_pct, 8),
            "oi_price_divergence": oi_divergence,
            "oi_available": bool(oi),
            "ls_ratio": _round(ls_ratio, 8),
            "ls_long_account": _round(ls_long_account, 8),
            "ls_short_account": _round(ls_short_account, 8),
            "ls_crowded_long": bool(ls and ls_ratio > LS_CROWDED_LONG),
            "ls_crowded_short": bool(ls and 0 < ls_ratio < LS_CROWDED_SHORT),
            "ls_available": bool(ls),
            "taker_buy_ratio": _round(taker_buy_ratio, 8),
            "taker_buy_sell_ratio": _round(taker_buy_sell_ratio, 8),
            "aggressive_buy_flag": bool(taker and taker_buy_ratio > TAKER_AGGRESSIVE_BUY),
            "aggressive_sell_flag": bool(taker and taker_buy_ratio < TAKER_AGGRESSIVE_SELL),
            "taker_available": bool(taker),
            "all_derivatives_available": bool(funding_ok and oi and ls and taker),
        })
        augmented.append(out)
        if oi:
            prev_oi_usd = oi_usd
        if close > 0:
            prev_close = close
    funding_z = _rolling_zscores(funding_rates, ZSCORE_WINDOW)
    oi_z = _rolling_zscores(oi_values, ZSCORE_WINDOW)
    for out, fz, oz in zip(augmented, funding_z, oi_z):
        out["funding_zscore_30"] = _round(fz, 8)
        out["oi_zscore_30"] = _round(oz, 8)
    n = len(symbol_rows)
    coverage = DerivativeCoverageRow(
        symbol=str(symbol_rows[0].get("symbol", "")) if symbol_rows else "",
        source_rows=n,
        funding_rows_covered=counts["funding"],
        oi_rows_covered=counts["oi"],
        ls_rows_covered=counts["ls"],
        taker_rows_covered=counts["taker"],
        all_derivative_rows_covered=counts["all"],
        funding_coverage_share=_round(_safe_div(counts["funding"], n), 8),
        oi_coverage_share=_round(_safe_div(counts["oi"], n), 8),
        ls_coverage_share=_round(_safe_div(counts["ls"], n), 8),
        taker_coverage_share=_round(_safe_div(counts["taker"], n), 8),
        all_derivative_coverage_share=_round(_safe_div(counts["all"], n), 8),
        median_funding_rate_8h=_round(_median([_safe_float(r.get("funding_rate_8h"), 0.0) for r in augmented]), 10),
        median_oi_usd=_round(_median([_safe_float(r.get("oi_usd"), 0.0) for r in augmented]), 4),
        median_ls_ratio=_round(_median([_safe_float(r.get("ls_ratio"), 0.0) for r in augmented]), 8),
        median_taker_buy_ratio=_round(_median([_safe_float(r.get("taker_buy_ratio"), 0.0) for r in augmented]), 8),
    )
    return augmented, coverage


def _feature_dictionary() -> Dict[str, Any]:
    return {
        "step": VERSION,
        "source": "r53.0 label-first 1h public kline dataset",
        "derivative_features": {
            "funding_rate_8h": "Latest public USD-M futures funding rate carried forward causally to the 1h row.",
            "funding_zscore_30": "Rolling 30-row z-score of funding_rate_8h within each symbol.",
            "funding_extreme_flag": "CROWDED_LONG if funding >= +0.10%, CROWDED_SHORT if funding <= -0.10%, else NEUTRAL.",
            "oi_usd": "Public open interest notional from futures/data/openInterestHist.",
            "oi_change_pct_1h": "One-hour percentage change in oi_usd.",
            "oi_zscore_30": "Rolling 30-row z-score of oi_usd within each symbol.",
            "oi_price_divergence": "Directional relationship between price change and open interest change.",
            "ls_ratio": "Global long/short account ratio from public futures data.",
            "ls_crowded_long": f"True when ls_ratio > {LS_CROWDED_LONG}.",
            "ls_crowded_short": f"True when 0 < ls_ratio < {LS_CROWDED_SHORT}.",
            "taker_buy_ratio": "Aggressive public taker buy share derived from taker long/short ratio endpoint.",
            "aggressive_buy_flag": f"True when taker_buy_ratio > {TAKER_AGGRESSIVE_BUY}.",
            "aggressive_sell_flag": f"True when taker_buy_ratio < {TAKER_AGGRESSIVE_SELL}.",
        },
        "labels": "All r53.0 triple-barrier long/short labels are preserved and not recomputed in r54.0.",
        "no_activation": FORBIDDEN_BOUNDARIES,
    }


def _make_report(
    source_report: Dict[str, Any],
    source_rows: Sequence[Dict[str, str]],
    augmented_rows: Sequence[Dict[str, Any]],
    manifest_rows: Sequence[DerivativeFetchManifestRow],
    coverage_rows: Sequence[DerivativeCoverageRow],
    output_dir: Path,
    report_path: Path,
    augmented_dataset_path: Path,
    manifest_path: Path,
    coverage_path: Path,
    feature_dictionary_path: Path,
) -> R54Report:
    source_report_loaded = bool(source_report)
    source_contract = bool(source_report.get("dataset_contract_passed", False))
    usable_symbols = len({r.get("symbol") for r in augmented_rows if r.get("symbol")})
    request_count = sum(r.request_count for r in manifest_rows)
    success_count = sum(r.successful_public_response_count for r in manifest_rows)
    failure_count = sum(r.fetch_failure_count for r in manifest_rows)
    funding_cov = _round(_safe_div(sum(r.funding_rows_covered for r in coverage_rows), sum(r.source_rows for r in coverage_rows)), 8)
    oi_cov = _round(_safe_div(sum(r.oi_rows_covered for r in coverage_rows), sum(r.source_rows for r in coverage_rows)), 8)
    ls_cov = _round(_safe_div(sum(r.ls_rows_covered for r in coverage_rows), sum(r.source_rows for r in coverage_rows)), 8)
    taker_cov = _round(_safe_div(sum(r.taker_rows_covered for r in coverage_rows), sum(r.source_rows for r in coverage_rows)), 8)
    all_cov = _round(_safe_div(sum(r.all_derivative_rows_covered for r in coverage_rows), sum(r.source_rows for r in coverage_rows)), 8)
    coverage_contract = (
        funding_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        oi_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        ls_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        taker_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        all_cov >= MIN_ALL_DERIVATIVE_COVERAGE_SHARE
    )
    blockers: List[str] = []
    warnings: List[str] = []
    if not source_report_loaded:
        blockers.append("SOURCE_R53_0_REPORT_NOT_LOADED")
    if not source_contract:
        blockers.append("SOURCE_R53_0_DATASET_CONTRACT_NOT_PASSED")
    if len(source_rows) < MIN_SOURCE_FEATURE_ROWS:
        blockers.append("SOURCE_FEATURE_ROW_COUNT_BELOW_R54_MINIMUM")
    if usable_symbols < MIN_USABLE_SYMBOLS:
        blockers.append("USABLE_SYMBOL_COUNT_BELOW_R54_MINIMUM")
    if failure_count > MAX_PUBLIC_FETCH_FAILURES_ALLOWED:
        blockers.append("PUBLIC_DERIVATIVES_FETCH_FAILURES")
    if not coverage_contract:
        blockers.append("PUBLIC_DERIVATIVES_COVERAGE_CONTRACT_NOT_PASSED")
    if funding_cov < 0.95:
        warnings.append("FUNDING_COVERAGE_BELOW_95_PERCENT")
    if oi_cov < 0.95:
        warnings.append("OPEN_INTEREST_COVERAGE_BELOW_95_PERCENT")
    if ls_cov < 0.95:
        warnings.append("LONG_SHORT_RATIO_COVERAGE_BELOW_95_PERCENT")
    if taker_cov < 0.95:
        warnings.append("TAKER_RATIO_COVERAGE_BELOW_95_PERCENT")
    dataset_contract = not blockers
    decision = "PUBLIC_DERIVATIVES_FEATURE_DATASET_READY_FOR_ATTRIBUTION_NO_ACTIVATION" if dataset_contract else "PUBLIC_DERIVATIVES_FEATURE_DATASET_HELD_FOR_COVERAGE_REMEDIATION_NO_ACTIVATION"
    next_step = "R54_1_PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_NO_ACTIVATION" if dataset_contract else "R54_0A_PUBLIC_DERIVATIVES_HISTORY_COVERAGE_REMEDIATION_NO_ACTIVATION"
    return R54Report(
        r54_0_status="PUBLIC_DERIVATIVES_FEATURE_EXPANSION_COMPLETED",
        r54_0_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r53_0_report_loaded=source_report_loaded,
        source_r53_0_dataset_contract_passed=source_contract,
        source_r53_0_feature_dataset_loaded=bool(source_rows),
        source_feature_row_count=len(source_rows),
        augmented_feature_row_count=len(augmented_rows),
        requested_interval=DEFAULT_INTERVAL,
        usable_symbol_count=usable_symbols,
        public_derivatives_endpoints_used=True,
        binance_futures_public_data_used=True,
        funding_rate_endpoint_used=True,
        open_interest_endpoint_used=True,
        global_long_short_endpoint_used=True,
        taker_long_short_endpoint_used=True,
        public_network_request_count=request_count,
        successful_public_response_count=success_count,
        fetch_failure_count=failure_count,
        funding_rate_feature_created=True,
        open_interest_feature_created=True,
        long_short_ratio_feature_created=True,
        taker_buy_ratio_feature_created=True,
        funding_coverage_share=funding_cov,
        oi_coverage_share=oi_cov,
        ls_coverage_share=ls_cov,
        taker_coverage_share=taker_cov,
        all_derivative_coverage_share=all_cov,
        derivative_coverage_contract_passed=coverage_contract,
        label_first_dataset_extension_created=bool(augmented_rows),
        triple_barrier_labels_preserved=True,
        ohlcv_features_preserved=True,
        strategy_selected=False,
        signal_candidate_selected=False,
        walk_forward_validation_used=False,
        oos_validation_used=False,
        information_bars_used=False,
        price_extension_signal_used=False,
        r50_r51_signal_used=False,
        dataset_contract_passed=dataset_contract,
        next_step_allowed=next_step,
        paper_start_allowed=False,
        edge_evidence_approved_for_activation=False,
        runtime_parameters_published=False,
        real_order_created=False,
        blocker_summary=blockers,
        warning_summary=warnings,
        output_dir=str(output_dir),
        report_path=str(report_path),
        augmented_dataset_path=str(augmented_dataset_path),
        derivative_fetch_manifest_path=str(manifest_path),
        derivative_coverage_path=str(coverage_path),
        feature_dictionary_path=str(feature_dictionary_path),
        **{k: v for k, v in FORBIDDEN_BOUNDARIES.items() if k in {
            "public_data_only", "binance_public_futures_endpoints_only", "real_credentials_loaded", "api_key_required",
            "api_key_used", "private_endpoint_used", "signed_request_used", "account_endpoint_used", "order_endpoint_used",
            "withdrawal_endpoint_used", "paper_order_created", "paper_trading_started", "live_trading", "sizing_modified",
            "xgb_retrained", "parameter_tuning_on_oos"
        }}
    )


def run_public_derivatives_feature_expansion(
    source_report_path: str | Path = R53_REPORT_PATH,
    source_feature_dataset_path: str | Path = R53_FEATURE_DATASET_PATH,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    progress: bool = False,
    max_rows_per_symbol: Optional[int] = None,
    sleep_seconds: float = 0.02,
    base_urls: Sequence[str] = FAPI_PUBLIC_BASE_URLS,
) -> R54Report:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    source_report_path = Path(source_report_path)
    source_feature_dataset_path = Path(source_feature_dataset_path)
    source_report: Dict[str, Any] = _read_json(source_report_path) if source_report_path.exists() else {}
    source_rows = _read_csv_dicts(source_feature_dataset_path) if source_feature_dataset_path.exists() else []
    grouped = _group_by_symbol(source_rows)
    if max_rows_per_symbol is not None and max_rows_per_symbol > 0:
        grouped = {symbol: rows[-int(max_rows_per_symbol):] for symbol, rows in grouped.items()}
        source_rows = [row for symbol in sorted(grouped) for row in grouped[symbol]]
    manifest_rows: List[DerivativeFetchManifestRow] = []
    coverage_rows: List[DerivativeCoverageRow] = []
    augmented_rows: List[Dict[str, Any]] = []
    for symbol in sorted(grouped):
        rows = grouped[symbol]
        if not rows:
            continue
        start_time = min(_safe_int(r.get("open_time_ms"), 0) for r in rows if _safe_int(r.get("open_time_ms"), 0) > 0)
        end_time = max(_safe_int(r.get("open_time_ms"), 0) for r in rows if _safe_int(r.get("open_time_ms"), 0) > 0)
        funding, m1 = fetch_periodic_derivative_points(symbol, FUNDING_RATE_PATH, start_time - (3 * ONE_DAY_MS), end_time, progress, sleep_seconds, base_urls)
        oi, m2 = fetch_periodic_derivative_points(symbol, OPEN_INTEREST_HIST_PATH, start_time, end_time, progress, sleep_seconds, base_urls)
        ls, m3 = fetch_periodic_derivative_points(symbol, GLOBAL_LONG_SHORT_RATIO_PATH, start_time, end_time, progress, sleep_seconds, base_urls)
        taker, m4 = fetch_periodic_derivative_points(symbol, TAKER_LONG_SHORT_RATIO_PATH, start_time, end_time, progress, sleep_seconds, base_urls)
        manifest_rows.extend([m1, m2, m3, m4])
        symbol_augmented, coverage = _augment_symbol_rows(rows, funding, oi, ls, taker)
        coverage_rows.append(coverage)
        augmented_rows.extend(symbol_augmented)
        if progress:
            print(f"r54_0_progress=augmented_derivative_rows:{symbol}:{len(symbol_augmented)}:all_cov={coverage.all_derivative_coverage_share}")
    augmented_dataset_path = output / "r54_0_derivatives_augmented_feature_dataset.csv"
    manifest_path = output / "r54_0_derivative_fetch_manifest.csv"
    coverage_path = output / "r54_0_derivative_coverage_by_symbol.csv"
    feature_dictionary_path = output / "r54_0_feature_dictionary.json"
    report_path = output / "r54_0_public_derivatives_feature_expansion_report.json"
    _write_csv(augmented_dataset_path, augmented_rows)
    _write_csv(manifest_path, manifest_rows)
    _write_csv(coverage_path, coverage_rows)
    _write_json(feature_dictionary_path, _feature_dictionary())
    report = _make_report(source_report, source_rows, augmented_rows, manifest_rows, coverage_rows, output, report_path, augmented_dataset_path, manifest_path, coverage_path, feature_dictionary_path)
    _write_json(report_path, report)
    return report


def run_offline_fixture(output_dir: str | Path = "memory/public_derivatives_feature_expansion_r54_0_fixture") -> R54Report:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    source_rows: List[Dict[str, str]] = []
    start_ms = 1_700_000_000_000
    for symbol in ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT"):
        for i in range(6000):
            close = 100.0 + i * 0.1
            source_rows.append({
                "symbol": symbol,
                "interval": "1h",
                "row_index": str(i),
                "open_time_ms": str(start_ms + i * ONE_HOUR_MS),
                "close_time_ms": str(start_ms + (i + 1) * ONE_HOUR_MS - 1),
                "close": str(close),
                "long_label": "1" if i % 3 == 0 else "-1",
                "short_label": "1" if i % 4 == 0 else "-1",
                "long_net_r": "0.5",
                "short_net_r": "-0.3",
            })
    grouped = _group_by_symbol(source_rows)
    augmented_rows: List[Dict[str, Any]] = []
    coverage_rows: List[DerivativeCoverageRow] = []
    manifest_rows: List[DerivativeFetchManifestRow] = []
    for symbol, rows in grouped.items():
        funding = [DerivativePoint(symbol, "fundingRate", start_ms + i * 8 * ONE_HOUR_MS, 0.0001 * ((i % 5) - 2)) for i in range(760)]
        oi = [DerivativePoint(symbol, "openInterestHist", start_ms + i * ONE_HOUR_MS, 1_000_000 + i * 1000, 1000 + i) for i in range(6000)]
        ls = [DerivativePoint(symbol, "globalLongShortAccountRatio", start_ms + i * ONE_HOUR_MS, 1.0 + (i % 10) / 10.0, 0.55, 0.45) for i in range(6000)]
        taker = [DerivativePoint(symbol, "takerlongshortRatio", start_ms + i * ONE_HOUR_MS, 0.45 + (i % 20) / 100.0, 1.0) for i in range(6000)]
        symbol_aug, cov = _augment_symbol_rows(rows, funding, oi, ls, taker)
        augmented_rows.extend(symbol_aug)
        coverage_rows.append(cov)
        for endpoint, points in [("fundingRate", funding), ("openInterestHist", oi), ("globalLongShortAccountRatio", ls), ("takerlongshortRatio", taker)]:
            manifest_rows.append(DerivativeFetchManifestRow(symbol, endpoint, _iso(start_ms), _iso(start_ms + 5999 * ONE_HOUR_MS), len(points), 1, 1, 0, True, "OFFLINE_FIXTURE"))
    source_report = {"dataset_contract_passed": True}
    augmented_dataset_path = output / "r54_0_derivatives_augmented_feature_dataset.csv"
    manifest_path = output / "r54_0_derivative_fetch_manifest.csv"
    coverage_path = output / "r54_0_derivative_coverage_by_symbol.csv"
    feature_dictionary_path = output / "r54_0_feature_dictionary.json"
    report_path = output / "r54_0_public_derivatives_feature_expansion_report.json"
    _write_csv(augmented_dataset_path, augmented_rows)
    _write_csv(manifest_path, manifest_rows)
    _write_csv(coverage_path, coverage_rows)
    _write_json(feature_dictionary_path, _feature_dictionary())
    report = _make_report(source_report, source_rows, augmented_rows, manifest_rows, coverage_rows, output, report_path, augmented_dataset_path, manifest_path, coverage_path, feature_dictionary_path)
    _write_json(report_path, report)
    return report


def main(argv: Optional[Sequence[str]] = None) -> R54Report:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-report", default=str(R53_REPORT_PATH))
    parser.add_argument("--source-feature-dataset", default=str(R53_FEATURE_DATASET_PATH))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true", help="Limit source rows per symbol for a fast public derivative coverage smoke.")
    parser.add_argument("--max-rows-per-symbol", type=int, default=None)
    parser.add_argument("--sleep-seconds", type=float, default=0.02)
    args = parser.parse_args(argv)
    output = Path(args.output_dir)
    if args.overwrite_output and output.exists():
        for child in output.glob("*"):
            if child.is_file():
                child.unlink()
    max_rows = args.max_rows_per_symbol
    if args.smoke and max_rows is None:
        max_rows = 720
    report = run_public_derivatives_feature_expansion(
        source_report_path=args.source_report,
        source_feature_dataset_path=args.source_feature_dataset,
        output_dir=output,
        progress=args.progress,
        max_rows_per_symbol=max_rows,
        sleep_seconds=args.sleep_seconds,
    )
    print(f"r54_0_status={report.r54_0_status}")
    print(f"r54_0_decision={report.r54_0_decision}")
    print(f"version={report.version}")
    print(f"source_r53_0_report_loaded={report.source_r53_0_report_loaded}")
    print(f"source_r53_0_dataset_contract_passed={report.source_r53_0_dataset_contract_passed}")
    print(f"source_feature_row_count={report.source_feature_row_count}")
    print(f"augmented_feature_row_count={report.augmented_feature_row_count}")
    print(f"usable_symbol_count={report.usable_symbol_count}")
    print(f"public_network_request_count={report.public_network_request_count}")
    print(f"successful_public_response_count={report.successful_public_response_count}")
    print(f"fetch_failure_count={report.fetch_failure_count}")
    print(f"funding_coverage_share={report.funding_coverage_share}")
    print(f"oi_coverage_share={report.oi_coverage_share}")
    print(f"ls_coverage_share={report.ls_coverage_share}")
    print(f"taker_coverage_share={report.taker_coverage_share}")
    print(f"all_derivative_coverage_share={report.all_derivative_coverage_share}")
    print(f"derivative_coverage_contract_passed={report.derivative_coverage_contract_passed}")
    print(f"dataset_contract_passed={report.dataset_contract_passed}")
    print(f"next_step_allowed={report.next_step_allowed}")
    print(f"paper_start_allowed={report.paper_start_allowed}")
    print(f"real_order_created={report.real_order_created}")
    print(f"runtime_parameters_published={report.runtime_parameters_published}")
    print(f"blocker_summary={report.blocker_summary}")
    if report.warning_summary:
        print(f"warning_summary={report.warning_summary}")
    return report


if __name__ == "__main__":
    main()
