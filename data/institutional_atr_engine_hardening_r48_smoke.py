from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import List
from urllib.parse import urlencode
from urllib.request import urlopen, Request

from research.institutional_atr_engine import Candle, run_institutional_atr_hardening

DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT", "TRXUSDT"]
DEFAULT_INTERVALS = ["5m", "15m", "1h"]
BINANCE_PUBLIC_KLINES = "https://api.binance.com/api/v3/klines"


def fetch_klines(symbol: str, interval: str, limit: int) -> List[Candle]:
    params = urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    url = f"{BINANCE_PUBLIC_KLINES}?{params}"
    req = Request(url, headers={"User-Agent": "AlSultanBot-r48.9-r6-r1-public-diagnostic"})
    with urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    candles: List[Candle] = []
    for row in payload:
        candles.append(Candle(
            symbol=symbol,
            interval=interval,
            open_time=int(row[0]),
            open=float(row[1]),
            high=float(row[2]),
            low=float(row[3]),
            close=float(row[4]),
            volume=float(row[5]),
        ))
    return candles


def write_source_candles(candles: List[Candle], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["symbol", "interval", "open_time", "open", "high", "low", "close", "volume"])
        writer.writeheader()
        for c in candles:
            writer.writerow(c.__dict__)


def main() -> None:
    parser = argparse.ArgumentParser(description="r48.9-r6-r1 Institutional ATR Engine Hardening live public diagnostic")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    parser.add_argument("--intervals", default=",".join(DEFAULT_INTERVALS))
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--output-dir", default="memory/institutional_atr_engine_hardening")
    args = parser.parse_args()

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    intervals = [i.strip() for i in args.intervals.split(",") if i.strip()]
    output_dir = Path(args.output_dir)
    if output_dir.exists() and args.overwrite_output:
        for item in output_dir.glob("*"):
            if item.is_file():
                item.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    candles: List[Candle] = []
    request_count = 0
    success_count = 0
    failures: List[str] = []
    for interval in intervals:
        for symbol in symbols:
            request_count += 1
            if args.progress:
                print(f"fetching_public_klines symbol={symbol} interval={interval} limit={args.limit}")
            try:
                got = fetch_klines(symbol, interval, args.limit)
                candles.extend(got)
                success_count += 1
            except Exception as exc:
                failures.append(f"{symbol}:{interval}:{type(exc).__name__}:{exc}")

    write_source_candles(candles, output_dir / "r48_9_r6_r1_source_live_public_candles.csv")
    report = run_institutional_atr_hardening(candles, output_dir)
    report.update({
        "live_public_market_data_used": True,
        "historical_file_replay_only": False,
        "binance_public_klines_only": True,
        "public_endpoint_used": "/api/v3/klines",
        "request_count": request_count,
        "successful_public_response_count": success_count,
        "fetch_failure_count": len(failures),
        "fetch_failures": failures,
        "candle_count": len(candles),
    })
    report_path = output_dir / "r48_9_r6_r1_institutional_atr_hardening_report.json"
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)

    keys = [
        "institutional_atr_hardening_status",
        "institutional_atr_hardening_decision",
        "version",
        "live_public_market_data_used",
        "binance_public_klines_only",
        "request_count",
        "successful_public_response_count",
        "fetch_failure_count",
        "candle_count",
        "row_count",
        "warmup_complete_count",
        "symbol_count",
        "interval_count",
        "true_range_with_gaps_used",
        "causal_outlier_capping_used",
        "hybrid_capping_used",
        "wilder_rma_used",
        "ema_comparison_used",
        "natr_cross_symbol_scalar_created",
        "adaptive_lookback_used",
        "hysteresis_used",
        "shock_detection_used",
        "risk_scalar_contract_passed",
        "capped_row_percent",
        "shock_flag_percent",
        "median_natr_rma_percent",
        "median_natr_adaptive_percent",
        "no_repair_applied",
        "no_parameter_changes",
        "runtime_parameters_published",
        "paper_order_created",
        "real_order_created",
        "paper_trading_started",
        "live_trading",
        "blocker_summary",
        "output_dir",
        "report_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
