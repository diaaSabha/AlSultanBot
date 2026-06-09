"""Robust local CSV loader.

No network calls are performed. The loader reads only local files and infers
symbol/timeframe from row columns or file names.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from data.candle import Candle

SYMBOL_PATTERN = re.compile(r"(BTCUSDT|ETHUSDT|BNBUSDT|SOLUSDT|XRPUSDT|ADAUSDT|DOGEUSDT|LINKUSDT|AVAXUSDT)")
TIMEFRAME_PATTERN = re.compile(r"(^|[_\-])(5m|15m|1h)([_\-.]|$)", re.IGNORECASE)


def _parse_int(value: object) -> Optional[int]:
    try:
        if value is None or value == "":
            return None
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _parse_float(value: object) -> Optional[float]:
    try:
        if value is None or value == "":
            return None
        return float(str(value))
    except (TypeError, ValueError):
        return None


def _first_present(row: dict[str, str], names: Sequence[str]) -> object:
    for name in names:
        if name in row and row[name] != "":
            return row[name]
    return None


def infer_symbol_timeframe(path: Path, row: dict[str, str]) -> Tuple[Optional[str], Optional[str]]:
    symbol = str(_first_present(row, ["symbol", "Symbol", "pair", "market"]) or "").upper() or None
    timeframe = str(_first_present(row, ["timeframe", "interval", "Timeframe"]) or "").lower() or None
    if not symbol:
        match = SYMBOL_PATTERN.search(path.name.upper())
        symbol = match.group(1) if match else None
    if not timeframe:
        match = TIMEFRAME_PATTERN.search(path.name)
        timeframe = match.group(2).lower() if match else None
    return symbol, timeframe


def load_candles_from_csv(path: str | Path) -> List[Candle]:
    source_path = Path(path)
    candles: List[Candle] = []
    with source_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            symbol, timeframe = infer_symbol_timeframe(source_path, row)
            open_time = _parse_int(_first_present(row, ["open_time", "open_time_ms", "timestamp", "time", "Open time"]))
            open_price = _parse_float(_first_present(row, ["open", "Open"]))
            high = _parse_float(_first_present(row, ["high", "High"]))
            low = _parse_float(_first_present(row, ["low", "Low"]))
            close = _parse_float(_first_present(row, ["close", "Close"]))
            volume = _parse_float(_first_present(row, ["volume", "Volume"]))
            if None in {symbol, timeframe, open_time, open_price, high, low, close, volume}:
                continue
            candle = Candle(
                symbol=str(symbol),
                timeframe=str(timeframe),
                open_time_ms=int(open_time),
                open=float(open_price),
                high=float(high),
                low=float(low),
                close=float(close),
                volume=float(volume),
            )
            try:
                candle.validate()
            except ValueError:
                continue
            candles.append(candle)
    candles.sort(key=lambda item: item.open_time_ms)
    return candles


def load_local_matrix(directory: str | Path) -> List[Candle]:
    base = Path(directory)
    if not base.exists():
        return []
    all_candles: List[Candle] = []
    for path in sorted(base.rglob("*.csv")):
        all_candles.extend(load_candles_from_csv(path))
    return all_candles


def group_by_symbol_timeframe(candles: Iterable[Candle]) -> dict[tuple[str, str], list[Candle]]:
    grouped: dict[tuple[str, str], list[Candle]] = {}
    for candle in candles:
        grouped.setdefault((candle.symbol, candle.timeframe), []).append(candle)
    for values in grouped.values():
        values.sort(key=lambda item: item.open_time_ms)
    return grouped
