from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from research.institutional_event_time_bars import (
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SOURCE_TRADES_PATH,
    InformationBarConfig,
    Trade,
    csv_header,
    load_execution_fills_from_csv,
    load_l2_quotes_from_csv,
    load_portfolio_exposures_from_csv,
    load_trades_from_csv,
    report_print_keys,
    run_institutional_event_time_bars_rebuild,
    write_trades_to_csv,
)

DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "TRXUSDT"]
BINANCE_PUBLIC_AGG_TRADES = "https://api.binance.com/api/v3/aggTrades"


def fetch_public_agg_trades(symbol: str, limit: int) -> List[Trade]:
    params = urlencode({"symbol": symbol.upper(), "limit": int(limit)})
    url = f"{BINANCE_PUBLIC_AGG_TRADES}?{params}"
    req = Request(url, headers={"User-Agent": "AlSultanBot-r48.9-r8-r1-event-time-public-diagnostic"})
    with urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    out: List[Trade] = []
    for row in payload:
        out.append(Trade(
            symbol=symbol.upper(),
            trade_id=int(row["a"]),
            timestamp_ms=int(row["T"]),
            price=float(row["p"]),
            quantity=float(row["q"]),
            is_buyer_maker=bool(row.get("m", False)),
        ))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="r48.9-r8-r1 Strict Institutional Event-Time Information Bars + Final Mile Contracts — no replay, no orders"
    )
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--source-trades", default="")
    parser.add_argument("--source-l2", default="")
    parser.add_argument("--source-executions", default="")
    parser.add_argument("--source-exposures", default="")
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--target-tick-count", type=int, default=75)
    parser.add_argument("--target-trade-count-for-calibration", type=int, default=75)
    parser.add_argument("--adaptive-dollar-target-window", type=int, default=75)
    parser.add_argument("--adaptive-dollar-target-multiplier", type=float, default=1.0)
    parser.add_argument("--imbalance-initial-expected-ticks", type=int, default=75)
    parser.add_argument("--imbalance-min-ticks", type=int, default=15)
    parser.add_argument("--imbalance-max-ticks", type=int, default=500)
    parser.add_argument("--fractional-diff-d", type=float, default=0.45)
    parser.add_argument("--fractional-diff-threshold", type=float, default=1e-2)
    parser.add_argument("--micro-ofi-window-ms", type=int, default=100)
    parser.add_argument("--tca-ema-alpha", type=float, default=0.20)
    parser.add_argument("--beta-threshold", type=float, default=0.30)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    source_path = Path(args.source_trades) if args.source_trades else DEFAULT_SOURCE_TRADES_PATH
    trades: List[Trade] = []
    request_count = 0
    success_count = 0
    failures: List[str] = []
    network_used = False
    source_header: List[str] = []

    if args.source_trades:
        if args.progress:
            print(f"loading_source_trades={source_path}")
            print("network_fetch_disabled=True")
        source_header = csv_header(source_path)
        trades = load_trades_from_csv(source_path, strict_no_klines=True)
    else:
        symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
        network_used = True
        for symbol in symbols:
            request_count += 1
            if args.progress:
                print(f"fetching_public_aggTrades symbol={symbol} limit={args.limit}")
            try:
                got = fetch_public_agg_trades(symbol, args.limit)
                trades.extend(got)
                success_count += 1
            except Exception as exc:
                failures.append(f"{symbol}:{type(exc).__name__}:{exc}")
        write_trades_to_csv(trades, source_path)
        source_header = csv_header(source_path)

    if args.progress:
        print(f"writing_output_dir={output_dir}")
        print("fixed_timeframe_klines_strictly_rejected=True")
        print("replay_validation_disabled=True")
        print("runtime_publish_disabled=True")
        print("paper_start_disabled=True")
        print("orders_disabled=True")

    cfg = InformationBarConfig(
        target_tick_count=args.target_tick_count,
        target_trade_count_for_calibration=args.target_trade_count_for_calibration,
        adaptive_dollar_target_window=args.adaptive_dollar_target_window,
        adaptive_dollar_target_multiplier=args.adaptive_dollar_target_multiplier,
        imbalance_initial_expected_ticks=args.imbalance_initial_expected_ticks,
        imbalance_min_ticks=args.imbalance_min_ticks,
        imbalance_max_ticks=args.imbalance_max_ticks,
        fractional_diff_d=args.fractional_diff_d,
        fractional_diff_threshold=args.fractional_diff_threshold,
        micro_ofi_window_ms=args.micro_ofi_window_ms,
        tca_ema_alpha=args.tca_ema_alpha,
        beta_threshold=args.beta_threshold,
    )

    l2_quotes = load_l2_quotes_from_csv(Path(args.source_l2), strict_no_klines=True) if args.source_l2 else []
    fills = load_execution_fills_from_csv(Path(args.source_executions)) if args.source_executions else []
    exposures = load_portfolio_exposures_from_csv(Path(args.source_exposures)) if args.source_exposures else []

    report = run_institutional_event_time_bars_rebuild(
        trades,
        output_dir=output_dir,
        cfg=cfg,
        overwrite_output=args.overwrite_output,
        network_used=network_used,
        request_count=request_count,
        successful_public_response_count=success_count,
        fetch_failures=failures,
        source_header=source_header,
        l2_quotes=l2_quotes,
        fills=fills,
        exposures=exposures,
    )
    for key in report_print_keys():
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
