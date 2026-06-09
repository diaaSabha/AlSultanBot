"""
AlSultanBot r48.9-r8-r2 — Extended Institutional Event Tape Builder
Version: 0.45.7.48-r48.9-r8-r2

Purpose:
- Build a deep trade-level event tape using paginated Binance public aggTrades.
- Rebuild event-time information bars from the extended tape.
- Enforce coverage contracts before ATR geometry on information bars is allowed.

Hard exclusions:
- No replay validation.
- No runtime parameter publishing.
- No paper start.
- No paper or real orders.
- No entry, exit, XGB, sizing, or symbol-filter changes.
- No klines/timeframe sources inside the engine.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import csv
import json
import math
import time

from research.institutional_event_time_bars import (
    InformationBarConfig,
    Trade,
    BANNED_KLINE_COLUMNS,
    DEFAULT_OUTPUT_DIR as R8R1_OUTPUT_DIR,
    build_all_information_bars,
    build_fractional_diff_rows,
    csv_header,
    detect_banned_kline_columns,
    fractional_diff_diagnostics,
    load_trades_from_csv,
    report_print_keys as r8r1_report_print_keys,
    run_institutional_event_time_bars_rebuild,
    summarize_information_bars,
    validate_source_quality,
    write_trades_to_csv,
)

VERSION = "0.45.7.48-r48.9-r8-r2"
STEP_NAME = "Extended Institutional Event Tape Builder"
DEFAULT_OUTPUT_DIR = Path("memory/institutional_event_tape_extended_public")
DEFAULT_SOURCE_TRADES_PATH = DEFAULT_OUTPUT_DIR / "r48_9_r8_r2_extended_public_agg_trades.csv"
BINANCE_PUBLIC_AGG_TRADES_PATH = "/api/v3/aggTrades"

DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "LINKUSDT", "TRXUSDT",
]

SAFETY_FLAGS = {
    "public_data_only": True,
    "diagnostic_only": True,
    "extended_event_tape_only": True,
    "information_bar_engine_only": True,
    "replay_validation_executed": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "paper_start_suggested": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "no_parameter_changes": True,
    "no_parameter_tuning": True,
    "no_repair_applied": True,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "symbol_filtering_changed": False,
    "risk_engine_final_authority": True,
    "hedge_order_created": False,
    "short_order_created": False,
    "market_neutral_runtime_activated": False,
}


@dataclass(frozen=True)
class ExtendedTapeConfig:
    target_agg_trades_per_symbol: int = 25_000
    page_limit: int = 1_000
    max_pages_per_symbol: int = 30
    throttle_seconds: float = 0.05
    min_trades_per_symbol: int = 20_000
    min_information_bars_per_symbol_bar_type: int = 120
    min_total_information_bars: int = 6_000
    require_fractional_diff_warmup: bool = True
    target_tick_count: int = 75
    target_trade_count_for_calibration: int = 75
    adaptive_dollar_target_window: int = 75
    imbalance_initial_expected_ticks: int = 75
    imbalance_min_ticks: int = 15
    imbalance_max_ticks: int = 500
    fractional_diff_d: float = 0.45
    fractional_diff_threshold: float = 1e-2


@dataclass(frozen=True)
class PaginationResult:
    symbol: str
    requested_target_trades: int
    page_limit: int
    pages_requested: int
    pages_succeeded: int
    fetch_failure_count: int
    raw_rows_received: int
    unique_rows_kept: int
    duplicate_rows_removed: int
    min_agg_trade_id: Optional[int]
    max_agg_trade_id: Optional[int]
    min_timestamp_ms: Optional[int]
    max_timestamp_ms: Optional[int]
    pagination_direction: str
    completion_status: str
    failure_summary: str


@dataclass(frozen=True)
class CoverageRow:
    symbol: str
    bar_type: str
    trade_count_for_symbol: int
    information_bar_count: int
    min_information_bars_required: int
    coverage_passed: bool
    median_duration_ms: Optional[float]
    dollar_value_cv: Optional[float]
    volume_cv: Optional[float]
    duration_cv: Optional[float]
    return_variance_stability: Optional[float]
    event_density_stability: Optional[float]
    coverage_failure_summary: str


@dataclass(frozen=True)
class R9ReadinessContractRow:
    check_name: str
    passed: bool
    observed_value: object
    required_value: object
    failure_summary: str = ""


def _round(value: Optional[float], ndigits: int = 10) -> Optional[float]:
    if value is None:
        return None
    try:
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, ndigits)
    except Exception:
        return None


def _write_json(data: Dict[str, object], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)


def _write_dict_rows(rows: Sequence[Dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    if not fieldnames:
        fieldnames = ["empty"]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _write_dataclass_rows(rows: Sequence[object], path: Path) -> None:
    _write_dict_rows([asdict(row) for row in rows], path)


def _read_report(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _validate_no_kline_source_header(header: Sequence[str]) -> Tuple[bool, List[str]]:
    banned = detect_banned_kline_columns(header)
    return (not banned), banned


def deduplicate_trades(trades: Sequence[Trade]) -> Tuple[List[Trade], int]:
    seen: set[Tuple[str, int, int, float, float]] = set()
    out: List[Trade] = []
    duplicates = 0
    for t in sorted(trades, key=lambda x: (x.symbol, x.timestamp_ms, x.trade_id)):
        key = (t.symbol, t.trade_id, t.timestamp_ms, round(t.price, 12), round(t.quantity, 12))
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        out.append(t)
    return out, duplicates


def parse_binance_agg_trade_rows(symbol: str, payload: Sequence[Dict[str, object]]) -> List[Trade]:
    trades: List[Trade] = []
    for row in payload:
        trades.append(Trade(
            symbol=symbol.upper(),
            trade_id=int(row["a"]),
            timestamp_ms=int(row["T"]),
            price=float(row["p"]),
            quantity=float(row["q"]),
            is_buyer_maker=bool(row.get("m", False)),
        ))
    return trades


def fetch_paginated_agg_trades_for_symbol(
    symbol: str,
    fetch_page: Callable[[str, int, Optional[int]], Sequence[Dict[str, object]]],
    cfg: ExtendedTapeConfig,
    progress: bool = False,
) -> Tuple[List[Trade], PaginationResult]:
    """Fetch recent public aggTrades by walking aggregate trade IDs backward.

    Binance aggTrades supports fromId and returns rows at/after that ID. The first
    request without fromId obtains the latest page. Subsequent requests use
    min_id - page_limit to retrieve the preceding ID window. Rows are deduped.
    """
    collected: List[Trade] = []
    failures: List[str] = []
    pages_requested = 0
    pages_succeeded = 0
    raw_rows_received = 0
    next_from_id: Optional[int] = None
    seen_min_ids: set[int] = set()

    while len(deduplicate_trades(collected)[0]) < cfg.target_agg_trades_per_symbol:
        if pages_requested >= cfg.max_pages_per_symbol:
            break
        pages_requested += 1
        try:
            payload = list(fetch_page(symbol.upper(), cfg.page_limit, next_from_id))
            raw_rows_received += len(payload)
            if progress:
                fid = "latest" if next_from_id is None else str(next_from_id)
                print(f"fetching_public_aggTrades symbol={symbol.upper()} page={pages_requested} fromId={fid} limit={cfg.page_limit} rows={len(payload)}")
            if not payload:
                failures.append(f"{symbol}:EMPTY_PAGE:{pages_requested}")
                break
            got = parse_binance_agg_trade_rows(symbol, payload)
            collected.extend(got)
            pages_succeeded += 1
            min_id = min(t.trade_id for t in got)
            if min_id in seen_min_ids:
                failures.append(f"{symbol}:PAGINATION_STALLED_AT_ID:{min_id}")
                break
            seen_min_ids.add(min_id)
            if min_id <= 0:
                break
            next_from_id = max(0, min_id - cfg.page_limit)
            if cfg.throttle_seconds > 0:
                time.sleep(cfg.throttle_seconds)
        except Exception as exc:
            failures.append(f"{symbol}:{type(exc).__name__}:{exc}")
            break

    unique, duplicate_count = deduplicate_trades(collected)
    if len(unique) >= cfg.target_agg_trades_per_symbol:
        completion_status = "TARGET_REACHED"
        unique = unique[-cfg.target_agg_trades_per_symbol:]
    elif failures:
        completion_status = "PARTIAL_WITH_FAILURES"
    else:
        completion_status = "PARTIAL_MAX_PAGES_REACHED"

    ids = [t.trade_id for t in unique]
    times = [t.timestamp_ms for t in unique]
    result = PaginationResult(
        symbol=symbol.upper(),
        requested_target_trades=cfg.target_agg_trades_per_symbol,
        page_limit=cfg.page_limit,
        pages_requested=pages_requested,
        pages_succeeded=pages_succeeded,
        fetch_failure_count=len(failures),
        raw_rows_received=raw_rows_received,
        unique_rows_kept=len(unique),
        duplicate_rows_removed=duplicate_count,
        min_agg_trade_id=min(ids) if ids else None,
        max_agg_trade_id=max(ids) if ids else None,
        min_timestamp_ms=min(times) if times else None,
        max_timestamp_ms=max(times) if times else None,
        pagination_direction="RECENT_BACKWARD_BY_AGG_TRADE_ID",
        completion_status=completion_status,
        failure_summary=";".join(failures),
    )
    return unique, result


def build_information_bar_coverage_rows(
    trades: Sequence[Trade],
    bars_summary: Sequence[Dict[str, object]],
    cfg: ExtendedTapeConfig,
) -> List[CoverageRow]:
    trade_count_by_symbol: Dict[str, int] = {}
    for t in trades:
        trade_count_by_symbol[t.symbol] = trade_count_by_symbol.get(t.symbol, 0) + 1
    rows: List[CoverageRow] = []
    for row in bars_summary:
        symbol = str(row.get("symbol", ""))
        bar_type = str(row.get("bar_type", ""))
        bar_count = int(float(row.get("bar_count", 0) or 0))
        failures: List[str] = []
        if trade_count_by_symbol.get(symbol, 0) < cfg.min_trades_per_symbol:
            failures.append("INSUFFICIENT_TRADES_PER_SYMBOL")
        if bar_count < cfg.min_information_bars_per_symbol_bar_type:
            failures.append("INSUFFICIENT_INFORMATION_BARS_PER_SYMBOL_BAR_TYPE")
        rows.append(CoverageRow(
            symbol=symbol,
            bar_type=bar_type,
            trade_count_for_symbol=trade_count_by_symbol.get(symbol, 0),
            information_bar_count=bar_count,
            min_information_bars_required=cfg.min_information_bars_per_symbol_bar_type,
            coverage_passed=not failures,
            median_duration_ms=_round(row.get("median_duration_ms")),
            dollar_value_cv=_round(row.get("dollar_value_cv")),
            volume_cv=_round(row.get("volume_cv")),
            duration_cv=_round(row.get("duration_cv")),
            return_variance_stability=_round(row.get("return_variance_stability")),
            event_density_stability=_round(row.get("event_density_stability")),
            coverage_failure_summary=";".join(failures),
        ))
    return rows


def build_r9_readiness_contract(
    report: Dict[str, object],
    coverage_rows: Sequence[CoverageRow],
    pagination_rows: Sequence[PaginationResult],
    cfg: ExtendedTapeConfig,
) -> List[R9ReadinessContractRow]:
    source_trade_count = int(report.get("source_trade_count", 0) or 0)
    information_bar_count = int(report.get("information_bar_count", 0) or 0)
    coverage_failure_count = sum(1 for r in coverage_rows if not r.coverage_passed)
    pagination_failure_count = sum(r.fetch_failure_count for r in pagination_rows)
    fd_ready = int(report.get("fractional_diff_warmup_ready_count", 0) or 0)
    symbol_count = int(report.get("symbol_count", 0) or 0)
    required_trade_total = cfg.min_trades_per_symbol * max(symbol_count, 1)
    required_bar_types = {"tick", "volume", "dollar", "tick_imbalance", "volume_imbalance", "dollar_imbalance"}
    observed = set(report.get("observed_bar_types", []) or [])
    rows = [
        R9ReadinessContractRow("strict_kline_rejection_enforced", bool(report.get("strict_kline_rejection_enforced")), True, True, "" if report.get("strict_kline_rejection_enforced") else "KLINE_REJECTION_NOT_ENFORCED"),
        R9ReadinessContractRow("fixed_timeframe_klines_used_false", not bool(report.get("fixed_timeframe_klines_used")), False, False, "" if not report.get("fixed_timeframe_klines_used") else "FIXED_TIMEFRAME_KLINES_USED"),
        R9ReadinessContractRow("source_quality_contract_passed", bool(report.get("source_quality_contract_passed")), True, True, "" if report.get("source_quality_contract_passed") else "SOURCE_QUALITY_CONTRACT_FAILED"),
        R9ReadinessContractRow("pagination_fetch_failure_free", pagination_failure_count == 0, pagination_failure_count, 0, "" if pagination_failure_count == 0 else "PAGINATION_FETCH_FAILURES"),
        R9ReadinessContractRow("minimum_trade_rows_total", source_trade_count >= required_trade_total, source_trade_count, required_trade_total, "" if source_trade_count >= required_trade_total else "INSUFFICIENT_TOTAL_TRADE_ROWS"),
        R9ReadinessContractRow("all_required_bar_types_created", required_bar_types.issubset(observed), sorted(observed), sorted(required_bar_types), "" if required_bar_types.issubset(observed) else "MISSING_REQUIRED_INFORMATION_BAR_TYPES"),
        R9ReadinessContractRow("minimum_total_information_bars", information_bar_count >= cfg.min_total_information_bars, information_bar_count, cfg.min_total_information_bars, "" if information_bar_count >= cfg.min_total_information_bars else "INSUFFICIENT_TOTAL_INFORMATION_BARS"),
        R9ReadinessContractRow("per_symbol_bar_type_coverage", coverage_failure_count == 0, coverage_failure_count, 0, "" if coverage_failure_count == 0 else "PER_SYMBOL_BAR_TYPE_COVERAGE_FAILURES"),
        R9ReadinessContractRow("fractional_diff_warmup_ready", (fd_ready > 0 or not cfg.require_fractional_diff_warmup), fd_ready, ">0" if cfg.require_fractional_diff_warmup else "not_required", "" if (fd_ready > 0 or not cfg.require_fractional_diff_warmup) else "FRACTIONAL_DIFF_WARMUP_NOT_READY"),
        R9ReadinessContractRow("replay_validation_not_executed", not bool(report.get("replay_validation_executed")), False, False, "" if not report.get("replay_validation_executed") else "REPLAY_EXECUTED"),
        R9ReadinessContractRow("orders_not_created", not any(bool(report.get(k)) for k in ["paper_order_created", "real_order_created", "hedge_order_created", "short_order_created"]), False, False, "" if not any(bool(report.get(k)) for k in ["paper_order_created", "real_order_created", "hedge_order_created", "short_order_created"]) else "ORDER_CREATED"),
        R9ReadinessContractRow("runtime_publish_not_allowed", not bool(report.get("runtime_parameters_published")) and not bool(report.get("runtime_publish_allowed")), False, False, "" if (not report.get("runtime_parameters_published") and not report.get("runtime_publish_allowed")) else "RUNTIME_PUBLISH_OPEN"),
    ]
    return rows


def _alias_file(src: Path, dst: Path) -> None:
    if src.exists():
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")


def run_extended_event_tape_builder(
    trades: Sequence[Trade],
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    cfg: Optional[ExtendedTapeConfig] = None,
    overwrite_output: bool = False,
    network_used: bool = False,
    request_count: int = 0,
    successful_public_response_count: int = 0,
    fetch_failures: Optional[Sequence[str]] = None,
    pagination_rows: Optional[Sequence[PaginationResult]] = None,
    source_header: Optional[Sequence[str]] = None,
    source_trades_path: Path = DEFAULT_SOURCE_TRADES_PATH,
) -> Dict[str, object]:
    cfg = cfg or ExtendedTapeConfig()
    fetch_failures = list(fetch_failures or [])
    pagination_rows = list(pagination_rows or [])
    output_dir = Path(output_dir)
    if output_dir == R8R1_OUTPUT_DIR:
        raise ValueError("OUTPUT_DIR_REJECTED_TO_PREVENT_SAMPLE_OR_R8R1_OVERWRITE")
    if output_dir.exists() and overwrite_output:
        for item in output_dir.glob("*"):
            if item.is_file():
                item.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    ordered_trades, duplicates = deduplicate_trades(trades)
    source_header = list(source_header or [])
    if not source_header:
        source_header = ["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"]
    header_ok, banned = _validate_no_kline_source_header(source_header)
    if not header_ok:
        raise ValueError("KLINE_TIMEFRAME_SOURCE_REJECTED:" + ",".join(banned))

    source_trades_path.parent.mkdir(parents=True, exist_ok=True)
    write_trades_to_csv(ordered_trades, source_trades_path)

    info_cfg = InformationBarConfig(
        target_tick_count=cfg.target_tick_count,
        target_trade_count_for_calibration=cfg.target_trade_count_for_calibration,
        adaptive_dollar_target_window=cfg.adaptive_dollar_target_window,
        imbalance_initial_expected_ticks=cfg.imbalance_initial_expected_ticks,
        imbalance_min_ticks=cfg.imbalance_min_ticks,
        imbalance_max_ticks=cfg.imbalance_max_ticks,
        fractional_diff_d=cfg.fractional_diff_d,
        fractional_diff_threshold=cfg.fractional_diff_threshold,
    )
    base_report = run_institutional_event_time_bars_rebuild(
        ordered_trades,
        output_dir=output_dir,
        cfg=info_cfg,
        overwrite_output=False,
        network_used=network_used,
        request_count=request_count,
        successful_public_response_count=successful_public_response_count,
        fetch_failures=fetch_failures,
        source_header=source_header,
    )

    summary_path_r8r1 = output_dir / "r48_9_r8_r1_information_bar_summary.csv"
    summary_rows: List[Dict[str, object]] = []
    if summary_path_r8r1.exists():
        with summary_path_r8r1.open("r", encoding="utf-8", newline="") as f:
            summary_rows = list(csv.DictReader(f))

    coverage_rows = build_information_bar_coverage_rows(ordered_trades, summary_rows, cfg)
    readiness_rows = build_r9_readiness_contract(base_report, coverage_rows, pagination_rows, cfg)

    coverage_failure_count = sum(1 for r in coverage_rows if not r.coverage_passed)
    readiness_failure_count = sum(1 for r in readiness_rows if not r.passed)
    pagination_failure_count = sum(r.fetch_failure_count for r in pagination_rows)
    completion_failure_count = sum(1 for r in pagination_rows if r.completion_status != "TARGET_REACHED")
    r9_ready = readiness_failure_count == 0

    # Alias/copy r8-r1 outputs into r8-r2 names so downstream r9-r1 can consume the extended public tape without ambiguity.
    bars_path = output_dir / "r48_9_r8_r2_extended_information_bars.csv"
    summary_path = output_dir / "r48_9_r8_r2_extended_information_bar_summary.csv"
    fracdiff_path = output_dir / "r48_9_r8_r2_extended_fractional_diff_features.csv"
    fracdiff_diag_path = output_dir / "r48_9_r8_r2_extended_fractional_diff_diagnostics.csv"
    imbalance_diag_path = output_dir / "r48_9_r8_r2_extended_imbalance_bar_diagnostics.csv"
    _alias_file(output_dir / "r48_9_r8_r1_information_bars.csv", bars_path)
    _alias_file(output_dir / "r48_9_r8_r1_information_bar_summary.csv", summary_path)
    _alias_file(output_dir / "r48_9_r8_r1_fractional_diff_features.csv", fracdiff_path)
    _alias_file(output_dir / "r48_9_r8_r1_fractional_diff_diagnostics.csv", fracdiff_diag_path)
    _alias_file(output_dir / "r48_9_r8_r1_imbalance_bar_diagnostics.csv", imbalance_diag_path)

    pagination_path = output_dir / "r48_9_r8_r2_pagination_manifest.csv"
    coverage_path = output_dir / "r48_9_r8_r2_information_bar_coverage.csv"
    readiness_path = output_dir / "r48_9_r8_r2_r9_readiness_contract.csv"
    report_path = output_dir / "r48_9_r8_r2_extended_event_tape_report.json"
    _write_dataclass_rows(pagination_rows, pagination_path)
    _write_dataclass_rows(coverage_rows, coverage_path)
    _write_dataclass_rows(readiness_rows, readiness_path)

    blockers = []
    if duplicates:
        blockers.append("DUPLICATE_TRADES_REMOVED_REVIEW")
    if pagination_failure_count:
        blockers.append("PAGINATION_FETCH_FAILURES")
    if completion_failure_count:
        blockers.append("PAGINATION_TARGET_NOT_REACHED_FOR_ALL_SYMBOLS")
    if coverage_failure_count:
        blockers.append("INFORMATION_BAR_COVERAGE_CONTRACT_FAILED")
    if readiness_failure_count:
        blockers.append("R9_READINESS_CONTRACT_FAILED")
    if int(base_report.get("source_quality_failure_count", 0) or 0):
        blockers.append("SOURCE_QUALITY_CONTRACT_FAILED")
    if not ordered_trades:
        blockers.append("NO_EXTENDED_EVENT_TAPE_ROWS")

    report: Dict[str, object] = {
        **SAFETY_FLAGS,
        "step_name": STEP_NAME,
        "version": VERSION,
        "r48_9_r8_r2_status": "EXTENDED_INSTITUTIONAL_EVENT_TAPE_BUILDER_COMPLETED",
        "r48_9_r8_r2_decision": "EXTENDED_EVENT_TAPE_READY_FOR_R9_R1_ATR_GEOMETRY_NO_REPLAY" if r9_ready else "EXTENDED_EVENT_TAPE_REMEDIATION_REQUIRED_NO_REPLAY",
        "r48_9_r8_r2_passed": r9_ready,
        "r9_r1_atr_geometry_allowed_for_review": r9_ready,
        "replay_allowed": False,
        "paper_start_allowed": False,
        "strict_kline_rejection_enforced": True,
        "fixed_timeframe_klines_used": False,
        "kline_timeframe_dependency_removed": bool(base_report.get("kline_timeframe_dependency_removed")),
        "classic_timeframe_decision_clock_allowed": False,
        "sample_overwrite_prevention_enforced": True,
        "r8_r1_output_dir_protected": str(R8R1_OUTPUT_DIR),
        "extended_public_output_dir": str(output_dir),
        "source_trades_path": str(source_trades_path),
        "network_used": bool(network_used),
        "public_network_requests_executed": bool(network_used and request_count > 0),
        "public_endpoint_used": BINANCE_PUBLIC_AGG_TRADES_PATH if network_used else None,
        "request_count": request_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": len(fetch_failures) + pagination_failure_count,
        "fetch_failures": fetch_failures,
        "pagination_symbol_count": len(pagination_rows),
        "pagination_completion_failure_count": completion_failure_count,
        "pagination_fetch_failure_count": pagination_failure_count,
        "target_agg_trades_per_symbol": cfg.target_agg_trades_per_symbol,
        "page_limit": cfg.page_limit,
        "max_pages_per_symbol": cfg.max_pages_per_symbol,
        "min_trades_per_symbol_required": cfg.min_trades_per_symbol,
        "min_information_bars_per_symbol_bar_type_required": cfg.min_information_bars_per_symbol_bar_type,
        "min_total_information_bars_required": cfg.min_total_information_bars,
        "source_trade_count": len(ordered_trades),
        "duplicate_trades_removed": duplicates,
        "symbol_count": len({t.symbol for t in ordered_trades}),
        "information_bar_count": int(base_report.get("information_bar_count", 0) or 0),
        "bar_type_count": int(base_report.get("bar_type_count", 0) or 0),
        "observed_bar_types": base_report.get("observed_bar_types", []),
        "tick_bars_created": bool(base_report.get("tick_bars_created")),
        "volume_bars_created": bool(base_report.get("volume_bars_created")),
        "dollar_bars_created": bool(base_report.get("dollar_bars_created")),
        "tick_imbalance_bars_created": bool(base_report.get("tick_imbalance_bars_created")),
        "volume_imbalance_bars_created": bool(base_report.get("volume_imbalance_bars_created")),
        "dollar_imbalance_bars_created": bool(base_report.get("dollar_imbalance_bars_created")),
        "adaptive_dollar_target_per_symbol_created": bool(base_report.get("adaptive_dollar_target_per_symbol_created")),
        "information_bar_diagnostics_created": bool(base_report.get("information_bar_diagnostics_created")),
        "fractional_diff_d_grid_review_created": bool(base_report.get("fractional_diff_d_grid_review_created")),
        "fractional_diff_stationarity_proxy_created": bool(base_report.get("fractional_diff_stationarity_proxy_created")),
        "fractional_diff_memory_preservation_correlation_created": bool(base_report.get("fractional_diff_memory_preservation_correlation_created")),
        "fractional_diff_runtime_tuning_used": False,
        "fractional_diff_warmup_ready_count": int(base_report.get("fractional_diff_warmup_ready_count", 0) or 0),
        "imbalance_expected_ticks_created": bool(base_report.get("imbalance_expected_ticks_created")),
        "imbalance_threshold_drift_summary_created": bool(base_report.get("imbalance_threshold_drift_summary_created")),
        "source_quality_contract_passed": bool(base_report.get("source_quality_contract_passed")),
        "source_quality_failure_count": int(base_report.get("source_quality_failure_count", 0) or 0),
        "source_quality_failures": base_report.get("source_quality_failures", []),
        "timeframe_contract_failure_count": int(base_report.get("timeframe_contract_failure_count", 0) or 0),
        "coverage_row_count": len(coverage_rows),
        "coverage_failure_count": coverage_failure_count,
        "r9_readiness_check_count": len(readiness_rows),
        "r9_readiness_failure_count": readiness_failure_count,
        "output_dir": str(output_dir),
        "report_path": str(report_path),
        "pagination_manifest_path": str(pagination_path),
        "coverage_path": str(coverage_path),
        "readiness_contract_path": str(readiness_path),
        "bars_path": str(bars_path),
        "summary_path": str(summary_path),
        "fractional_diff_path": str(fracdiff_path),
        "fractional_diff_diagnostics_path": str(fracdiff_diag_path),
        "imbalance_bar_diagnostics_path": str(imbalance_diag_path),
        "base_r8_r1_report_path": str(output_dir / "r48_9_r8_r1_event_time_strict_report.json"),
        "blocker_summary": blockers,
    }
    _write_json(report, report_path)
    return report


def report_print_keys() -> List[str]:
    return [
        "r48_9_r8_r2_status",
        "r48_9_r8_r2_decision",
        "version",
        "strict_kline_rejection_enforced",
        "fixed_timeframe_klines_used",
        "kline_timeframe_dependency_removed",
        "sample_overwrite_prevention_enforced",
        "network_used",
        "public_network_requests_executed",
        "request_count",
        "successful_public_response_count",
        "fetch_failure_count",
        "target_agg_trades_per_symbol",
        "source_trade_count",
        "duplicate_trades_removed",
        "symbol_count",
        "information_bar_count",
        "bar_type_count",
        "adaptive_dollar_target_per_symbol_created",
        "fractional_diff_warmup_ready_count",
        "coverage_failure_count",
        "r9_readiness_failure_count",
        "r9_r1_atr_geometry_allowed_for_review",
        "replay_validation_executed",
        "runtime_parameters_published",
        "paper_order_created",
        "real_order_created",
        "hedge_order_created",
        "short_order_created",
        "paper_trading_started",
        "live_trading",
        "blocker_summary",
        "output_dir",
        "report_path",
        "pagination_manifest_path",
        "coverage_path",
        "readiness_contract_path",
    ]
