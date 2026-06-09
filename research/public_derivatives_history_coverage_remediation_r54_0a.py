"""
AlSultanBot r54.0A - Public Derivatives History Coverage Remediation.

Purpose:
    Repair the r54.0 public-derivatives coverage issue without changing alpha,
    labels, risk, runtime parameters, or execution behavior. r54.0 showed that
    funding history can cover the full 1h dataset, but open-interest, global
    long/short ratio, and taker long/short ratio are recent-window public
    history endpoints. r54.0A therefore creates a derivatives-covered recent
    1h window dataset using chunked public pagination.

Scope:
    - Reads r53.0 1h label-first feature/label dataset.
    - Optionally reads r54.0 report to confirm coverage remediation was the next step.
    - Uses recent rows per symbol, default 720 hours, because derivatives endpoints
      are public recent-history overlays rather than guaranteed 10,000-hour archives.
    - Fetches Binance public futures endpoints only, no API key.
    - Uses chunked time-window pagination for 1h derivatives endpoints.
    - Preserves r53.0 labels; no strategy selection, no OOS validation, no activation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math
import time

from research.public_derivatives_feature_expansion_r54 import (
    DEFAULT_INTERVAL,
    DEFAULT_SYMBOLS,
    FAPI_PUBLIC_BASE_URLS,
    FUNDING_RATE_PATH,
    OPEN_INTEREST_HIST_PATH,
    GLOBAL_LONG_SHORT_RATIO_PATH,
    TAKER_LONG_SHORT_RATIO_PATH,
    PERIOD,
    ONE_HOUR_MS,
    R53_OUTPUT_DIR,
    R53_REPORT_PATH,
    R53_FEATURE_DATASET_PATH,
    DEFAULT_OUTPUT_DIR as R54_OUTPUT_DIR,
    _public_get_json,
    _parse_funding,
    _parse_oi,
    _parse_ls,
    _parse_taker,
    _augment_symbol_rows,
    _group_by_symbol,
    _read_json,
    _read_csv_dicts,
    _write_csv,
    _write_json,
    _safe_int,
    _safe_div,
    _iso,
    DerivativePoint,
    DerivativeFetchManifestRow,
    DerivativeCoverageRow,
)

VERSION = "0.45.7.54-r54.0A"
STEP_NAME = "Public Derivatives History Coverage Remediation / Recent Window / No Activation"

R54_REPORT_PATH = R54_OUTPUT_DIR / "r54_0_public_derivatives_feature_expansion_report.json"
DEFAULT_OUTPUT_DIR = Path("memory/public_derivatives_history_coverage_remediation_r54_0a")
DEFAULT_RECENT_ROWS_PER_SYMBOL = 720
SMOKE_RECENT_ROWS_PER_SYMBOL = 240
DERIVATIVE_CHUNK_HOURS = 240
FUNDING_CHUNK_HOURS = 24 * 60
DERIVATIVE_LIMIT_PER_REQUEST = 500
FUNDING_LIMIT_PER_REQUEST = 1000
MIN_USABLE_SYMBOLS = 9
MIN_RECENT_SOURCE_ROWS = 6_000
MIN_DERIVATIVE_COVERAGE_SHARE = 0.95
MIN_ALL_DERIVATIVE_COVERAGE_SHARE = 0.90
MAX_PUBLIC_FETCH_FAILURES_ALLOWED = 0

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "public_data_only": True,
    "binance_public_futures_endpoints_only": True,
    "requested_interval": DEFAULT_INTERVAL,
    "recent_derivatives_window_mode": True,
    "full_10000h_derivative_coverage_required": False,
    "chunked_derivative_pagination_used": True,
    "label_first_dataset_extension_only": True,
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
class R54AReport:
    r54_0a_status: str
    r54_0a_decision: str
    version: str
    step_name: str
    source_r53_0_report_loaded: bool
    source_r53_0_dataset_contract_passed: bool
    source_r54_0_report_loaded: bool
    source_r54_0_next_step_allowed: str
    source_r54_0_coverage_remediation_required: bool
    requested_interval: str
    recent_rows_per_symbol: int
    recent_derivatives_window_mode: bool
    full_10000h_derivative_coverage_required: bool
    chunked_derivative_pagination_used: bool
    source_recent_row_count: int
    augmented_feature_row_count: int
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


def _endpoint_name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _parser_for(path: str):
    return {
        FUNDING_RATE_PATH: _parse_funding,
        OPEN_INTEREST_HIST_PATH: _parse_oi,
        GLOBAL_LONG_SHORT_RATIO_PATH: _parse_ls,
        TAKER_LONG_SHORT_RATIO_PATH: _parse_taker,
    }[path]


def fetch_derivative_points_chunked_by_time(
    symbol: str,
    path: str,
    start_time_ms: int,
    end_time_ms: int,
    progress: bool = False,
    sleep_seconds: float = 0.02,
    base_urls: Sequence[str] = FAPI_PUBLIC_BASE_URLS,
    chunk_hours: Optional[int] = None,
) -> Tuple[List[DerivativePoint], DerivativeFetchManifestRow]:
    """Fetch public derivatives data with bounded time chunks.

    The Binance public futures statistics endpoints commonly return at most 500
    rows per request and behave poorly when a full 10,000-hour range is requested
    as one query. r54.0A requests short chronological windows so a 720-hour recent
    overlay can be filled without asking these endpoints to serve archival history.
    """
    if path not in {FUNDING_RATE_PATH, OPEN_INTEREST_HIST_PATH, GLOBAL_LONG_SHORT_RATIO_PATH, TAKER_LONG_SHORT_RATIO_PATH}:
        raise ValueError("r54.0A only allows approved Binance public futures data endpoints")
    parser = _parser_for(path)
    endpoint_name = _endpoint_name(path)
    limit = FUNDING_LIMIT_PER_REQUEST if path == FUNDING_RATE_PATH else DERIVATIVE_LIMIT_PER_REQUEST
    if chunk_hours is None:
        chunk_hours = FUNDING_CHUNK_HOURS if path == FUNDING_RATE_PATH else DERIVATIVE_CHUNK_HOURS
    chunk_ms = max(1, int(chunk_hours)) * ONE_HOUR_MS
    cursor = int(start_time_ms)
    latest_allowed = int(end_time_ms)
    points_by_time: Dict[int, DerivativePoint] = {}
    request_count = 0
    success_count = 0
    failure_count = 0
    reason = "OK"
    while cursor <= latest_allowed:
        chunk_end = min(latest_allowed, cursor + chunk_ms - 1)
        params: Dict[str, Any] = {"symbol": symbol, "startTime": cursor, "endTime": chunk_end, "limit": limit}
        if path != FUNDING_RATE_PATH:
            params["period"] = PERIOD
        try:
            payload = _public_get_json(path=path, params=params, base_urls=base_urls)
            request_count += 1
            success_count += 1
            page_points = parser(symbol, payload)
            for point in page_points:
                if int(start_time_ms) <= point.timestamp_ms <= int(end_time_ms):
                    points_by_time[point.timestamp_ms] = point
            if progress:
                print(f"r54_0a_progress=fetched_derivatives:{symbol}:{endpoint_name}:{len(points_by_time)}:chunk_end={_iso(chunk_end)}")
            cursor = chunk_end + 1
            if sleep_seconds > 0:
                time.sleep(sleep_seconds)
        except Exception:
            request_count += 1
            failure_count += 1
            reason = "PUBLIC_DERIVATIVE_CHUNK_FETCH_FAILURE"
            break
    points = sorted(points_by_time.values(), key=lambda p: p.timestamp_ms)
    if not points and failure_count == 0:
        reason = "EMPTY_PUBLIC_DERIVATIVE_WINDOW"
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


def _feature_dictionary() -> Dict[str, Any]:
    return {
        "step": VERSION,
        "source": "r53.0 label-first 1h public kline dataset, restricted to recent derivatives-covered window",
        "remediation": {
            "recent_derivatives_window_mode": True,
            "recent_rows_per_symbol_default": DEFAULT_RECENT_ROWS_PER_SYMBOL,
            "full_10000h_derivative_coverage_required": False,
            "chunked_derivative_pagination_used": True,
            "reason": "Public OI/long-short/taker futures statistics endpoints are recent-history overlays, not guaranteed 10,000-hour archives.",
        },
        "derivative_features": {
            "funding_rate_8h": "Latest public USD-M futures funding rate carried forward causally to the 1h row.",
            "funding_zscore_30": "Rolling 30-row z-score of funding_rate_8h within each symbol.",
            "funding_extreme_flag": "CROWDED_LONG if funding >= +0.10%, CROWDED_SHORT if funding <= -0.10%, else NEUTRAL.",
            "oi_usd": "Public open interest notional from futures/data/openInterestHist.",
            "oi_change_pct_1h": "One-hour percentage change in oi_usd.",
            "oi_zscore_30": "Rolling 30-row z-score of oi_usd within each symbol.",
            "oi_price_divergence": "Directional relationship between price change and open interest change.",
            "ls_ratio": "Global long/short account ratio from public futures data.",
            "taker_buy_ratio": "Aggressive public taker buy share from taker long/short ratio endpoint.",
        },
        "labels": "All r53.0 triple-barrier long/short labels are preserved and not recomputed in r54.0A.",
        "no_activation": FORBIDDEN_BOUNDARIES,
    }


def _make_report(
    source_r53_report: Dict[str, Any],
    source_r54_report: Dict[str, Any],
    recent_rows: Sequence[Dict[str, str]],
    augmented_rows: Sequence[Dict[str, Any]],
    manifest_rows: Sequence[DerivativeFetchManifestRow],
    coverage_rows: Sequence[DerivativeCoverageRow],
    recent_rows_per_symbol: int,
    output_dir: Path,
    report_path: Path,
    augmented_dataset_path: Path,
    manifest_path: Path,
    coverage_path: Path,
    feature_dictionary_path: Path,
) -> R54AReport:
    source_r53_loaded = bool(source_r53_report)
    source_r53_contract = bool(source_r53_report.get("dataset_contract_passed", False))
    source_r54_loaded = bool(source_r54_report)
    source_r54_next = str(source_r54_report.get("next_step_allowed", ""))
    source_r54_remediation = source_r54_next == "R54_0A_PUBLIC_DERIVATIVES_HISTORY_COVERAGE_REMEDIATION_NO_ACTIVATION"
    usable_symbols = len({r.get("symbol") for r in augmented_rows if r.get("symbol")})
    request_count = sum(r.request_count for r in manifest_rows)
    success_count = sum(r.successful_public_response_count for r in manifest_rows)
    failure_count = sum(r.fetch_failure_count for r in manifest_rows)
    total_source_rows = sum(r.source_rows for r in coverage_rows)
    funding_cov = _round(_safe_div(sum(r.funding_rows_covered for r in coverage_rows), total_source_rows), 8)
    oi_cov = _round(_safe_div(sum(r.oi_rows_covered for r in coverage_rows), total_source_rows), 8)
    ls_cov = _round(_safe_div(sum(r.ls_rows_covered for r in coverage_rows), total_source_rows), 8)
    taker_cov = _round(_safe_div(sum(r.taker_rows_covered for r in coverage_rows), total_source_rows), 8)
    all_cov = _round(_safe_div(sum(r.all_derivative_rows_covered for r in coverage_rows), total_source_rows), 8)
    coverage_contract = (
        funding_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        oi_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        ls_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        taker_cov >= MIN_DERIVATIVE_COVERAGE_SHARE and
        all_cov >= MIN_ALL_DERIVATIVE_COVERAGE_SHARE
    )
    blockers: List[str] = []
    warnings: List[str] = []
    if not source_r53_loaded:
        blockers.append("SOURCE_R53_0_REPORT_NOT_LOADED")
    if not source_r53_contract:
        blockers.append("SOURCE_R53_0_DATASET_CONTRACT_NOT_PASSED")
    if source_r54_loaded and not source_r54_remediation:
        warnings.append("SOURCE_R54_0_DID_NOT_REQUEST_COVERAGE_REMEDIATION")
    if len(recent_rows) < MIN_RECENT_SOURCE_ROWS:
        blockers.append("RECENT_SOURCE_ROW_COUNT_BELOW_R54_0A_MINIMUM")
    if usable_symbols < MIN_USABLE_SYMBOLS:
        blockers.append("USABLE_SYMBOL_COUNT_BELOW_R54_0A_MINIMUM")
    if failure_count > MAX_PUBLIC_FETCH_FAILURES_ALLOWED:
        blockers.append("PUBLIC_DERIVATIVES_FETCH_FAILURES")
    if not coverage_contract:
        blockers.append("PUBLIC_DERIVATIVES_RECENT_WINDOW_COVERAGE_CONTRACT_NOT_PASSED")
    if funding_cov < 0.99:
        warnings.append("FUNDING_RECENT_WINDOW_COVERAGE_BELOW_99_PERCENT")
    if oi_cov < 0.99:
        warnings.append("OPEN_INTEREST_RECENT_WINDOW_COVERAGE_BELOW_99_PERCENT")
    if ls_cov < 0.99:
        warnings.append("LONG_SHORT_RATIO_RECENT_WINDOW_COVERAGE_BELOW_99_PERCENT")
    if taker_cov < 0.99:
        warnings.append("TAKER_RATIO_RECENT_WINDOW_COVERAGE_BELOW_99_PERCENT")
    dataset_contract = not blockers
    decision = "PUBLIC_DERIVATIVES_RECENT_WINDOW_DATASET_READY_FOR_ATTRIBUTION_NO_ACTIVATION" if dataset_contract else "PUBLIC_DERIVATIVES_HISTORY_COVERAGE_REMEDIATION_HELD_NO_ACTIVATION"
    next_step = "R54_1_PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_RECENT_WINDOW_NO_ACTIVATION" if dataset_contract else "R54_0B_PUBLIC_DERIVATIVES_SOURCE_WINDOW_REVIEW_NO_ACTIVATION"
    return R54AReport(
        r54_0a_status="PUBLIC_DERIVATIVES_HISTORY_COVERAGE_REMEDIATION_COMPLETED",
        r54_0a_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r53_0_report_loaded=source_r53_loaded,
        source_r53_0_dataset_contract_passed=source_r53_contract,
        source_r54_0_report_loaded=source_r54_loaded,
        source_r54_0_next_step_allowed=source_r54_next,
        source_r54_0_coverage_remediation_required=source_r54_remediation,
        requested_interval=DEFAULT_INTERVAL,
        recent_rows_per_symbol=recent_rows_per_symbol,
        recent_derivatives_window_mode=True,
        full_10000h_derivative_coverage_required=False,
        chunked_derivative_pagination_used=True,
        source_recent_row_count=len(recent_rows),
        augmented_feature_row_count=len(augmented_rows),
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


def run_public_derivatives_history_coverage_remediation(
    source_report_path: str | Path = R53_REPORT_PATH,
    source_feature_dataset_path: str | Path = R53_FEATURE_DATASET_PATH,
    source_r54_report_path: str | Path = R54_REPORT_PATH,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    recent_rows_per_symbol: int = DEFAULT_RECENT_ROWS_PER_SYMBOL,
    progress: bool = False,
    sleep_seconds: float = 0.02,
    base_urls: Sequence[str] = FAPI_PUBLIC_BASE_URLS,
) -> R54AReport:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    source_r53_report = _read_json(source_report_path) if Path(source_report_path).exists() else {}
    source_r54_report = _read_json(source_r54_report_path) if Path(source_r54_report_path).exists() else {}
    source_rows = _read_csv_dicts(source_feature_dataset_path) if Path(source_feature_dataset_path).exists() else []
    grouped_full = _group_by_symbol(source_rows)
    grouped = {symbol: rows[-int(recent_rows_per_symbol):] for symbol, rows in grouped_full.items() if rows}
    recent_rows = [row for symbol in sorted(grouped) for row in grouped[symbol]]
    manifest_rows: List[DerivativeFetchManifestRow] = []
    coverage_rows: List[DerivativeCoverageRow] = []
    augmented_rows: List[Dict[str, Any]] = []
    for symbol in sorted(grouped):
        rows = grouped[symbol]
        if not rows:
            continue
        start_time = min(_safe_int(r.get("open_time_ms"), 0) for r in rows if _safe_int(r.get("open_time_ms"), 0) > 0)
        end_time = max(_safe_int(r.get("open_time_ms"), 0) for r in rows if _safe_int(r.get("open_time_ms"), 0) > 0)
        funding, m1 = fetch_derivative_points_chunked_by_time(symbol, FUNDING_RATE_PATH, start_time - (3 * 24 * ONE_HOUR_MS), end_time, progress, sleep_seconds, base_urls, FUNDING_CHUNK_HOURS)
        oi, m2 = fetch_derivative_points_chunked_by_time(symbol, OPEN_INTEREST_HIST_PATH, start_time, end_time, progress, sleep_seconds, base_urls, DERIVATIVE_CHUNK_HOURS)
        ls, m3 = fetch_derivative_points_chunked_by_time(symbol, GLOBAL_LONG_SHORT_RATIO_PATH, start_time, end_time, progress, sleep_seconds, base_urls, DERIVATIVE_CHUNK_HOURS)
        taker, m4 = fetch_derivative_points_chunked_by_time(symbol, TAKER_LONG_SHORT_RATIO_PATH, start_time, end_time, progress, sleep_seconds, base_urls, DERIVATIVE_CHUNK_HOURS)
        manifest_rows.extend([m1, m2, m3, m4])
        symbol_augmented, coverage = _augment_symbol_rows(rows, funding, oi, ls, taker)
        coverage_rows.append(coverage)
        augmented_rows.extend(symbol_augmented)
        if progress:
            print(f"r54_0a_progress=augmented_recent_derivative_rows:{symbol}:{len(symbol_augmented)}:all_cov={coverage.all_derivative_coverage_share}")
    augmented_dataset_path = output / "r54_0a_derivatives_recent_window_feature_dataset.csv"
    manifest_path = output / "r54_0a_derivative_fetch_manifest.csv"
    coverage_path = output / "r54_0a_derivative_coverage_by_symbol.csv"
    feature_dictionary_path = output / "r54_0a_feature_dictionary.json"
    report_path = output / "r54_0a_public_derivatives_history_coverage_remediation_report.json"
    _write_csv(augmented_dataset_path, augmented_rows)
    _write_csv(manifest_path, manifest_rows)
    _write_csv(coverage_path, coverage_rows)
    _write_json(feature_dictionary_path, _feature_dictionary())
    report = _make_report(source_r53_report, source_r54_report, recent_rows, augmented_rows, manifest_rows, coverage_rows, recent_rows_per_symbol, output, report_path, augmented_dataset_path, manifest_path, coverage_path, feature_dictionary_path)
    _write_json(report_path, report)
    return report


def run_offline_fixture(output_dir: str | Path = "memory/public_derivatives_history_coverage_remediation_r54_0a_fixture") -> R54AReport:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    source_rows: List[Dict[str, str]] = []
    start_ms = 1_700_000_000_000
    for symbol in DEFAULT_SYMBOLS:
        for i in range(720):
            close = 100.0 + i * 0.02
            source_rows.append({
                "symbol": symbol,
                "interval": "1h",
                "row_index": str(i),
                "open_time_ms": str(start_ms + i * ONE_HOUR_MS),
                "close_time_ms": str(start_ms + (i + 1) * ONE_HOUR_MS - 1),
                "close": str(close),
                "long_label": "1" if i % 5 == 0 else "-1",
                "short_label": "1" if i % 7 == 0 else "-1",
                "long_net_r": "0.4",
                "short_net_r": "-0.2",
            })
    grouped = _group_by_symbol(source_rows)
    augmented_rows: List[Dict[str, Any]] = []
    coverage_rows: List[DerivativeCoverageRow] = []
    manifest_rows: List[DerivativeFetchManifestRow] = []
    for symbol, rows in grouped.items():
        funding = [DerivativePoint(symbol, "fundingRate", start_ms + i * 8 * ONE_HOUR_MS, 0.0001 * ((i % 5) - 2)) for i in range(100)]
        oi = [DerivativePoint(symbol, "openInterestHist", start_ms + i * ONE_HOUR_MS, 1_000_000 + i * 1000, 1000 + i) for i in range(720)]
        ls = [DerivativePoint(symbol, "globalLongShortAccountRatio", start_ms + i * ONE_HOUR_MS, 1.0 + (i % 10) / 10.0, 0.55, 0.45) for i in range(720)]
        taker = [DerivativePoint(symbol, "takerlongshortRatio", start_ms + i * ONE_HOUR_MS, 0.45 + (i % 20) / 100.0, 1.0) for i in range(720)]
        symbol_aug, cov = _augment_symbol_rows(rows, funding, oi, ls, taker)
        augmented_rows.extend(symbol_aug)
        coverage_rows.append(cov)
        for endpoint, points in [("fundingRate", funding), ("openInterestHist", oi), ("globalLongShortAccountRatio", ls), ("takerlongshortRatio", taker)]:
            manifest_rows.append(DerivativeFetchManifestRow(symbol, endpoint, _iso(start_ms), _iso(start_ms + 719 * ONE_HOUR_MS), len(points), 2, 2, 0, True, "OFFLINE_FIXTURE"))
    source_r53_report = {"dataset_contract_passed": True}
    source_r54_report = {"next_step_allowed": "R54_0A_PUBLIC_DERIVATIVES_HISTORY_COVERAGE_REMEDIATION_NO_ACTIVATION"}
    augmented_dataset_path = output / "r54_0a_derivatives_recent_window_feature_dataset.csv"
    manifest_path = output / "r54_0a_derivative_fetch_manifest.csv"
    coverage_path = output / "r54_0a_derivative_coverage_by_symbol.csv"
    feature_dictionary_path = output / "r54_0a_feature_dictionary.json"
    report_path = output / "r54_0a_public_derivatives_history_coverage_remediation_report.json"
    _write_csv(augmented_dataset_path, augmented_rows)
    _write_csv(manifest_path, manifest_rows)
    _write_csv(coverage_path, coverage_rows)
    _write_json(feature_dictionary_path, _feature_dictionary())
    report = _make_report(source_r53_report, source_r54_report, source_rows, augmented_rows, manifest_rows, coverage_rows, DEFAULT_RECENT_ROWS_PER_SYMBOL, output, report_path, augmented_dataset_path, manifest_path, coverage_path, feature_dictionary_path)
    _write_json(report_path, report)
    return report


def main(argv: Optional[Sequence[str]] = None) -> R54AReport:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-report", default=str(R53_REPORT_PATH))
    parser.add_argument("--source-feature-dataset", default=str(R53_FEATURE_DATASET_PATH))
    parser.add_argument("--source-r54-report", default=str(R54_REPORT_PATH))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--recent-rows-per-symbol", type=int, default=DEFAULT_RECENT_ROWS_PER_SYMBOL)
    parser.add_argument("--sleep-seconds", type=float, default=0.02)
    args = parser.parse_args(argv)
    output = Path(args.output_dir)
    if args.overwrite_output and output.exists():
        for child in output.glob("*"):
            if child.is_file():
                child.unlink()
    recent_rows = SMOKE_RECENT_ROWS_PER_SYMBOL if args.smoke else args.recent_rows_per_symbol
    report = run_public_derivatives_history_coverage_remediation(
        source_report_path=args.source_report,
        source_feature_dataset_path=args.source_feature_dataset,
        source_r54_report_path=args.source_r54_report,
        output_dir=output,
        recent_rows_per_symbol=recent_rows,
        progress=args.progress,
        sleep_seconds=args.sleep_seconds,
    )
    print(f"r54_0a_status={report.r54_0a_status}")
    print(f"r54_0a_decision={report.r54_0a_decision}")
    print(f"version={report.version}")
    print(f"source_r53_0_report_loaded={report.source_r53_0_report_loaded}")
    print(f"source_r53_0_dataset_contract_passed={report.source_r53_0_dataset_contract_passed}")
    print(f"source_r54_0_report_loaded={report.source_r54_0_report_loaded}")
    print(f"source_r54_0_coverage_remediation_required={report.source_r54_0_coverage_remediation_required}")
    print(f"recent_rows_per_symbol={report.recent_rows_per_symbol}")
    print(f"source_recent_row_count={report.source_recent_row_count}")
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
