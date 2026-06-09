"""r51.0 Extended Public AggTrade Collection wrapper.

This is the public-network collection phase for r51. It reuses the approved
r48.9-r8-r3 event-tape builder with a 1,000,000 aggTrade target per symbol,
while preserving the same information-bar parameters and hard safety exclusions.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from research.institutional_event_time_bars import Trade, csv_header, load_trades_from_csv
from research.institutional_extended_event_tape_builder import DEFAULT_SYMBOLS, fetch_paginated_agg_trades_for_symbol
from research.institutional_extended_imbalance_bar_coverage_expansion import build_r8_r3_config, run_extended_imbalance_bar_coverage_expansion

VERSION = "0.45.7.51-r51.0"
DEFAULT_OUTPUT_DIR = Path("memory/edge_evidence_extended_data_r51")
BINANCE_PUBLIC_BASE = "https://api.binance.com"
BINANCE_PUBLIC_AGG_TRADES = BINANCE_PUBLIC_BASE + "/api/v3/aggTrades"
TARGET_AGG_TRADES_PER_SYMBOL = 1_000_000


def fetch_binance_agg_trade_page(symbol: str, limit: int, from_id: Optional[int]) -> Sequence[Dict[str, object]]:
    params: Dict[str, object] = {"symbol": symbol.upper(), "limit": int(limit)}
    if from_id is not None:
        params["fromId"] = int(from_id)
    url = f"{BINANCE_PUBLIC_AGG_TRADES}?{urlencode(params)}"
    req = Request(url, headers={"User-Agent": "AlSultanBot-r51-extended-public-aggtrade-collection"})
    with urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_symbols(value: str) -> List[str]:
    return [s.strip().upper() for s in value.split(",") if s.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="r51.0 Extended Public AggTrade Collection / Public Data Only / No Orders")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--source-trades", default="", help="Optional local aggTrade CSV. Kline/timeframe/candle columns are rejected upstream.")
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--target-trades-per-symbol", type=int, default=TARGET_AGG_TRADES_PER_SYMBOL)
    parser.add_argument("--smoke", action="store_true", help="Use 50,000 target trades per symbol for a quick public-data smoke run.")
    parser.add_argument("--page-limit", type=int, default=1_000)
    parser.add_argument("--max-pages-per-symbol", type=int, default=1_100)
    parser.add_argument("--throttle-seconds", type=float, default=0.05)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    target = 50_000 if args.smoke else args.target_trades_per_symbol
    cfg = build_r8_r3_config(
        target_agg_trades_per_symbol=target,
        page_limit=args.page_limit,
        max_pages_per_symbol=max(args.max_pages_per_symbol, int(target / max(args.page_limit, 1)) + 25),
        throttle_seconds=args.throttle_seconds,
        min_trades_per_symbol=40_000 if args.smoke else 900_000,
        min_information_bars_per_symbol_bar_type=120 if args.smoke else 2_600,
        min_total_information_bars=12_000 if args.smoke else 70_000,
    )

    output_dir = Path(args.output_dir)
    source_trades_path = output_dir / "r51_0_extended_public_agg_trades.csv"
    trades: List[Trade] = []
    pagination_rows = []
    failures: List[str] = []
    request_count = 0
    success_count = 0
    network_used = False
    source_header: List[str] = []

    if args.source_trades:
        source_path = Path(args.source_trades)
        source_header = csv_header(source_path)
        trades = load_trades_from_csv(source_path, strict_no_klines=True)
        source_trades_path = source_path
        if args.progress:
            print(f"loading_source_trades={source_path}")
            print("network_fetch_disabled=True")
    else:
        network_used = True
        for symbol in _parse_symbols(args.symbols):
            got, manifest = fetch_paginated_agg_trades_for_symbol(symbol, fetch_binance_agg_trade_page, cfg, progress=args.progress)
            trades.extend(got)
            pagination_rows.append(manifest)
            request_count += manifest.pages_requested
            success_count += manifest.pages_succeeded
            if manifest.failure_summary:
                failures.append(manifest.failure_summary)
        source_header = ["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"]

    report = run_extended_imbalance_bar_coverage_expansion(
        trades,
        output_dir=output_dir,
        cfg=cfg,
        overwrite_output=args.overwrite_output,
        network_used=network_used,
        request_count=request_count,
        successful_public_response_count=success_count,
        fetch_failures=failures,
        pagination_rows=pagination_rows,
        source_header=source_header,
        source_trades_path=source_trades_path,
    )

    report["version"] = VERSION
    report["r51_0_collection_status"] = "EXTENDED_PUBLIC_AGGTRADE_COLLECTION_COMPLETED"
    report["r51_0_collection_decision"] = "READY_FOR_R51_EDGE_EVIDENCE_RECONSTRUCTION" if report.get("r9_r1_atr_geometry_allowed_for_review") else "HELD_FOR_EXTENDED_SAMPLE_REMEDIATION"
    report["r51_target_agg_trades_per_symbol"] = target
    report["paper_start_allowed"] = False
    report["real_order_created"] = False
    report["paper_order_created"] = False
    report["live_trading"] = False
    out_report = output_dir / "r51_0_extended_public_aggtrade_collection_report.json"
    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    aliases = {
        "r48_9_r8_r3_extended_information_bars.csv": "r51_0_extended_information_bars.csv",
        "r48_9_r8_r3_extended_public_agg_trades.csv": "r51_0_extended_public_agg_trades.csv",
        "r48_9_r8_r3_information_bar_coverage.csv": "r51_0_information_bar_coverage.csv",
        "r48_9_r8_r3_pagination_manifest.csv": "r51_0_pagination_manifest.csv",
    }
    for src, dst in aliases.items():
        src_path = output_dir / src
        if src_path.exists():
            (output_dir / dst).write_text(src_path.read_text(encoding="utf-8"), encoding="utf-8")

    keys = [
        "r51_0_collection_status", "r51_0_collection_decision", "version", "network_used", "public_network_requests_executed",
        "request_count", "successful_public_response_count", "fetch_failure_count", "r51_target_agg_trades_per_symbol",
        "source_trade_count", "information_bar_count", "coverage_failure_count", "r9_r1_atr_geometry_allowed_for_review",
        "paper_order_created", "real_order_created", "paper_trading_started", "live_trading", "blocker_summary",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
