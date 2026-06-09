from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from research.institutional_event_time_bars import Trade, csv_header, load_trades_from_csv
from research.institutional_extended_event_tape_builder import (
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SOURCE_TRADES_PATH,
    DEFAULT_SYMBOLS,
    BINANCE_PUBLIC_AGG_TRADES_PATH,
    ExtendedTapeConfig,
    fetch_paginated_agg_trades_for_symbol,
    report_print_keys,
    run_extended_event_tape_builder,
)

BINANCE_PUBLIC_BASE = "https://api.binance.com"
BINANCE_PUBLIC_AGG_TRADES = BINANCE_PUBLIC_BASE + "/api/v3/aggTrades"


def fetch_binance_agg_trade_page(symbol: str, limit: int, from_id: Optional[int]) -> Sequence[Dict[str, object]]:
    params = {"symbol": symbol.upper(), "limit": int(limit)}
    if from_id is not None:
        params["fromId"] = int(from_id)
    url = f"{BINANCE_PUBLIC_AGG_TRADES}?{urlencode(params)}"
    req = Request(url, headers={"User-Agent": "AlSultanBot-r48.9-r8-r2-extended-event-tape-public-diagnostic"})
    with urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_symbols(value: str) -> List[str]:
    return [s.strip().upper() for s in value.split(",") if s.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="r48.9-r8-r2 Extended Institutional Event Tape Builder — paginated public aggTrades, no replay, no orders"
    )
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--source-trades", default="", help="Optional local trade CSV. Strictly rejects kline/timeframe/candle columns.")
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--target-trades-per-symbol", type=int, default=25_000)
    parser.add_argument("--smoke", action="store_true", help="Use 5,000 target trades per symbol and relaxed diagnostic thresholds.")
    parser.add_argument("--page-limit", type=int, default=1_000)
    parser.add_argument("--max-pages-per-symbol", type=int, default=30)
    parser.add_argument("--throttle-seconds", type=float, default=0.05)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--min-trades-per-symbol", type=int, default=20_000)
    parser.add_argument("--min-information-bars-per-symbol-bar-type", type=int, default=120)
    parser.add_argument("--min-total-information-bars", type=int, default=6_000)
    parser.add_argument("--target-tick-count", type=int, default=75)
    parser.add_argument("--target-trade-count-for-calibration", type=int, default=75)
    parser.add_argument("--adaptive-dollar-target-window", type=int, default=75)
    parser.add_argument("--imbalance-initial-expected-ticks", type=int, default=75)
    parser.add_argument("--imbalance-min-ticks", type=int, default=15)
    parser.add_argument("--imbalance-max-ticks", type=int, default=500)
    parser.add_argument("--fractional-diff-d", type=float, default=0.45)
    parser.add_argument("--fractional-diff-threshold", type=float, default=1e-2)
    args = parser.parse_args()

    target_trades = 5_000 if args.smoke else args.target_trades_per_symbol
    min_trades = 4_000 if args.smoke else args.min_trades_per_symbol
    min_bars = 40 if args.smoke else args.min_information_bars_per_symbol_bar_type
    min_total_bars = 1_500 if args.smoke else args.min_total_information_bars
    max_pages = max(args.max_pages_per_symbol, int(target_trades / max(args.page_limit, 1)) + 5)

    cfg = ExtendedTapeConfig(
        target_agg_trades_per_symbol=target_trades,
        page_limit=args.page_limit,
        max_pages_per_symbol=max_pages,
        throttle_seconds=args.throttle_seconds,
        min_trades_per_symbol=min_trades,
        min_information_bars_per_symbol_bar_type=min_bars,
        min_total_information_bars=min_total_bars,
        target_tick_count=args.target_tick_count,
        target_trade_count_for_calibration=args.target_trade_count_for_calibration,
        adaptive_dollar_target_window=args.adaptive_dollar_target_window,
        imbalance_initial_expected_ticks=args.imbalance_initial_expected_ticks,
        imbalance_min_ticks=args.imbalance_min_ticks,
        imbalance_max_ticks=args.imbalance_max_ticks,
        fractional_diff_d=args.fractional_diff_d,
        fractional_diff_threshold=args.fractional_diff_threshold,
    )

    output_dir = Path(args.output_dir)
    source_trades_path = output_dir / "r48_9_r8_r2_extended_public_agg_trades.csv"
    trades: List[Trade] = []
    pagination_rows = []
    failures: List[str] = []
    request_count = 0
    success_count = 0
    network_used = False
    source_header: List[str] = []

    if args.source_trades:
        source_path = Path(args.source_trades)
        if args.progress:
            print(f"loading_source_trades={source_path}")
            print("network_fetch_disabled=True")
        source_header = csv_header(source_path)
        trades = load_trades_from_csv(source_path, strict_no_klines=True)
        source_trades_path = source_path
    else:
        symbols = _parse_symbols(args.symbols)
        network_used = True
        for symbol in symbols:
            got, page_manifest = fetch_paginated_agg_trades_for_symbol(
                symbol,
                fetch_binance_agg_trade_page,
                cfg,
                progress=args.progress,
            )
            trades.extend(got)
            pagination_rows.append(page_manifest)
            request_count += page_manifest.pages_requested
            success_count += page_manifest.pages_succeeded
            if page_manifest.failure_summary:
                failures.append(page_manifest.failure_summary)
        source_header = ["symbol", "trade_id", "timestamp_ms", "price", "quantity", "is_buyer_maker"]

    if args.progress:
        print(f"writing_output_dir={output_dir}")
        print("fixed_timeframe_klines_strictly_rejected=True")
        print("sample_overwrite_prevention_enabled=True")
        print("replay_validation_disabled=True")
        print("runtime_publish_disabled=True")
        print("paper_start_disabled=True")
        print("orders_disabled=True")

    report = run_extended_event_tape_builder(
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
    for key in report_print_keys():
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
