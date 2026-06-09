"""CLI for r49.1-r1 Full L2 Depth Snapshot Freezer."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from research.full_l2_depth_snapshot_freezer_r49_r1 import (
    AsyncJsonlSerializer,
    build_full_depth_snapshot,
)

VERSION = "0.45.7.49-r49.1-r1-hotfix"
STEP_NAME = "Full L2 Depth Snapshot Freezer"
DEFAULT_OUTPUT_DIR = Path("memory/institutional_l2_ofi_review")
CANDIDATE_PATH = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv")
FIXTURE_CANDIDATE_FILENAME = "r9_geometry_candidates.csv"
PUBLIC_DEPTH_ENDPOINT = "https://api.binance.com/api/v3/depth"


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Optional[List[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: List[str] = []
        for row in rows:
            for k in row.keys():
                if k not in keys:
                    keys.append(k)
        fieldnames = keys
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _read_symbols_from_candidates(path: Path) -> Tuple[List[str], List[str]]:
    blockers: List[str] = []
    if not path.exists():
        return [], [f"REQUIRED_ARTIFACT_MISSING:r9_geometry_candidates:{path}"]
    try:
        with path.open("r", newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
    except Exception as exc:
        return [], [f"SOURCE_READ_FAILURE:r9_geometry_candidates:{exc}"]
    symbols: List[str] = []
    for row in rows:
        if str(row.get("information_bar_geometry_candidate_passed", "True")).lower() not in {"true", "1", "yes"}:
            continue
        symbol = str(row.get("symbol", "")).strip().upper()
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    if not symbols:
        blockers.append("NO_SYMBOLS_FROM_GEOMETRY_CANDIDATES")
    return symbols, blockers


def _fetch_public_depth(symbol: str, limit: int) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    url = f"{PUBLIC_DEPTH_ENDPOINT}?symbol={symbol.upper()}&limit={max(100, limit)}"
    req = urllib.request.Request(url, headers={"User-Agent": "AlSultanBot-r49.1-r1-public-depth-review"})
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw), None
    except urllib.error.HTTPError as exc:
        return None, f"PUBLIC_DEPTH_HTTP_ERROR:{symbol}:{exc.code}"
    except Exception as exc:
        return None, f"PUBLIC_DEPTH_FETCH_FAILURE:{symbol}:{exc}"


def _read_fixture_depth(fixture_dir: Path, symbol: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    path = fixture_dir / f"{symbol.upper()}_depth.json"
    if not path.exists():
        return None, f"FIXTURE_DEPTH_MISSING:{path}"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception as exc:
        return None, f"FIXTURE_DEPTH_READ_FAILURE:{path}:{exc}"


def _snapshot_summary_row(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    density = snapshot.get("liquidity_density", {}) or {}
    return {
        "symbol": snapshot.get("symbol"),
        "snapshot_id": snapshot.get("snapshot_id"),
        "timestamp_ms": snapshot.get("timestamp_ms"),
        "last_update_id": snapshot.get("last_update_id"),
        "depth_level_count_bid": snapshot.get("depth_level_count_bid"),
        "depth_level_count_ask": snapshot.get("depth_level_count_ask"),
        "mid_price": snapshot.get("mid_price"),
        "micro_price": snapshot.get("micro_price"),
        "spread_bps": snapshot.get("spread_bps"),
        "order_book_imbalance": snapshot.get("order_book_imbalance"),
        "order_book_imbalance_notional": snapshot.get("order_book_imbalance_notional"),
        "bid_5bps_usd": density.get("bid_5bps_usd"),
        "ask_5bps_usd": density.get("ask_5bps_usd"),
        "bid_10bps_usd": density.get("bid_10bps_usd"),
        "ask_10bps_usd": density.get("ask_10bps_usd"),
        "bid_50bps_usd": density.get("bid_50bps_usd"),
        "ask_50bps_usd": density.get("ask_50bps_usd"),
        "cryptographic_hash": snapshot.get("cryptographic_hash"),
        "proxy_used": snapshot.get("proxy_used"),
        "public_data_only": snapshot.get("public_data_only"),
    }


def _slippage_rows(snapshot: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for pred in snapshot.get("slippage_predictions", []) or []:
        row = {"symbol": snapshot.get("symbol"), "snapshot_id": snapshot.get("snapshot_id")}
        row.update(pred)
        rows.append(row)
    return rows


def run_full_l2_depth_snapshot_freezer(
    *,
    symbols: Optional[List[str]] = None,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    max_levels: int = 50,
    min_required_levels: int = 20,
    fixture_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = output_dir / "r49_l2_full_depth_snapshot.jsonl"
    summary_path = output_dir / "r49_1_r1_full_l2_depth_snapshot_summary.csv"
    slippage_path = output_dir / "r49_1_r1_l2_depth_vwap_slippage_predictions.csv"
    source_status_path = output_dir / "r49_1_r1_full_l2_depth_source_status.csv"
    audit_path = output_dir / "r49_1_r1_full_l2_depth_contract_audit.csv"
    report_path = output_dir / "r49_1_r1_full_l2_depth_snapshot_report.json"

    if snapshot_path.exists() and not overwrite_output:
        return {"r49_1_r1_status": "FULL_L2_DEPTH_SNAPSHOT_FREEZER_BLOCKED_OUTPUT_EXISTS", "report_path": str(report_path)}

    source_blockers: List[str] = []
    if not symbols:
        # Hotfix: keep tests/offline fixture runs isolated from any real project
        # memory that may exist in the current working directory. When fixture_dir
        # is provided, symbols must come from a fixture-local candidate file; if
        # it is absent, the run blocks instead of silently using global memory.
        candidate_path = (Path(fixture_dir) / FIXTURE_CANDIDATE_FILENAME) if fixture_dir else CANDIDATE_PATH
        symbols, blockers = _read_symbols_from_candidates(candidate_path)
        source_blockers.extend(blockers)
    symbols = [s.strip().upper() for s in (symbols or []) if s.strip()]
    if not symbols and not source_blockers:
        source_blockers.append("NO_SYMBOLS_PROVIDED_AND_NO_CANDIDATE_SOURCE")

    snapshots: List[Dict[str, Any]] = []
    summary_rows: List[Dict[str, Any]] = []
    slip_rows: List[Dict[str, Any]] = []
    source_rows: List[Dict[str, Any]] = []
    fetch_failures: List[str] = []
    request_count = 0
    network_used = False

    if not source_blockers:
        with AsyncJsonlSerializer(snapshot_path) as writer:
            for symbol in symbols:
                if progress:
                    print(f"freezing_public_full_l2_depth symbol={symbol} levels={max_levels} mode=PUBLIC_DEPTH_REST_FREEZE_ASYNC_JSONL")
                receive_ns = time.time_ns()
                if fixture_dir:
                    raw_depth, err = _read_fixture_depth(Path(fixture_dir), symbol)
                    endpoint_used = "OFFLINE_FIXTURE_PUBLIC_DEPTH_SCHEMA"
                else:
                    raw_depth, err = _fetch_public_depth(symbol, max_levels)
                    endpoint_used = "/api/v3/depth"
                    request_count += 1
                    network_used = True
                if err or raw_depth is None:
                    fetch_failures.append(err or f"UNKNOWN_DEPTH_FETCH_FAILURE:{symbol}")
                    source_rows.append({
                        "symbol": symbol,
                        "endpoint_or_fixture": endpoint_used,
                        "present": False,
                        "schema_passed": False,
                        "bid_level_count": 0,
                        "ask_level_count": 0,
                        "failure_summary": err,
                    })
                    continue
                try:
                    snap = build_full_depth_snapshot(symbol=symbol, raw_depth=raw_depth, max_levels=max_levels, local_receive_ns=receive_ns)
                    snap_dict = json.loads(snap.to_json_line())
                    level_ok = snap.depth_level_count_bid >= min_required_levels and snap.depth_level_count_ask >= min_required_levels
                    source_rows.append({
                        "symbol": symbol,
                        "endpoint_or_fixture": endpoint_used,
                        "present": True,
                        "schema_passed": level_ok,
                        "bid_level_count": snap.depth_level_count_bid,
                        "ask_level_count": snap.depth_level_count_ask,
                        "failure_summary": "" if level_ok else f"INSUFFICIENT_DEPTH_LEVELS:min_required={min_required_levels}",
                    })
                    if not level_ok:
                        fetch_failures.append(f"INSUFFICIENT_DEPTH_LEVELS:{symbol}")
                        continue
                    writer.enqueue(snap)
                    snapshots.append(snap_dict)
                    summary_rows.append(_snapshot_summary_row(snap_dict))
                    slip_rows.extend(_slippage_rows(snap_dict))
                except Exception as exc:
                    fetch_failures.append(f"SNAPSHOT_BUILD_FAILURE:{symbol}:{exc}")
                    source_rows.append({
                        "symbol": symbol,
                        "endpoint_or_fixture": endpoint_used,
                        "present": True,
                        "schema_passed": False,
                        "bid_level_count": 0,
                        "ask_level_count": 0,
                        "failure_summary": f"SNAPSHOT_BUILD_FAILURE:{exc}",
                    })
    else:
        snapshot_path.write_text("", encoding="utf-8")

    _write_csv(source_status_path, source_rows, ["symbol", "endpoint_or_fixture", "present", "schema_passed", "bid_level_count", "ask_level_count", "failure_summary"])
    _write_csv(summary_path, summary_rows)
    _write_csv(slippage_path, slip_rows)

    snapshot_count = len(snapshots)
    proxy_used_count = sum(1 for x in snapshots if x.get("proxy_used"))
    min_bid_levels = min([int(x.get("depth_level_count_bid", 0)) for x in snapshots], default=0)
    min_ask_levels = min([int(x.get("depth_level_count_ask", 0)) for x in snapshots], default=0)

    audit_rows = [
        {"check_name": "deep_book_aggregator_created", "passed": True, "failure_summary": ""},
        {"check_name": "fifty_level_depth_requested", "passed": max_levels >= 50, "failure_summary": "" if max_levels >= 50 else "max_levels below 50"},
        {"check_name": "minimum_depth_levels_available", "passed": snapshot_count > 0 and min_bid_levels >= min_required_levels and min_ask_levels >= min_required_levels, "failure_summary": "" if snapshot_count > 0 else "no snapshots"},
        {"check_name": "liquidity_density_mapper_created", "passed": all("bid_5bps_usd" in (x.get("liquidity_density") or {}) for x in snapshots) if snapshots else False, "failure_summary": "" if snapshots else "no snapshots"},
        {"check_name": "order_book_imbalance_created", "passed": all("order_book_imbalance" in x for x in snapshots) if snapshots else False, "failure_summary": "" if snapshots else "no snapshots"},
        {"check_name": "spread_bps_created", "passed": all(float(x.get("spread_bps", 0)) >= 0 for x in snapshots) if snapshots else False, "failure_summary": "" if snapshots else "no snapshots"},
        {"check_name": "vwap_slippage_predictor_created", "passed": len(slip_rows) >= snapshot_count * 2 if snapshot_count else False, "failure_summary": "" if slip_rows else "no slippage rows"},
        {"check_name": "async_jsonl_serializer_used", "passed": snapshot_count > 0 and snapshot_path.exists(), "failure_summary": "" if snapshot_count else "no snapshots"},
        {"check_name": "cryptographic_hash_created", "passed": all(len(str(x.get("cryptographic_hash", ""))) == 64 for x in snapshots) if snapshots else False, "failure_summary": "" if snapshots else "no snapshots"},
        {"check_name": "no_proxy_used", "passed": proxy_used_count == 0, "failure_summary": "" if proxy_used_count == 0 else "proxy used"},
        {"check_name": "public_data_only", "passed": True, "failure_summary": ""},
        {"check_name": "runtime_publish_not_allowed", "passed": True, "failure_summary": ""},
        {"check_name": "orders_not_created", "passed": True, "failure_summary": ""},
        {"check_name": "private_endpoint_not_used", "passed": True, "failure_summary": ""},
    ]
    _write_csv(audit_path, audit_rows, ["check_name", "passed", "failure_summary"])
    contract_audit_failure_count = sum(1 for row in audit_rows if not bool(row["passed"]))

    passed = (not source_blockers) and (not fetch_failures) and snapshot_count == len(symbols) and contract_audit_failure_count == 0
    if passed:
        decision = "FULL_L2_DEPTH_SNAPSHOT_READY_FOR_STRICT_ALPHA_PORTFOLIO_RETRY_NO_RUNTIME_CHANGE"
    else:
        decision = "FULL_L2_DEPTH_SNAPSHOT_BLOCKED_NO_PROXY_PASS"

    report: Dict[str, Any] = {
        "r49_1_r1_status": "FULL_L2_DEPTH_SNAPSHOT_FREEZER_COMPLETED",
        "r49_1_r1_decision": decision,
        "r49_1_r1_passed": passed,
        "version": VERSION,
        "step_name": STEP_NAME,
        "diagnostic_only": True,
        "review_only": True,
        "symbols": symbols,
        "symbol_count": len(symbols),
        "snapshot_count": snapshot_count,
        "snapshot_path": str(snapshot_path),
        "summary_path": str(summary_path),
        "slippage_prediction_path": str(slippage_path),
        "source_status_path": str(source_status_path),
        "contract_audit_path": str(audit_path),
        "report_path": str(report_path),
        "source_blocker_count": len(source_blockers),
        "source_blockers": source_blockers,
        "fetch_failure_count": len(fetch_failures),
        "fetch_failures": fetch_failures,
        "contract_audit_failure_count": contract_audit_failure_count,
        "max_depth_levels_requested": max_levels,
        "min_required_depth_levels": min_required_levels,
        "min_bid_depth_levels_observed": min_bid_levels,
        "min_ask_depth_levels_observed": min_ask_levels,
        "deep_book_aggregator_created": True,
        "liquidity_density_mapper_created": True,
        "asynchronous_jsonl_serializer_used": snapshot_count > 0,
        "order_book_imbalance_created": snapshot_count > 0,
        "spread_bps_created": snapshot_count > 0,
        "vwap_slippage_predictor_created": len(slip_rows) > 0,
        "cryptographic_hash_created": snapshot_count > 0 and all(len(str(x.get("cryptographic_hash", ""))) == 64 for x in snapshots),
        "public_endpoint_used": "/api/v3/depth" if not fixture_dir else "OFFLINE_FIXTURE_PUBLIC_DEPTH_SCHEMA",
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_network_request_count": request_count,
        "public_data_only": True,
        "proxy_used_count": proxy_used_count,
        "runtime_parameters_published": False,
        "runtime_publish_allowed": False,
        "dynamic_sizing_calculated": False,
        "order_intent_created": False,
        "paper_order_created": False,
        "real_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
    }
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="r49.1-r1 Full L2 Depth Snapshot Freezer")
    parser.add_argument("--symbols", default="", help="Comma-separated symbol list. If omitted, r9 geometry candidates are used.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--levels", type=int, default=50)
    parser.add_argument("--min-required-levels", type=int, default=20)
    parser.add_argument("--fixture-dir", default="", help="Offline public-depth fixture directory for tests only.")
    args = parser.parse_args(argv)
    symbols = [x.strip().upper() for x in args.symbols.split(",") if x.strip()] if args.symbols else None
    report = run_full_l2_depth_snapshot_freezer(
        symbols=symbols,
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        max_levels=args.levels,
        min_required_levels=args.min_required_levels,
        fixture_dir=Path(args.fixture_dir) if args.fixture_dir else None,
    )
    keys = [
        "r49_1_r1_status", "r49_1_r1_decision", "r49_1_r1_passed", "symbol_count", "snapshot_count",
        "max_depth_levels_requested", "min_bid_depth_levels_observed", "min_ask_depth_levels_observed",
        "proxy_used_count", "contract_audit_failure_count", "fetch_failure_count", "network_used", "public_network_request_count", "report_path",
    ]
    for key in keys:
        if key in report:
            print(f"{key}={report[key]}")
    if report.get("source_blockers"):
        print(f"source_blockers={report['source_blockers']}")
    if report.get("fetch_failures"):
        print(f"fetch_failures={report['fetch_failures']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
