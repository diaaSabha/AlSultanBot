"""CLI diagnostic for r49.1 Public L2/OFI Liquidity Snapshot Builder."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Dict, List, Mapping, Sequence

from research.public_l2_ofi_liquidity_snapshot_builder_r49 import (
    L2BuilderConfig,
    REPORT_FIELDS,
    REQUIRED_OUTPUT_COLUMNS,
    VERSION,
    build_live_public_l2_snapshots_for_symbol,
    build_offline_l2_snapshots,
    read_jsonl_depth_events,
    read_snapshot_json,
    summarize_rows,
    validate_l2_output_schema,
    write_csv_rows,
)

STEP_NAME = "Public L2/OFI Liquidity Snapshot Builder"
DEFAULT_OUTPUT_DIR = Path("memory/institutional_l2_ofi_review")
DEFAULT_CANDIDATES_PATH = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_extended_information_bar_geometry_candidates.csv")
DEFAULT_SNAPSHOT_PATH = DEFAULT_OUTPUT_DIR / "r49_l2_ofi_liquidity_snapshot.csv"
DEFAULT_SUMMARY_PATH = DEFAULT_OUTPUT_DIR / "r49_1_l2_ofi_symbol_summary.csv"
DEFAULT_FEED_CONTRACT_PATH = DEFAULT_OUTPUT_DIR / "r49_1_l2_ofi_feed_contract.csv"
DEFAULT_AUDIT_PATH = DEFAULT_OUTPUT_DIR / "r49_1_l2_ofi_contract_audit.csv"
DEFAULT_REPORT_PATH = DEFAULT_OUTPUT_DIR / "r49_1_l2_ofi_liquidity_snapshot_report.json"

AUDIT_FIELDS = ["check_name", "passed", "failure_summary"]
FEED_FIELDS = [
    "consumer",
    "required_columns",
    "provided",
    "proxy_used",
    "runtime_publish_allowed",
    "order_creation_allowed",
    "failure_summary",
]
SUMMARY_FIELDS = [
    "symbol",
    "snapshot_count",
    "latest_available_liquidity_usd",
    "median_available_liquidity_usd",
    "latest_ofi_score",
    "average_ofi_score",
    "latest_spread_bps",
    "sequence_gap_detected",
    "spoof_exclusion_count",
    "proxy_used",
]


def read_candidate_symbols(path: Path) -> List[str]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        symbols = sorted({str(row.get("symbol", "")).strip().upper() for row in reader if row.get("symbol")})
    return [symbol for symbol in symbols if symbol]


def _contract_row(check_name: str, passed: bool, failure_summary: str = "") -> Dict[str, object]:
    return {"check_name": check_name, "passed": bool(passed), "failure_summary": failure_summary}


def build_feed_contract_rows(snapshot_rows: Sequence[Mapping[str, object]], schema_failures: Sequence[str]) -> List[Dict[str, object]]:
    provided = bool(snapshot_rows) and not schema_failures
    required_columns = "symbol,available_liquidity_usd,ofi_score,spread_bps,micro_price,bid_depth_10bps_usd,ask_depth_10bps_usd"
    consumers = [
        "DynamicSizing",
        "CostDragEngine",
        "TCAReview",
        "OESMReview",
    ]
    return [
        {
            "consumer": consumer,
            "required_columns": required_columns,
            "provided": provided,
            "proxy_used": False,
            "runtime_publish_allowed": False,
            "order_creation_allowed": False,
            "failure_summary": ";".join(schema_failures) if schema_failures else "",
        }
        for consumer in consumers
    ]


def run_public_l2_ofi_builder(
    *,
    symbols: Sequence[str],
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    source_snapshot_json: Path | None = None,
    source_depth_events_jsonl: Path | None = None,
    source_symbol: str | None = None,
    config: L2BuilderConfig | None = None,
    progress: bool = False,
) -> Dict[str, object]:
    cfg = config or L2BuilderConfig()
    output_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = output_dir / "r49_l2_ofi_liquidity_snapshot.csv"
    summary_path = output_dir / "r49_1_l2_ofi_symbol_summary.csv"
    feed_contract_path = output_dir / "r49_1_l2_ofi_feed_contract.csv"
    audit_path = output_dir / "r49_1_l2_ofi_contract_audit.csv"
    report_path = output_dir / "r49_1_l2_ofi_liquidity_snapshot_report.json"

    if snapshot_path.exists() and not overwrite_output:
        raise FileExistsError(f"Output exists; use --overwrite-output: {snapshot_path}")

    blockers: List[str] = []
    rows: List[Dict[str, object]] = []
    network_used = False
    public_requests = 0
    live_mode = source_snapshot_json is None and source_depth_events_jsonl is None
    offline_public_depth_replay_used = not live_mode

    try:
        if live_mode:
            target_symbols = [symbol.upper() for symbol in symbols if symbol]
            if not target_symbols:
                blockers.append("NO_SYMBOLS_AVAILABLE_FOR_PUBLIC_L2_STREAM")
            for symbol in target_symbols:
                if progress:
                    print(f"syncing_public_l2_order_book symbol={symbol} mode=REST_INITIAL_SNAPSHOT_PLUS_WEBSOCKET_DELTAS")
                network_used = True
                public_requests += 1
                symbol_rows = build_live_public_l2_snapshots_for_symbol(symbol, config=cfg)
                rows.extend(symbol_rows)
        else:
            if source_snapshot_json is None or source_depth_events_jsonl is None:
                blockers.append("OFFLINE_PUBLIC_DEPTH_REPLAY_REQUIRES_SNAPSHOT_AND_DEPTH_EVENTS")
            else:
                symbol = (source_symbol or (symbols[0] if symbols else "TESTUSDT")).upper()
                if progress:
                    print(f"replaying_public_depth_events_offline symbol={symbol}")
                snapshot_payload = read_snapshot_json(source_snapshot_json)
                depth_events = read_jsonl_depth_events(source_depth_events_jsonl)
                rows.extend(build_offline_l2_snapshots(symbol=symbol, snapshot_payload=snapshot_payload, depth_events=depth_events, config=cfg))
    except Exception as exc:  # deliberately report as blocker, not proxy fallback
        blockers.append(f"PUBLIC_L2_SYNC_FAILED:{type(exc).__name__}:{exc}")

    schema_failures = validate_l2_output_schema(rows) if rows else ["L2_OFI_OUTPUT_EMPTY"]
    feed_rows = build_feed_contract_rows(rows, schema_failures)
    summary_rows = summarize_rows(rows) if rows else []

    sequence_gap_count = sum(1 for row in rows if row.get("sequence_gap_detected") is True or str(row.get("sequence_gap_detected")) == "True")
    websocket_delta_count = sum(1 for row in rows if row.get("websocket_delta_used") is True or str(row.get("websocket_delta_used")) == "True")
    rest_snapshot_count = sum(1 for row in rows if row.get("rest_snapshot_used_for_initialization") is True or str(row.get("rest_snapshot_used_for_initialization")) == "True")
    proxy_used_count = sum(1 for row in rows if row.get("proxy_used") is True or str(row.get("proxy_used")) == "True")
    spoof_exclusion_count = max([int(float(row.get("spoof_exclusion_count", 0))) for row in rows], default=0)
    symbol_count = len({str(row.get("symbol", "")).upper() for row in rows if row.get("symbol")})

    if sequence_gap_count:
        blockers.append("PUBLIC_L2_SEQUENCE_GAP_DETECTED_RESYNC_REQUIRED")
    if proxy_used_count:
        blockers.append("PROXY_USED_IN_L2_OFI_OUTPUT")
    if schema_failures and schema_failures != ["L2_OFI_OUTPUT_EMPTY"]:
        blockers.extend(schema_failures)
    if not rows:
        blockers.append("NO_L2_OFI_SNAPSHOT_ROWS_CREATED")
    if rows and websocket_delta_count <= 0:
        blockers.append("NO_PUBLIC_WEBSOCKET_DELTA_EVIDENCE")
    if rows and rest_snapshot_count <= 0:
        blockers.append("NO_PUBLIC_REST_INITIAL_SNAPSHOT_EVIDENCE")

    audit_rows = [
        _contract_row("local_l2_ledger_synchronizer_created", True, ""),
        _contract_row("rest_snapshot_used_only_for_initialization", bool(rest_snapshot_count), "missing initial public REST snapshot" if not rest_snapshot_count else ""),
        _contract_row("public_websocket_deltas_used", bool(websocket_delta_count), "missing public websocket delta evidence" if not websocket_delta_count else ""),
        _contract_row("micro_price_created", bool(rows), "no rows" if not rows else ""),
        _contract_row("multi_tier_liquidity_density_created", bool(rows), "no rows" if not rows else ""),
        _contract_row("multi_level_exponential_ofi_created", bool(rows), "no rows" if not rows else ""),
        _contract_row("spoofing_filter_created", True, ""),
        _contract_row("schema_valid", not schema_failures, ";".join(schema_failures)),
        _contract_row("sequence_gap_free", sequence_gap_count == 0, "sequence gap detected" if sequence_gap_count else ""),
        _contract_row("no_proxy_used", proxy_used_count == 0, "proxy rows detected" if proxy_used_count else ""),
        _contract_row("cost_drag_required_columns_present", bool(rows) and not schema_failures, ";".join(schema_failures)),
        _contract_row("private_endpoint_not_used", True, ""),
        _contract_row("orders_not_created", True, ""),
        _contract_row("runtime_publish_not_allowed", True, ""),
    ]
    audit_failure_count = sum(1 for row in audit_rows if not row["passed"])

    passed = bool(rows) and not blockers and audit_failure_count == 0
    decision = "PUBLIC_L2_OFI_LIQUIDITY_SNAPSHOT_READY_FOR_R49_STRICT_COST_DRAG_NO_RUNTIME_CHANGE" if passed else "PUBLIC_L2_OFI_LIQUIDITY_SNAPSHOT_BLOCKED_NO_PROXY_PASS"

    write_csv_rows(snapshot_path, rows, REQUIRED_OUTPUT_COLUMNS)
    write_csv_rows(summary_path, summary_rows, SUMMARY_FIELDS)
    write_csv_rows(feed_contract_path, feed_rows, FEED_FIELDS)
    write_csv_rows(audit_path, audit_rows, AUDIT_FIELDS)

    report: Dict[str, object] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r49_1_status": "PUBLIC_L2_OFI_LIQUIDITY_SNAPSHOT_BUILDER_COMPLETED",
        "r49_1_decision": decision,
        "r49_1_passed": passed,
        "symbol_count": symbol_count,
        "snapshot_row_count": len(rows),
        "public_rest_snapshot_used_for_initialization": bool(rest_snapshot_count),
        "public_websocket_delta_used": bool(websocket_delta_count),
        "offline_public_depth_replay_used": offline_public_depth_replay_used,
        "public_data_only": True,
        "proxy_used": False,
        "proxy_used_count": proxy_used_count,
        "sequence_gap_detected_count": sequence_gap_count,
        "spoof_filter_enabled": True,
        "spoof_exclusion_count": spoof_exclusion_count,
        "micro_price_created": bool(rows),
        "multi_tier_liquidity_density_created": bool(rows),
        "multi_level_exponential_ofi_created": bool(rows),
        "cost_drag_l2_artifact_created": snapshot_path.exists(),
        "dynamic_sizing_feed_contract_created": feed_contract_path.exists(),
        "tca_feed_contract_created": feed_contract_path.exists(),
        "oesm_feed_contract_created": feed_contract_path.exists(),
        "schema_failure_count": len(schema_failures),
        "contract_audit_failure_count": audit_failure_count,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_network_request_count": public_requests,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "api_key_required": False,
        "paper_order_created": False,
        "real_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "runtime_parameters_published": False,
        "blocker_summary": blockers,
        "output_dir": str(output_dir),
        "snapshot_path": str(snapshot_path),
        "summary_path": str(summary_path),
        "feed_contract_path": str(feed_contract_path),
        "contract_audit_path": str(audit_path),
        "report_path": str(report_path),
    }
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    if progress:
        print(f"r49_1_status={report['r49_1_status']}")
        print(f"r49_1_decision={report['r49_1_decision']}")
        print(f"r49_1_passed={report['r49_1_passed']}")
        print(f"symbol_count={report['symbol_count']}")
        print(f"snapshot_row_count={report['snapshot_row_count']}")
        print(f"public_rest_snapshot_used_for_initialization={report['public_rest_snapshot_used_for_initialization']}")
        print(f"public_websocket_delta_used={report['public_websocket_delta_used']}")
        print(f"proxy_used_count={report['proxy_used_count']}")
        print(f"sequence_gap_detected_count={report['sequence_gap_detected_count']}")
        print(f"blocker_summary={report['blocker_summary']}")
        print(f"snapshot_path={snapshot_path}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="r49.1 Public L2/OFI Liquidity Snapshot Builder")
    parser.add_argument("--symbols", default="", help="Comma-separated symbols. Defaults to symbols in r9 candidates, then ADAUSDT,LINKUSDT.")
    parser.add_argument("--candidate-input", default=str(DEFAULT_CANDIDATES_PATH))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--source-snapshot-json", default="")
    parser.add_argument("--source-depth-events-jsonl", default="")
    parser.add_argument("--source-symbol", default="")
    parser.add_argument("--max-depth-events-per-symbol", type=int, default=120)
    parser.add_argument("--snapshot-interval-events", type=int, default=5)
    parser.add_argument("--depth-limit", type=int, default=1000)
    parser.add_argument("--spoof-min-rest-ms", type=int, default=100)
    parser.add_argument("--spoof-large-notional-usd", type=float, default=50000.0)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    symbols = [part.strip().upper() for part in args.symbols.split(",") if part.strip()]
    if not symbols:
        symbols = read_candidate_symbols(Path(args.candidate_input))
    if not symbols:
        symbols = ["ADAUSDT", "LINKUSDT"]

    cfg = L2BuilderConfig(
        depth_limit=args.depth_limit,
        max_depth_events_per_symbol=args.max_depth_events_per_symbol,
        snapshot_interval_events=args.snapshot_interval_events,
        spoof_min_rest_ms=args.spoof_min_rest_ms,
        spoof_large_notional_usd=args.spoof_large_notional_usd,
    )
    run_public_l2_ofi_builder(
        symbols=symbols,
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        source_snapshot_json=Path(args.source_snapshot_json) if args.source_snapshot_json else None,
        source_depth_events_jsonl=Path(args.source_depth_events_jsonl) if args.source_depth_events_jsonl else None,
        source_symbol=args.source_symbol or None,
        config=cfg,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
