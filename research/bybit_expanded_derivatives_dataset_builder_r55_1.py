
"""
AlSultanBot r55.1 - Bybit Expanded Derivatives Dataset Builder / No Activation.

Purpose:
    Join the approved r53.0 1h label-first Binance OHLCV feature dataset with the
    approved r55.0 Bybit public derivatives history adapter outputs. This step creates
    a larger research dataset with free derivatives-positioning features before any
    attribution, candidate construction, OOS validation, runtime publish, or trading.

Inputs:
    - memory/label_first_signal_quality_rebuild_r53_0/r53_0_label_first_feature_dataset.csv
    - memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_open_interest_1h.csv
    - memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_account_ratio_1h.csv
    - memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_funding_rate.csv

Boundaries:
    - Local file join only; no network requests.
    - No API key, private endpoints, signed requests, account endpoints, or orders.
    - No candidate selection, OOS validation, paper trading, runtime publish, or live trading.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math
import statistics

VERSION = "0.45.7.55-r55.1"
STEP_NAME = "Bybit Expanded Derivatives Dataset Builder / No Activation"
DEFAULT_R53_SOURCE_DIR = Path("memory/label_first_signal_quality_rebuild_r53_0")
DEFAULT_R55_SOURCE_DIR = Path("memory/bybit_public_derivatives_historical_data_adapter_r55_0")
DEFAULT_OUTPUT_DIR = Path("memory/bybit_expanded_derivatives_dataset_builder_r55_1")
MIN_AUGMENTED_ROWS_TOTAL = 50_000
MIN_AUGMENTED_ROWS_PER_SYMBOL = 4_000
MIN_REQUIRED_USABLE_SYMBOLS = 6
MIN_ALL_DERIVATIVE_COVERAGE_SHARE = 0.85
FUNDING_MAX_STALENESS_MS = 12 * 60 * 60 * 1000
ROLLING_WINDOW = 30

R53_REPORT = "r53_0_label_first_signal_quality_rebuild_report.json"
R53_FEATURES = "r53_0_label_first_feature_dataset.csv"
R55_REPORT = "r55_0_bybit_public_derivatives_historical_data_adapter_report.json"
R55_OI = "r55_0_bybit_open_interest_1h.csv"
R55_ACCOUNT = "r55_0_bybit_account_ratio_1h.csv"
R55_FUNDING = "r55_0_bybit_funding_rate.csv"


@dataclass(frozen=True)
class CoverageRow:
    symbol: str
    source_feature_rows: int
    rows_with_open_interest: int
    rows_with_account_ratio: int
    rows_with_funding: int
    rows_with_all_derivatives: int
    open_interest_coverage_share: float
    account_ratio_coverage_share: float
    funding_coverage_share: float
    all_derivative_coverage_share: float
    symbol_dataset_contract_passed: bool


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        val = float(value)
        if math.isnan(val) or math.isinf(val):
            return default
        return val
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _round(value: float, digits: int = 8) -> float:
    try:
        if math.isnan(value) or math.isinf(value):
            return 0.0
        return round(float(value), digits)
    except Exception:
        return 0.0


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fields), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def _write_json(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def _coverage(numerator: int, denominator: int) -> float:
    return _round(min(1.0, numerator / denominator), 8) if denominator else 0.0


def _group_by_symbol(rows: Sequence[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        sym = str(row.get("symbol", "")).upper()
        if sym:
            grouped.setdefault(sym, []).append(row)
    for sym in grouped:
        grouped[sym].sort(key=lambda r: _safe_int(r.get("timestamp_ms", r.get("open_time_ms", 0))))
    return grouped


def _index_hourly(rows: Sequence[Dict[str, str]], value_fields: Sequence[str]) -> Dict[Tuple[str, int], Dict[str, float]]:
    out: Dict[Tuple[str, int], Dict[str, float]] = {}
    for row in rows:
        symbol = str(row.get("symbol", "")).upper()
        ts = _safe_int(row.get("timestamp_ms"))
        if not symbol or not ts:
            continue
        out[(symbol, ts)] = {field: _safe_float(row.get(field)) for field in value_fields}
    return out


def _funding_by_symbol(rows: Sequence[Dict[str, str]]) -> Dict[str, List[Tuple[int, float]]]:
    grouped: Dict[str, List[Tuple[int, float]]] = {}
    for row in rows:
        symbol = str(row.get("symbol", "")).upper()
        ts = _safe_int(row.get("timestamp_ms"))
        if not symbol or not ts:
            continue
        grouped.setdefault(symbol, []).append((ts, _safe_float(row.get("funding_rate"))))
    for symbol in grouped:
        grouped[symbol].sort(key=lambda x: x[0])
    return grouped


def _last_funding_before(funding_series: Sequence[Tuple[int, float]], ts: int) -> Tuple[float, int, bool]:
    # funding is 8h cadence; a linear scan pointer would be faster, but this is small enough
    best_ts = 0
    best_rate = 0.0
    for fts, rate in funding_series:
        if fts <= ts:
            best_ts = fts
            best_rate = rate
        else:
            break
    if not best_ts:
        return 0.0, 0, False
    stale = ts - best_ts > FUNDING_MAX_STALENESS_MS
    return best_rate, best_ts, not stale


def _zscore(values: Sequence[float], value: float) -> float:
    clean = [v for v in values if not math.isnan(v) and not math.isinf(v)]
    if len(clean) < 5:
        return 0.0
    mean = statistics.fmean(clean)
    stdev = statistics.pstdev(clean)
    if stdev <= 0:
        return 0.0
    return _round((value - mean) / stdev, 8)


def _build_symbol_augmented_rows(
    symbol: str,
    feature_rows: List[Dict[str, str]],
    oi_index: Dict[Tuple[str, int], Dict[str, float]],
    account_index: Dict[Tuple[str, int], Dict[str, float]],
    funding_series: Sequence[Tuple[int, float]],
) -> Tuple[List[Dict[str, Any]], CoverageRow]:
    feature_rows = sorted(feature_rows, key=lambda r: _safe_int(r.get("open_time_ms", r.get("timestamp_ms", 0))))
    augmented: List[Dict[str, Any]] = []
    oi_history: List[float] = []
    oi_change_history: List[float] = []
    account_history: List[float] = []
    funding_history: List[float] = []
    previous_oi: Optional[float] = None
    previous_close: Optional[float] = None
    rows_with_oi = rows_with_account = rows_with_funding = rows_with_all = 0

    for src in feature_rows:
        ts = _safe_int(src.get("open_time_ms", src.get("timestamp_ms", 0)))
        close = _safe_float(src.get("close"))
        oi_vals = oi_index.get((symbol, ts), {})
        account_vals = account_index.get((symbol, ts), {})
        funding_rate, funding_ts, funding_ok = _last_funding_before(funding_series, ts)
        oi = _safe_float(oi_vals.get("open_interest"), default=0.0)
        long_account_ratio = _safe_float(account_vals.get("long_account_ratio"), default=0.0)
        short_account_ratio = _safe_float(account_vals.get("short_account_ratio"), default=0.0)
        long_short_account_ratio = _safe_float(account_vals.get("long_short_account_ratio"), default=0.0)
        has_oi = oi > 0.0
        has_account = long_account_ratio > 0.0 or short_account_ratio > 0.0 or long_short_account_ratio > 0.0
        has_funding = funding_ok
        if has_oi:
            rows_with_oi += 1
        if has_account:
            rows_with_account += 1
        if has_funding:
            rows_with_funding += 1
        if has_oi and has_account and has_funding:
            rows_with_all += 1

        oi_change_pct_1h = 0.0
        if previous_oi and previous_oi > 0 and has_oi:
            oi_change_pct_1h = _round((oi - previous_oi) / previous_oi * 100.0, 8)
        close_return_pct_1h = 0.0
        if previous_close and previous_close > 0 and close > 0:
            close_return_pct_1h = _round((close - previous_close) / previous_close * 100.0, 8)
        oi_price_divergence = "NEUTRAL"
        if oi_change_pct_1h > 0 and close_return_pct_1h < 0:
            oi_price_divergence = "OI_UP_PRICE_DOWN"
        elif oi_change_pct_1h > 0 and close_return_pct_1h > 0:
            oi_price_divergence = "OI_UP_PRICE_UP"
        elif oi_change_pct_1h < 0 and close_return_pct_1h > 0:
            oi_price_divergence = "OI_DOWN_PRICE_UP"
        elif oi_change_pct_1h < 0 and close_return_pct_1h < 0:
            oi_price_divergence = "OI_DOWN_PRICE_DOWN"

        oi_zscore_30 = _zscore(oi_history[-ROLLING_WINDOW:], oi) if has_oi else 0.0
        oi_change_zscore_30 = _zscore(oi_change_history[-ROLLING_WINDOW:], oi_change_pct_1h) if has_oi else 0.0
        account_ratio_zscore_30 = _zscore(account_history[-ROLLING_WINDOW:], long_short_account_ratio) if has_account else 0.0
        funding_zscore_30 = _zscore(funding_history[-ROLLING_WINDOW:], funding_rate) if has_funding else 0.0
        crowded_long_flag = bool(long_short_account_ratio >= 1.8)
        crowded_short_flag = bool(0 < long_short_account_ratio <= 0.7)
        funding_extreme_positive_flag = bool(funding_rate >= 0.001)
        funding_extreme_negative_flag = bool(funding_rate <= -0.001)

        row = dict(src)
        row.update({
            "bybit_oi": _round(oi),
            "bybit_oi_change_pct_1h": _round(oi_change_pct_1h),
            "bybit_oi_zscore_30": _round(oi_zscore_30),
            "bybit_oi_change_zscore_30": _round(oi_change_zscore_30),
            "bybit_oi_price_divergence": oi_price_divergence,
            "bybit_long_account_ratio": _round(long_account_ratio),
            "bybit_short_account_ratio": _round(short_account_ratio),
            "bybit_long_short_account_ratio": _round(long_short_account_ratio),
            "bybit_account_ratio_zscore_30": _round(account_ratio_zscore_30),
            "bybit_crowded_long_flag": int(crowded_long_flag),
            "bybit_crowded_short_flag": int(crowded_short_flag),
            "bybit_funding_rate_8h": _round(funding_rate),
            "bybit_funding_timestamp_ms": funding_ts,
            "bybit_funding_zscore_30": _round(funding_zscore_30),
            "bybit_funding_extreme_positive_flag": int(funding_extreme_positive_flag),
            "bybit_funding_extreme_negative_flag": int(funding_extreme_negative_flag),
            "bybit_has_open_interest": int(has_oi),
            "bybit_has_account_ratio": int(has_account),
            "bybit_has_funding": int(has_funding),
            "bybit_all_derivatives_available": int(has_oi and has_account and has_funding),
            "source_derivatives_exchange": "BYBIT_PUBLIC_LINEAR",
        })
        augmented.append(row)

        if has_oi:
            oi_history.append(oi)
            oi_change_history.append(oi_change_pct_1h)
            previous_oi = oi
        if has_account:
            account_history.append(long_short_account_ratio)
        if has_funding:
            funding_history.append(funding_rate)
        if close > 0:
            previous_close = close

    total = len(feature_rows)
    cov = CoverageRow(
        symbol=symbol,
        source_feature_rows=total,
        rows_with_open_interest=rows_with_oi,
        rows_with_account_ratio=rows_with_account,
        rows_with_funding=rows_with_funding,
        rows_with_all_derivatives=rows_with_all,
        open_interest_coverage_share=_coverage(rows_with_oi, total),
        account_ratio_coverage_share=_coverage(rows_with_account, total),
        funding_coverage_share=_coverage(rows_with_funding, total),
        all_derivative_coverage_share=_coverage(rows_with_all, total),
        symbol_dataset_contract_passed=(total >= MIN_AUGMENTED_ROWS_PER_SYMBOL and _coverage(rows_with_all, total) >= MIN_ALL_DERIVATIVE_COVERAGE_SHARE),
    )
    return augmented, cov


def run_bybit_expanded_derivatives_dataset_builder(
    *,
    r53_source_dir: Path = DEFAULT_R53_SOURCE_DIR,
    r55_source_dir: Path = DEFAULT_R55_SOURCE_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "r55_1_bybit_expanded_derivatives_dataset_builder_report.json"
    if report_path.exists() and not overwrite_output:
        return _read_json(report_path)

    r53_report = _read_json(r53_source_dir / R53_REPORT)
    r55_report = _read_json(r55_source_dir / R55_REPORT)
    source_r53_report_loaded = bool(r53_report)
    source_r55_report_loaded = bool(r55_report)
    source_r53_dataset_contract_passed = bool(r53_report.get("dataset_contract_passed"))
    source_r55_adapter_contract_passed = bool(r55_report.get("source_adapter_contract_passed"))

    feature_rows = _read_csv(r53_source_dir / R53_FEATURES)
    oi_rows = _read_csv(r55_source_dir / R55_OI)
    account_rows = _read_csv(r55_source_dir / R55_ACCOUNT)
    funding_rows = _read_csv(r55_source_dir / R55_FUNDING)

    oi_index = _index_hourly(oi_rows, ["open_interest"])
    account_index = _index_hourly(account_rows, ["long_account_ratio", "short_account_ratio", "long_short_account_ratio"])
    funding_index = _funding_by_symbol(funding_rows)
    grouped_features = _group_by_symbol(feature_rows)

    augmented_rows: List[Dict[str, Any]] = []
    coverage_rows: List[CoverageRow] = []
    for symbol, rows in sorted(grouped_features.items()):
        symbol_augmented, symbol_cov = _build_symbol_augmented_rows(
            symbol=symbol,
            feature_rows=rows,
            oi_index=oi_index,
            account_index=account_index,
            funding_series=funding_index.get(symbol, []),
        )
        augmented_rows.extend(symbol_augmented)
        coverage_rows.append(symbol_cov)
        if progress:
            print(
                "r55_1_progress=augmented_bybit_derivative_rows:"
                f"{symbol}:{len(symbol_augmented)}:all_cov={symbol_cov.all_derivative_coverage_share}"
            )

    source_feature_count = len(feature_rows)
    augmented_count = len(augmented_rows)
    usable_symbol_count = sum(1 for row in coverage_rows if row.symbol_dataset_contract_passed)
    all_derivative_rows = sum(row.rows_with_all_derivatives for row in coverage_rows)
    oi_rows_available = sum(row.rows_with_open_interest for row in coverage_rows)
    account_rows_available = sum(row.rows_with_account_ratio for row in coverage_rows)
    funding_rows_available = sum(row.rows_with_funding for row in coverage_rows)
    all_derivative_coverage_share = _coverage(all_derivative_rows, max(1, source_feature_count))
    oi_coverage_share = _coverage(oi_rows_available, max(1, source_feature_count))
    account_coverage_share = _coverage(account_rows_available, max(1, source_feature_count))
    funding_coverage_share = _coverage(funding_rows_available, max(1, source_feature_count))

    dataset_contract_passed = (
        source_r53_dataset_contract_passed
        and source_r55_adapter_contract_passed
        and augmented_count >= MIN_AUGMENTED_ROWS_TOTAL
        and usable_symbol_count >= MIN_REQUIRED_USABLE_SYMBOLS
        and all_derivative_coverage_share >= MIN_ALL_DERIVATIVE_COVERAGE_SHARE
    )
    blockers: List[str] = []
    if not source_r53_report_loaded:
        blockers.append("R53_0_REPORT_NOT_LOADED")
    if not source_r53_dataset_contract_passed:
        blockers.append("R53_0_DATASET_CONTRACT_NOT_PASSED")
    if not source_r55_report_loaded:
        blockers.append("R55_0_REPORT_NOT_LOADED")
    if not source_r55_adapter_contract_passed:
        blockers.append("R55_0_ADAPTER_CONTRACT_NOT_PASSED")
    if augmented_count < MIN_AUGMENTED_ROWS_TOTAL:
        blockers.append("BYBIT_AUGMENTED_ROW_COUNT_BELOW_GATE")
    if usable_symbol_count < MIN_REQUIRED_USABLE_SYMBOLS:
        blockers.append("BYBIT_USABLE_SYMBOL_COUNT_BELOW_GATE")
    if all_derivative_coverage_share < MIN_ALL_DERIVATIVE_COVERAGE_SHARE:
        blockers.append("BYBIT_DERIVATIVE_COVERAGE_BELOW_GATE")

    next_step_allowed = (
        "R55_2_BYBIT_DERIVATIVES_FEATURE_ATTRIBUTION_NO_ACTIVATION"
        if dataset_contract_passed
        else "R55_1A_BYBIT_DATASET_ALIGNMENT_REMEDIATION_NO_ACTIVATION"
    )
    decision = (
        "BYBIT_EXPANDED_DERIVATIVES_DATASET_READY_FOR_ATTRIBUTION_NO_ACTIVATION"
        if dataset_contract_passed
        else "BYBIT_EXPANDED_DERIVATIVES_DATASET_HELD_FOR_ALIGNMENT_REMEDIATION_NO_ACTIVATION"
    )

    fields: List[str] = []
    for row in augmented_rows[:1]:
        fields = list(row.keys())
    if not fields:
        fields = ["symbol", "open_time_ms"]
    dataset_path = output_dir / "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
    _write_csv(dataset_path, augmented_rows, fields)
    coverage_path = output_dir / "r55_1_bybit_derivative_coverage_by_symbol.csv"
    _write_csv(coverage_path, [asdict(row) for row in coverage_rows], list(asdict(coverage_rows[0]).keys()) if coverage_rows else ["symbol"])
    dictionary_path = output_dir / "r55_1_bybit_feature_dictionary.json"
    _write_json(dictionary_path, {
        "version": VERSION,
        "source": "Bybit public derivatives history joined to r53.0 Binance 1h label-first dataset",
        "features": {
            "bybit_oi": "Bybit linear futures open interest at the aligned 1h timestamp.",
            "bybit_oi_change_pct_1h": "1h percent change in Bybit open interest.",
            "bybit_oi_zscore_30": "Rolling 30-observation z-score of Bybit open interest.",
            "bybit_oi_change_zscore_30": "Rolling z-score of 1h open-interest change.",
            "bybit_oi_price_divergence": "Categorical price/OI divergence state.",
            "bybit_long_short_account_ratio": "Bybit long/short account ratio.",
            "bybit_account_ratio_zscore_30": "Rolling z-score of long/short account ratio.",
            "bybit_crowded_long_flag": "1 when long/short account ratio >= 1.8.",
            "bybit_crowded_short_flag": "1 when 0 < long/short account ratio <= 0.7.",
            "bybit_funding_rate_8h": "Most recent Bybit funding rate forward-filled into the 1h row.",
            "bybit_funding_zscore_30": "Rolling z-score of Bybit funding rate.",
        },
        "labels_preserved_from_r53_0": True,
        "candidate_selected": False,
        "walk_forward_validation_used": False,
    })

    report = {
        "r55_1_status": "BYBIT_EXPANDED_DERIVATIVES_DATASET_BUILDER_COMPLETED",
        "r55_1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "source_r53_report_loaded": source_r53_report_loaded,
        "source_r53_dataset_contract_passed": source_r53_dataset_contract_passed,
        "source_r55_report_loaded": source_r55_report_loaded,
        "source_r55_adapter_contract_passed": source_r55_adapter_contract_passed,
        "source_feature_row_count": source_feature_count,
        "augmented_feature_row_count": augmented_count,
        "usable_symbol_count": usable_symbol_count,
        "open_interest_coverage_share": oi_coverage_share,
        "account_ratio_coverage_share": account_coverage_share,
        "funding_coverage_share": funding_coverage_share,
        "all_derivative_coverage_share": all_derivative_coverage_share,
        "dataset_contract_passed": dataset_contract_passed,
        "label_first_dataset_preserved": True,
        "bybit_derivatives_features_added": True,
        "candidate_selected": False,
        "oos_validation_used": False,
        "walk_forward_validation_used": False,
        "parameter_tuning_on_oos": False,
        "public_network_requests_executed": False,
        "network_used": False,
        "api_key_required": False,
        "api_key_loaded": False,
        "api_key_persisted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "paper_start_allowed": False,
        "paper_order_created": False,
        "real_order_created": False,
        "real_order_request_created": False,
        "runtime_parameters_published": False,
        "live_trading": False,
        "next_step_allowed": next_step_allowed,
        "blocker_summary": blockers,
        "output_files": {
            "report": str(report_path),
            "dataset": str(dataset_path),
            "coverage_by_symbol": str(coverage_path),
            "feature_dictionary": str(dictionary_path),
        },
    }
    _write_json(report_path, report)
    if progress:
        print(f"r55_1_status={report['r55_1_status']}")
        print(f"r55_1_decision={report['r55_1_decision']}")
        for key in [
            "version", "source_r53_report_loaded", "source_r53_dataset_contract_passed",
            "source_r55_report_loaded", "source_r55_adapter_contract_passed", "source_feature_row_count",
            "augmented_feature_row_count", "usable_symbol_count", "open_interest_coverage_share",
            "account_ratio_coverage_share", "funding_coverage_share", "all_derivative_coverage_share",
            "dataset_contract_passed", "next_step_allowed", "paper_start_allowed", "real_order_created",
            "runtime_parameters_published",
        ]:
            print(f"{key}={report[key]}")
        print(f"blocker_summary={report['blocker_summary']}")
    return report


def run_default_bybit_expanded_derivatives_dataset_builder() -> Dict[str, Any]:
    return run_bybit_expanded_derivatives_dataset_builder(overwrite_output=True, progress=True)


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r53-source-dir", default=str(DEFAULT_R53_SOURCE_DIR))
    parser.add_argument("--r55-source-dir", default=str(DEFAULT_R55_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    return run_bybit_expanded_derivatives_dataset_builder(
        r53_source_dir=Path(args.r53_source_dir),
        r55_source_dir=Path(args.r55_source_dir),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
