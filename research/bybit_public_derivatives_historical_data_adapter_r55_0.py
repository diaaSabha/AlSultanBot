"""
AlSultanBot r55.0 - Bybit Public Derivatives Historical Data Adapter / No Activation.

Purpose:
    Build a free public derivatives data adapter for Bybit V5 market endpoints before
    paying for CoinGlass. This step fetches/reviews historical public derivatives data
    only. It does not build a trading signal, does not select candidates, does not
    publish runtime parameters, and does not create paper or real orders.

Data sources:
    - GET /v5/market/open-interest          (1h open interest)
    - GET /v5/market/account-ratio          (1h long/short account ratio)
    - GET /v5/market/funding/history        (funding history, usually 8h cadence)

Boundaries:
    - No API key required or loaded.
    - No private endpoints, signed requests, account endpoints, order endpoints, or orders.
    - Research/offline data adapter only.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math
import time
import urllib.parse
import urllib.request

VERSION = "0.45.7.55-r55.0"
STEP_NAME = "Bybit Public Derivatives Historical Data Adapter / No Activation"
DEFAULT_OUTPUT_DIR = Path("memory/bybit_public_derivatives_historical_data_adapter_r55_0")
BYBIT_BASE_URL = "https://api.bybit.com"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT"
]
DEFAULT_TARGET_DAYS = 360
SMOKE_TARGET_DAYS = 7
OPEN_INTEREST_LIMIT = 200
ACCOUNT_RATIO_LIMIT = 500
FUNDING_LIMIT = 200
MIN_COVERAGE_RATIO_REVIEW = 0.80
REQUEST_SLEEP_SECONDS = 0.03

OPEN_INTEREST_ENDPOINT = "/v5/market/open-interest"
ACCOUNT_RATIO_ENDPOINT = "/v5/market/account-ratio"
FUNDING_ENDPOINT = "/v5/market/funding/history"


HttpGetter = Callable[[str, Dict[str, Any]], Dict[str, Any]]


@dataclass(frozen=True)
class FetchRecord:
    symbol: str
    source: str
    endpoint: str
    request_start_ms: int
    request_end_ms: int
    response_rows: int
    status: str
    error: str = ""


@dataclass(frozen=True)
class CoverageRecord:
    symbol: str
    open_interest_rows: int
    account_ratio_rows: int
    funding_rows: int
    target_oi_hourly_rows: int
    target_account_ratio_hourly_rows: int
    target_funding_rows: int
    open_interest_coverage: float
    account_ratio_coverage: float
    funding_coverage: float
    symbol_coverage_passed: bool


def _utc_now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def _align_hour_ms(ms: int) -> int:
    hour = 60 * 60 * 1000
    return (ms // hour) * hour


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _json_http_get(url: str, params: Dict[str, Any]) -> Dict[str, Any]:
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    full_url = f"{url}?{query}" if query else url
    req = urllib.request.Request(
        full_url,
        headers={
            "User-Agent": "AlSultanBot-r55-public-research-adapter/1.0",
            "Accept": "application/json",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = resp.read().decode("utf-8")
    return json.loads(payload)


def _call_bybit_public(
    endpoint: str,
    params: Dict[str, Any],
    *,
    http_getter: Optional[HttpGetter] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    getter = http_getter or _json_http_get
    url = BYBIT_BASE_URL + endpoint
    data = getter(url, params)
    if _safe_int(data.get("retCode"), -1) != 0:
        return [], f"retCode={data.get('retCode')} retMsg={data.get('retMsg')}"
    result = data.get("result") or {}
    rows = result.get("list") or []
    if not isinstance(rows, list):
        return [], "result.list_not_array"
    return rows, ""


def _window_ranges(start_ms: int, end_ms: int, step_hours: int) -> List[Tuple[int, int]]:
    step_ms = step_hours * 60 * 60 * 1000
    ranges = []
    cur = start_ms
    while cur < end_ms:
        nxt = min(cur + step_ms - 1, end_ms)
        ranges.append((cur, nxt))
        cur = nxt + 1
    return ranges


def _dedupe_by_timestamp(rows: Iterable[Dict[str, Any]], timestamp_key: str) -> List[Dict[str, Any]]:
    out: Dict[int, Dict[str, Any]] = {}
    for row in rows:
        ts = _safe_int(row.get(timestamp_key), -1)
        if ts >= 0:
            out[ts] = row
    return [out[k] for k in sorted(out)]


def fetch_open_interest_history(
    symbol: str,
    start_ms: int,
    end_ms: int,
    *,
    http_getter: Optional[HttpGetter] = None,
    progress: bool = False,
) -> Tuple[List[Dict[str, Any]], List[FetchRecord]]:
    all_rows: List[Dict[str, Any]] = []
    manifest: List[FetchRecord] = []
    for s, e in _window_ranges(start_ms, end_ms, OPEN_INTEREST_LIMIT):
        params = {
            "category": "linear",
            "symbol": symbol,
            "intervalTime": "1h",
            "startTime": s,
            "endTime": e,
            "limit": OPEN_INTEREST_LIMIT,
        }
        try:
            rows, err = _call_bybit_public(OPEN_INTEREST_ENDPOINT, params, http_getter=http_getter)
            status = "OK" if not err else "ERROR"
        except Exception as exc:  # pragma: no cover - network safety path
            rows, err, status = [], str(exc), "ERROR"
        normalized = []
        for row in rows:
            normalized.append({
                "symbol": symbol,
                "timestamp_ms": _safe_int(row.get("timestamp")),
                "open_interest": _safe_float(row.get("openInterest")),
                "source": "bybit_open_interest",
            })
        all_rows.extend(normalized)
        manifest.append(FetchRecord(symbol, "open_interest", OPEN_INTEREST_ENDPOINT, s, e, len(rows), status, err))
        if progress:
            print(f"r55_0_progress=fetched_bybit:{symbol}:open_interest:{len(rows)}:{status}")
        if http_getter is None:
            time.sleep(REQUEST_SLEEP_SECONDS)
    return _dedupe_by_timestamp(all_rows, "timestamp_ms"), manifest


def fetch_account_ratio_history(
    symbol: str,
    start_ms: int,
    end_ms: int,
    *,
    http_getter: Optional[HttpGetter] = None,
    progress: bool = False,
) -> Tuple[List[Dict[str, Any]], List[FetchRecord]]:
    all_rows: List[Dict[str, Any]] = []
    manifest: List[FetchRecord] = []
    for s, e in _window_ranges(start_ms, end_ms, ACCOUNT_RATIO_LIMIT):
        params = {
            "category": "linear",
            "symbol": symbol,
            "period": "1h",
            "startTime": s,
            "endTime": e,
            "limit": ACCOUNT_RATIO_LIMIT,
        }
        try:
            rows, err = _call_bybit_public(ACCOUNT_RATIO_ENDPOINT, params, http_getter=http_getter)
            status = "OK" if not err else "ERROR"
        except Exception as exc:  # pragma: no cover
            rows, err, status = [], str(exc), "ERROR"
        normalized = []
        for row in rows:
            buy = _safe_float(row.get("buyRatio"))
            sell = _safe_float(row.get("sellRatio"))
            ratio = buy / sell if sell else 0.0
            normalized.append({
                "symbol": symbol,
                "timestamp_ms": _safe_int(row.get("timestamp")),
                "long_account_ratio": buy,
                "short_account_ratio": sell,
                "long_short_account_ratio": ratio,
                "source": "bybit_account_ratio",
            })
        all_rows.extend(normalized)
        manifest.append(FetchRecord(symbol, "account_ratio", ACCOUNT_RATIO_ENDPOINT, s, e, len(rows), status, err))
        if progress:
            print(f"r55_0_progress=fetched_bybit:{symbol}:account_ratio:{len(rows)}:{status}")
        if http_getter is None:
            time.sleep(REQUEST_SLEEP_SECONDS)
    return _dedupe_by_timestamp(all_rows, "timestamp_ms"), manifest


def fetch_funding_history(
    symbol: str,
    start_ms: int,
    end_ms: int,
    *,
    http_getter: Optional[HttpGetter] = None,
    progress: bool = False,
) -> Tuple[List[Dict[str, Any]], List[FetchRecord]]:
    # Bybit funding is usually 8h; this chunk covers up to 200 funding events.
    chunk_hours = FUNDING_LIMIT * 8
    all_rows: List[Dict[str, Any]] = []
    manifest: List[FetchRecord] = []
    for s, e in _window_ranges(start_ms, end_ms, chunk_hours):
        params = {
            "category": "linear",
            "symbol": symbol,
            "startTime": s,
            "endTime": e,
            "limit": FUNDING_LIMIT,
        }
        try:
            rows, err = _call_bybit_public(FUNDING_ENDPOINT, params, http_getter=http_getter)
            status = "OK" if not err else "ERROR"
        except Exception as exc:  # pragma: no cover
            rows, err, status = [], str(exc), "ERROR"
        normalized = []
        for row in rows:
            normalized.append({
                "symbol": symbol,
                "timestamp_ms": _safe_int(row.get("fundingRateTimestamp")),
                "funding_rate": _safe_float(row.get("fundingRate")),
                "source": "bybit_funding_rate",
            })
        all_rows.extend(normalized)
        manifest.append(FetchRecord(symbol, "funding_rate", FUNDING_ENDPOINT, s, e, len(rows), status, err))
        if progress:
            print(f"r55_0_progress=fetched_bybit:{symbol}:funding_rate:{len(rows)}:{status}")
        if http_getter is None:
            time.sleep(REQUEST_SLEEP_SECONDS)
    return _dedupe_by_timestamp(all_rows, "timestamp_ms"), manifest


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fields))
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def _calc_coverage(row_count: int, target: int) -> float:
    if target <= 0:
        return 0.0
    return round(min(1.0, row_count / target), 8)


def run_bybit_public_derivatives_historical_data_adapter(
    *,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    symbols: Optional[Sequence[str]] = None,
    target_days: int = DEFAULT_TARGET_DAYS,
    end_ms: Optional[int] = None,
    overwrite_output: bool = False,
    progress: bool = False,
    http_getter: Optional[HttpGetter] = None,
) -> Dict[str, Any]:
    symbols = list(symbols or DEFAULT_SYMBOLS)
    end_ms = _align_hour_ms(end_ms if end_ms is not None else _utc_now_ms())
    start_ms = end_ms - int(target_days * 24 * 60 * 60 * 1000)
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "r55_0_bybit_public_derivatives_historical_data_adapter_report.json"
    if report_path.exists() and not overwrite_output:
        return json.loads(report_path.read_text(encoding="utf-8"))

    all_oi: List[Dict[str, Any]] = []
    all_ratio: List[Dict[str, Any]] = []
    all_funding: List[Dict[str, Any]] = []
    manifest: List[FetchRecord] = []
    coverage: List[CoverageRecord] = []

    target_hourly_rows = target_days * 24
    target_funding_rows = max(1, int(math.floor(target_days * 3)))

    for symbol in symbols:
        oi, oi_manifest = fetch_open_interest_history(symbol, start_ms, end_ms, http_getter=http_getter, progress=progress)
        account, account_manifest = fetch_account_ratio_history(symbol, start_ms, end_ms, http_getter=http_getter, progress=progress)
        funding, funding_manifest = fetch_funding_history(symbol, start_ms, end_ms, http_getter=http_getter, progress=progress)
        all_oi.extend(oi)
        all_ratio.extend(account)
        all_funding.extend(funding)
        manifest.extend(oi_manifest + account_manifest + funding_manifest)
        oi_cov = _calc_coverage(len(oi), target_hourly_rows)
        ar_cov = _calc_coverage(len(account), target_hourly_rows)
        fd_cov = _calc_coverage(len(funding), target_funding_rows)
        symbol_passed = oi_cov >= MIN_COVERAGE_RATIO_REVIEW and ar_cov >= MIN_COVERAGE_RATIO_REVIEW and fd_cov >= MIN_COVERAGE_RATIO_REVIEW
        coverage.append(CoverageRecord(
            symbol=symbol,
            open_interest_rows=len(oi),
            account_ratio_rows=len(account),
            funding_rows=len(funding),
            target_oi_hourly_rows=target_hourly_rows,
            target_account_ratio_hourly_rows=target_hourly_rows,
            target_funding_rows=target_funding_rows,
            open_interest_coverage=oi_cov,
            account_ratio_coverage=ar_cov,
            funding_coverage=fd_cov,
            symbol_coverage_passed=symbol_passed,
        ))
        if progress:
            print(f"r55_0_progress=coverage:{symbol}:oi={oi_cov}:account_ratio={ar_cov}:funding={fd_cov}:passed={symbol_passed}")

    _write_csv(output_dir / "r55_0_bybit_open_interest_1h.csv", all_oi, ["symbol", "timestamp_ms", "open_interest", "source"])
    _write_csv(output_dir / "r55_0_bybit_account_ratio_1h.csv", all_ratio, ["symbol", "timestamp_ms", "long_account_ratio", "short_account_ratio", "long_short_account_ratio", "source"])
    _write_csv(output_dir / "r55_0_bybit_funding_rate.csv", all_funding, ["symbol", "timestamp_ms", "funding_rate", "source"])
    _write_csv(output_dir / "r55_0_bybit_fetch_manifest.csv", [asdict(x) for x in manifest], list(asdict(manifest[0]).keys()) if manifest else ["symbol", "source", "endpoint", "request_start_ms", "request_end_ms", "response_rows", "status", "error"])
    _write_csv(output_dir / "r55_0_bybit_coverage_by_symbol.csv", [asdict(x) for x in coverage], list(asdict(coverage[0]).keys()) if coverage else ["symbol"])

    request_count = len(manifest)
    successful_public_response_count = sum(1 for m in manifest if m.status == "OK")
    fetch_failure_count = request_count - successful_public_response_count
    usable_symbol_count = sum(1 for c in coverage if c.symbol_coverage_passed)
    oi_cov_global = _calc_coverage(sum(c.open_interest_rows for c in coverage), max(1, target_hourly_rows * len(symbols)))
    ratio_cov_global = _calc_coverage(sum(c.account_ratio_rows for c in coverage), max(1, target_hourly_rows * len(symbols)))
    funding_cov_global = _calc_coverage(sum(c.funding_rows for c in coverage), max(1, target_funding_rows * len(symbols)))
    source_adapter_contract_passed = fetch_failure_count == 0 and usable_symbol_count >= max(1, min(6, len(symbols)))
    if source_adapter_contract_passed:
        decision = "BYBIT_PUBLIC_DERIVATIVES_HISTORY_READY_FOR_DATASET_BUILDER_NO_ACTIVATION"
        next_step_allowed = "R55_1_BYBIT_EXPANDED_DERIVATIVES_DATASET_BUILDER_NO_ACTIVATION"
        blockers: List[str] = []
    else:
        decision = "BYBIT_PUBLIC_DERIVATIVES_HISTORY_HELD_FOR_SOURCE_COVERAGE_REVIEW_NO_ACTIVATION"
        next_step_allowed = "R55_0A_BYBIT_SOURCE_COVERAGE_REMEDIATION_NO_ACTIVATION"
        blockers = []
        if fetch_failure_count:
            blockers.append("BYBIT_PUBLIC_FETCH_FAILURES")
        if usable_symbol_count < max(1, min(6, len(symbols))):
            blockers.append("BYBIT_DERIVATIVES_HISTORY_COVERAGE_BELOW_REVIEW_GATE")

    report = {
        "r55_0_status": "BYBIT_PUBLIC_DERIVATIVES_HISTORICAL_DATA_ADAPTER_COMPLETED",
        "r55_0_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "target_history_days": target_days,
        "requested_interval": "1h",
        "symbol_count": len(symbols),
        "usable_symbol_count": usable_symbol_count,
        "start_time_ms": start_ms,
        "end_time_ms": end_ms,
        "open_interest_row_count": len(all_oi),
        "account_ratio_row_count": len(all_ratio),
        "funding_rate_row_count": len(all_funding),
        "open_interest_coverage_share": oi_cov_global,
        "account_ratio_coverage_share": ratio_cov_global,
        "funding_coverage_share": funding_cov_global,
        "public_network_requests_executed": http_getter is None,
        "network_used": http_getter is None,
        "bybit_public_base_url": BYBIT_BASE_URL,
        "endpoint_count": 3,
        "public_network_request_count": request_count,
        "successful_public_response_count": successful_public_response_count,
        "fetch_failure_count": fetch_failure_count,
        "source_adapter_contract_passed": source_adapter_contract_passed,
        "next_step_allowed": next_step_allowed,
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
        "blocker_summary": blockers,
        "output_files": {
            "report": str(report_path),
            "open_interest": str(output_dir / "r55_0_bybit_open_interest_1h.csv"),
            "account_ratio": str(output_dir / "r55_0_bybit_account_ratio_1h.csv"),
            "funding_rate": str(output_dir / "r55_0_bybit_funding_rate.csv"),
            "fetch_manifest": str(output_dir / "r55_0_bybit_fetch_manifest.csv"),
            "coverage_by_symbol": str(output_dir / "r55_0_bybit_coverage_by_symbol.csv"),
        },
    }
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    if progress:
        print(f"r55_0_status={report['r55_0_status']}")
        print(f"r55_0_decision={report['r55_0_decision']}")
        for key in [
            "version", "target_history_days", "symbol_count", "usable_symbol_count",
            "open_interest_row_count", "account_ratio_row_count", "funding_rate_row_count",
            "open_interest_coverage_share", "account_ratio_coverage_share", "funding_coverage_share",
            "public_network_request_count", "successful_public_response_count", "fetch_failure_count",
            "source_adapter_contract_passed", "next_step_allowed", "paper_start_allowed",
            "real_order_created", "runtime_parameters_published",
        ]:
            print(f"{key}={report[key]}")
        print(f"blocker_summary={report['blocker_summary']}")
    return report


def run_default_bybit_public_derivatives_historical_data_adapter() -> Dict[str, Any]:
    return run_bybit_public_derivatives_historical_data_adapter(overwrite_output=True, progress=True)


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--target-days", type=int, default=DEFAULT_TARGET_DAYS)
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    args = parser.parse_args(argv)
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    target_days = SMOKE_TARGET_DAYS if args.smoke else args.target_days
    return run_bybit_public_derivatives_historical_data_adapter(
        output_dir=Path(args.output_dir),
        symbols=symbols,
        target_days=target_days,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
