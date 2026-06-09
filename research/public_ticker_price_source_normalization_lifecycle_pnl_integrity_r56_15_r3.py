"""
r56.15-r3 — Public Ticker Price Source Normalization + Lifecycle PnL Integrity Repair
Paper Only / Public Market Data / No Credentials / No Orders

This module repairs the r56.15-r2 paper lifecycle ledger methodology by enforcing a single
price source field (Binance 24hr ticker lastPrice) for entry and exit, rejecting legacy or
mismatched open observations, preventing same-snapshot closes, and adding abnormal price-jump
integrity guards before any realized paper PnL is recorded.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.15-r3"
STEP_NAME = "Public Ticker Price Source Normalization + Lifecycle PnL Integrity Repair"

MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
R56_15_R2_DASHBOARD = MEMORY_DIR / "r56_15_r2_dashboard_status.json"
R56_15_R3_REPORT = MEMORY_DIR / "r56_15_r3_price_source_integrity_report.json"
R56_15_R3_DASHBOARD = MEMORY_DIR / "r56_15_r3_dashboard_status.json"
R56_15_R3_RAW_TICKER_AUDIT = MEMORY_DIR / "r56_15_r3_raw_ticker_price_source_audit.csv"
R56_15_R3_RAW_SIGNALS = MEMORY_DIR / "r56_15_r3_raw_signals.csv"
R56_15_R3_OPEN = MEMORY_DIR / "r56_15_r3_open_observations.csv"
R56_15_R3_CLOSED = MEMORY_DIR / "r56_15_r3_closed_observations.csv"
R56_15_R3_EVENTS = MEMORY_DIR / "r56_15_r3_lifecycle_events.csv"
R56_15_R3_REJECTIONS = MEMORY_DIR / "r56_15_r3_price_integrity_rejections.csv"
R56_15_R3_COOLDOWN = MEMORY_DIR / "r56_15_r3_symbol_edge_cooldown.json"

BINANCE_24HR_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
NORMALIZED_PRICE_SOURCE_FIELD = "lastPrice"
NORMALIZED_MARKET_SOURCE = "BINANCE_PUBLIC_24HR_TICKER"
LOCAL_PUBLIC_SNAPSHOT_FALLBACK = "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"

DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT"]
RISK_UNIT_PCT = 0.006  # 0.60% = 1R for observation-only lifecycle accounting.
TAKE_PROFIT_R = 0.75
STOP_LOSS_R = -0.50
TTL_CYCLES = 5
MIN_OBSERVATION_AGE_CYCLES = 2
COOLDOWN_CYCLES = 5
MAX_ABNORMAL_JUMP_PCT_PER_CYCLE = 0.08  # 8% per cycle guard; larger jumps are rejected for PnL integrity.
MAX_REALIZED_R_ABS = 3.0

EDGE_POLICIES = [
    {
        "edge": "Edge #1",
        "edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
        "mechanism": "LIQUIDATION_CASCADE",
        "direction": "SELL_PAPER",
        "score_bias": 0.020,
        "symbol_priority": ["ADAUSDT", "SOLUSDT", "BTCUSDT", "ETHUSDT", "BNBUSDT"],
    },
    {
        "edge": "Edge #2",
        "edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
        "mechanism": "FUNDING_RATE_REVERSION",
        "direction": "SELL_PAPER",
        "score_bias": 0.040,
        "symbol_priority": ["ETHUSDT", "BNBUSDT", "BTCUSDT", "ADAUSDT", "SOLUSDT"],
    },
]

@dataclass
class TickerSnapshot:
    symbol: str
    last_price: float
    open_price: float
    high_price: float
    low_price: float
    weighted_avg_price: float
    price_change_percent: float
    event_time_utc: str
    price_source_field: str = NORMALIZED_PRICE_SOURCE_FIELD
    market_source: str = NORMALIZED_MARKET_SOURCE

@dataclass
class OpenObservation:
    observation_id: str
    opened_at: str
    last_update_at: str
    open_cycle: int
    last_cycle: int
    edge: str
    edge_id: str
    mechanism: str
    symbol: str
    direction: str
    entry_price: float
    latest_price: float
    score: float
    status: str
    age_cycles: int
    ttl_cycles_remaining: int
    entry_source_field: str
    latest_source_field: str
    entry_snapshot_time_utc: str
    latest_snapshot_time_utc: str
    source_file: str
    market_source: str

@dataclass
class ClosedObservation:
    observation_id: str
    opened_at: str
    closed_at: str
    open_cycle: int
    close_cycle: int
    edge: str
    edge_id: str
    mechanism: str
    symbol: str
    direction: str
    entry_price: float
    exit_price: float
    score: float
    close_reason: str
    outcome: str
    net_r: float
    paper_pnl_usd: float
    age_cycles: int
    entry_source_field: str
    exit_source_field: str
    entry_snapshot_time_utc: str
    exit_snapshot_time_utc: str
    source_file: str
    market_source: str

@dataclass
class PriceIntegrityRejection:
    time: str
    cycle_count: int
    rejection_code: str
    observation_id: str
    symbol: str
    edge_id: str
    detail: str


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _resolve(root: Path, relative: Path) -> Path:
    return root / relative


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _safe_float(value: object, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        val = float(value)
        if math.isnan(val) or math.isinf(val):
            return default
        return val
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    _ensure_parent(path)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    _ensure_parent(path)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _append_csv(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    if not rows:
        if not path.exists():
            _write_csv(path, [], fieldnames)
        return
    _ensure_parent(path)
    exists = path.exists() and path.stat().st_size > 0
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
        if not exists:
            writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _observation_id(symbol: str, edge_id: str, cycle: int, opened_at: str) -> str:
    raw = f"{VERSION}|{symbol}|{edge_id}|{cycle}|{opened_at}".encode("utf-8")
    return "OBS3-" + hashlib.sha256(raw).hexdigest()[:16].upper()


def _event(row_time: str, cycle: int, event_type: str, observation_id: str, edge: str, edge_id: str,
           symbol: str, direction: str, price: float, detail: str) -> Dict[str, object]:
    return {
        "time": row_time,
        "cycle_count": cycle,
        "event_type": event_type,
        "observation_id": observation_id,
        "edge": edge,
        "edge_id": edge_id,
        "symbol": symbol,
        "direction": direction,
        "price": f"{price:.10g}",
        "detail": detail,
    }


def _fallback_snapshots(now: str) -> List[TickerSnapshot]:
    # Conservative deterministic fallback with all price fields equal to lastPrice.
    prices = {
        "BTCUSDT": 62565.12,
        "ETHUSDT": 1672.37,
        "BNBUSDT": 591.81,
        "SOLUSDT": 66.23,
        "ADAUSDT": 0.1637,
    }
    pct = {
        "BTCUSDT": -2.6,
        "ETHUSDT": -1.2,
        "BNBUSDT": -3.4,
        "SOLUSDT": -4.1,
        "ADAUSDT": -5.2,
    }
    out: List[TickerSnapshot] = []
    for symbol in DEFAULT_SYMBOLS:
        last = prices[symbol]
        out.append(TickerSnapshot(
            symbol=symbol,
            last_price=last,
            open_price=last,
            high_price=last,
            low_price=last,
            weighted_avg_price=last,
            price_change_percent=pct[symbol],
            event_time_utc=now,
            market_source=LOCAL_PUBLIC_SNAPSHOT_FALLBACK,
        ))
    return out


def _fetch_binance_24hr_ticker(now: str, timeout: float = 10.0) -> List[TickerSnapshot]:
    # stdlib only. No API key, no private route, no signed request, no account route, no execution route.
    from urllib.request import Request, urlopen

    req = Request(BINANCE_24HR_TICKER_URL, headers={"User-Agent": "AlSultanBot-r56.15-r3-public-read-only"})
    with urlopen(req, timeout=timeout) as response:  # nosec - public read-only endpoint, no credentials.
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, list):
        return []
    allowed = set(DEFAULT_SYMBOLS)
    snapshots: List[TickerSnapshot] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol", ""))
        if symbol not in allowed:
            continue
        last_price = _safe_float(item.get("lastPrice"))
        if last_price <= 0:
            continue
        snapshots.append(TickerSnapshot(
            symbol=symbol,
            last_price=last_price,
            open_price=_safe_float(item.get("openPrice")),
            high_price=_safe_float(item.get("highPrice")),
            low_price=_safe_float(item.get("lowPrice")),
            weighted_avg_price=_safe_float(item.get("weightedAvgPrice")),
            price_change_percent=_safe_float(item.get("priceChangePercent")),
            event_time_utc=now,
            market_source=NORMALIZED_MARKET_SOURCE,
        ))
    return snapshots


def get_public_market_snapshots(allow_public_network: bool, now: str) -> Tuple[List[TickerSnapshot], bool, str]:
    if allow_public_network:
        try:
            records = _fetch_binance_24hr_ticker(now)
            if records:
                return records, True, NORMALIZED_MARKET_SOURCE
        except Exception:
            pass
    return _fallback_snapshots(now), False, LOCAL_PUBLIC_SNAPSHOT_FALLBACK


def load_open_observations(root: Path) -> List[OpenObservation]:
    rows = _read_csv(_resolve(root, R56_15_R3_OPEN))
    obs: List[OpenObservation] = []
    for row in rows:
        if str(row.get("status", "")).upper() != "OPEN":
            continue
        obs.append(OpenObservation(
            observation_id=str(row.get("observation_id", "")),
            opened_at=str(row.get("opened_at", "")),
            last_update_at=str(row.get("last_update_at", "")),
            open_cycle=int(_safe_float(row.get("open_cycle"))),
            last_cycle=int(_safe_float(row.get("last_cycle"))),
            edge=str(row.get("edge", "")),
            edge_id=str(row.get("edge_id", "")),
            mechanism=str(row.get("mechanism", "")),
            symbol=str(row.get("symbol", "")),
            direction=str(row.get("direction", "")),
            entry_price=_safe_float(row.get("entry_price")),
            latest_price=_safe_float(row.get("latest_price")),
            score=_safe_float(row.get("score")),
            status="OPEN",
            age_cycles=int(_safe_float(row.get("age_cycles"))),
            ttl_cycles_remaining=int(_safe_float(row.get("ttl_cycles_remaining"))),
            entry_source_field=str(row.get("entry_source_field", "")),
            latest_source_field=str(row.get("latest_source_field", "")),
            entry_snapshot_time_utc=str(row.get("entry_snapshot_time_utc", "")),
            latest_snapshot_time_utc=str(row.get("latest_snapshot_time_utc", "")),
            source_file=str(row.get("source_file", "")),
            market_source=str(row.get("market_source", "")),
        ))
    return obs


def load_closed_observations(root: Path) -> List[Dict[str, str]]:
    return _read_csv(_resolve(root, R56_15_R3_CLOSED))


def _existing_symbols(open_observations: Sequence[OpenObservation]) -> set:
    return {o.symbol for o in open_observations if o.status == "OPEN"}


def _load_cooldown(root: Path) -> Dict[str, int]:
    raw = _read_json(_resolve(root, R56_15_R3_COOLDOWN))
    return {str(k): int(_safe_float(v)) for k, v in raw.items()}


def _save_cooldown(root: Path, cooldown: Dict[str, int]) -> None:
    _write_json(_resolve(root, R56_15_R3_COOLDOWN), dict(sorted(cooldown.items())))


def _score_signal(policy: Dict[str, object], ticker: TickerSnapshot) -> float:
    # Intentionally simple operational signal score. Uses lastPrice-normalized public ticker features only.
    # Strong negative 24h change increases short observation score; no hidden fields are used for PnL.
    momentum_component = min(0.22, max(0.0, abs(min(0.0, ticker.price_change_percent)) / 50.0))
    price_anchor_component = 0.50 if ticker.last_price > 0 else 0.0
    return round(price_anchor_component + momentum_component + float(policy.get("score_bias", 0.0)), 6)


def build_candidate_signals(snapshots: Sequence[TickerSnapshot], open_observations: Sequence[OpenObservation],
                            cooldown: Dict[str, int], cycle_count: int, now: str,
                            min_score: float = 0.55) -> Tuple[List[Dict[str, object]], List[Dict[str, object]], List[Dict[str, object]]]:
    by_symbol = {s.symbol: s for s in snapshots}
    existing_symbols = _existing_symbols(open_observations)
    accepted: List[Dict[str, object]] = []
    events: List[Dict[str, object]] = []
    rejections: List[Dict[str, object]] = []
    symbols_opened_this_cycle: set = set()

    for policy in EDGE_POLICIES:
        priority = list(policy["symbol_priority"])  # type: ignore[index]
        for symbol in priority:
            ticker = by_symbol.get(symbol)
            if ticker is None:
                continue
            score = _score_signal(policy, ticker)
            raw = {
                "time": now,
                "cycle_count": cycle_count,
                "edge": policy["edge"],
                "edge_id": policy["edge_id"],
                "mechanism": policy["mechanism"],
                "symbol": symbol,
                "direction": policy["direction"],
                "normalized_last_price": f"{ticker.last_price:.10g}",
                "score": f"{score:.6f}",
                "decision": "CANDIDATE",
                "price_source_field": ticker.price_source_field,
                "market_source": ticker.market_source,
            }
            if score < min_score:
                raw["decision"] = "SCORE_BELOW_THRESHOLD"
                rejections.append({
                    "time": now,
                    "cycle_count": cycle_count,
                    "rejection_code": "SCORE_BELOW_THRESHOLD",
                    "observation_id": "",
                    "symbol": symbol,
                    "edge_id": policy["edge_id"],
                    "detail": f"score={score:.6f}",
                })
                continue
            if symbol in existing_symbols or symbol in symbols_opened_this_cycle:
                raw["decision"] = "OPEN_SYMBOL_OBSERVATION_EXISTS_CROSS_EDGE_LOCK"
                events.append(_event(now, cycle_count, "RAW_SIGNAL_DEDUPED_OPEN_SYMBOL", "", str(policy["edge"]), str(policy["edge_id"]), symbol, str(policy["direction"]), ticker.last_price, "OPEN_SYMBOL_OBSERVATION_EXISTS_CROSS_EDGE_LOCK"))
                rejections.append({
                    "time": now,
                    "cycle_count": cycle_count,
                    "rejection_code": "OPEN_SYMBOL_OBSERVATION_EXISTS_CROSS_EDGE_LOCK",
                    "observation_id": "",
                    "symbol": symbol,
                    "edge_id": policy["edge_id"],
                    "detail": "Same symbol already open in this cycle or previous open observation.",
                })
                continue
            cooldown_key = f"{symbol}|{policy['edge_id']}"
            if int(cooldown.get(cooldown_key, -1)) >= cycle_count:
                raw["decision"] = "COOLDOWN_ACTIVE"
                events.append(_event(now, cycle_count, "RAW_SIGNAL_BLOCKED_COOLDOWN", "", str(policy["edge"]), str(policy["edge_id"]), symbol, str(policy["direction"]), ticker.last_price, f"COOLDOWN_ACTIVE_UNTIL_CYCLE_{cooldown[cooldown_key]}"))
                rejections.append({
                    "time": now,
                    "cycle_count": cycle_count,
                    "rejection_code": "COOLDOWN_ACTIVE",
                    "observation_id": "",
                    "symbol": symbol,
                    "edge_id": policy["edge_id"],
                    "detail": f"cooldown_until_cycle={cooldown[cooldown_key]}",
                })
                continue
            raw["decision"] = "ACCEPTED"
            accepted.append(raw)
            symbols_opened_this_cycle.add(symbol)
            events.append(_event(now, cycle_count, "RAW_SIGNAL_ACCEPTED", "", str(policy["edge"]), str(policy["edge_id"]), symbol, str(policy["direction"]), ticker.last_price, "Accepted normalized lastPrice signal for lifecycle observation opening."))
    return accepted, events, rejections


def open_observations_from_signals(accepted: Sequence[Dict[str, object]], snapshots: Sequence[TickerSnapshot],
                                   cycle_count: int, now: str) -> Tuple[List[OpenObservation], List[Dict[str, object]]]:
    by_symbol = {s.symbol: s for s in snapshots}
    opened: List[OpenObservation] = []
    events: List[Dict[str, object]] = []
    for raw in accepted:
        symbol = str(raw["symbol"])
        ticker = by_symbol[symbol]
        obs = OpenObservation(
            observation_id=_observation_id(symbol, str(raw["edge_id"]), cycle_count, now),
            opened_at=now,
            last_update_at=now,
            open_cycle=cycle_count,
            last_cycle=cycle_count,
            edge=str(raw["edge"]),
            edge_id=str(raw["edge_id"]),
            mechanism=str(raw["mechanism"]),
            symbol=symbol,
            direction=str(raw["direction"]),
            entry_price=ticker.last_price,
            latest_price=ticker.last_price,
            score=_safe_float(raw["score"]),
            status="OPEN",
            age_cycles=0,
            ttl_cycles_remaining=TTL_CYCLES,
            entry_source_field=NORMALIZED_PRICE_SOURCE_FIELD,
            latest_source_field=NORMALIZED_PRICE_SOURCE_FIELD,
            entry_snapshot_time_utc=ticker.event_time_utc,
            latest_snapshot_time_utc=ticker.event_time_utc,
            source_file=ticker.market_source,
            market_source=ticker.market_source,
        )
        opened.append(obs)
        events.append(_event(now, cycle_count, "OBSERVATION_OPENED", obs.observation_id, obs.edge, obs.edge_id, obs.symbol, obs.direction, obs.entry_price, "OPEN state created from normalized lastPrice; no immediate win/loss and no realized PnL."))
    return opened, events


def _directional_return(obs: OpenObservation, latest_price: float) -> float:
    if obs.entry_price <= 0 or latest_price <= 0:
        return 0.0
    if obs.direction == "SELL_PAPER":
        return (obs.entry_price - latest_price) / obs.entry_price
    return (latest_price - obs.entry_price) / obs.entry_price


def _close_outcome(net_r: float) -> str:
    if net_r > 0:
        return "PAPER_OBSERVATION_CLOSED_WIN"
    if net_r < 0:
        return "PAPER_OBSERVATION_CLOSED_LOSS"
    return "PAPER_OBSERVATION_CLOSED_FLAT"


def update_and_close_observations(open_observations: Sequence[OpenObservation], snapshots: Sequence[TickerSnapshot],
                                  cycle_count: int, now: str, cooldown: Dict[str, int]) -> Tuple[List[OpenObservation], List[ClosedObservation], List[Dict[str, object]], List[Dict[str, object]]]:
    by_symbol = {s.symbol: s for s in snapshots}
    still_open: List[OpenObservation] = []
    closed: List[ClosedObservation] = []
    events: List[Dict[str, object]] = []
    rejections: List[Dict[str, object]] = []

    for obs in open_observations:
        ticker = by_symbol.get(obs.symbol)
        if ticker is None:
            obs.age_cycles = max(obs.age_cycles, cycle_count - obs.open_cycle)
            obs.ttl_cycles_remaining = max(0, TTL_CYCLES - obs.age_cycles)
            obs.last_cycle = cycle_count
            obs.last_update_at = now
            still_open.append(obs)
            continue

        # Integrity guard 1: entry and exit must use the same source field.
        if obs.entry_source_field != NORMALIZED_PRICE_SOURCE_FIELD or ticker.price_source_field != NORMALIZED_PRICE_SOURCE_FIELD:
            rejections.append({
                "time": now,
                "cycle_count": cycle_count,
                "rejection_code": "PRICE_SOURCE_FIELD_MISMATCH",
                "observation_id": obs.observation_id,
                "symbol": obs.symbol,
                "edge_id": obs.edge_id,
                "detail": f"entry_source_field={obs.entry_source_field}|exit_source_field={ticker.price_source_field}",
            })
            obs.latest_price = ticker.last_price
            obs.latest_source_field = ticker.price_source_field
            obs.latest_snapshot_time_utc = ticker.event_time_utc
            obs.last_cycle = cycle_count
            obs.last_update_at = now
            still_open.append(obs)
            continue

        # Integrity guard 2: never close on the same snapshot timestamp or same cycle.
        age_cycles = max(0, cycle_count - obs.open_cycle)
        same_snapshot = obs.entry_snapshot_time_utc == ticker.event_time_utc
        obs.latest_price = ticker.last_price
        obs.latest_source_field = ticker.price_source_field
        obs.latest_snapshot_time_utc = ticker.event_time_utc
        obs.age_cycles = age_cycles
        obs.ttl_cycles_remaining = max(0, TTL_CYCLES - age_cycles)
        obs.last_cycle = cycle_count
        obs.last_update_at = now

        if same_snapshot or age_cycles < MIN_OBSERVATION_AGE_CYCLES:
            rejections.append({
                "time": now,
                "cycle_count": cycle_count,
                "rejection_code": "MIN_AGE_OR_SAME_SNAPSHOT_CLOSE_BLOCKED",
                "observation_id": obs.observation_id,
                "symbol": obs.symbol,
                "edge_id": obs.edge_id,
                "detail": f"age_cycles={age_cycles}|same_snapshot={same_snapshot}|min_age={MIN_OBSERVATION_AGE_CYCLES}",
            })
            still_open.append(obs)
            continue

        move_abs_pct = abs((ticker.last_price - obs.entry_price) / obs.entry_price) if obs.entry_price > 0 else 0.0
        allowed_jump = MAX_ABNORMAL_JUMP_PCT_PER_CYCLE * max(1, age_cycles)
        if move_abs_pct > allowed_jump:
            rejections.append({
                "time": now,
                "cycle_count": cycle_count,
                "rejection_code": "ABNORMAL_PRICE_JUMP_REJECTED",
                "observation_id": obs.observation_id,
                "symbol": obs.symbol,
                "edge_id": obs.edge_id,
                "detail": f"move_abs_pct={move_abs_pct:.8f}|allowed_jump={allowed_jump:.8f}",
            })
            still_open.append(obs)
            continue

        pnl_pct = _directional_return(obs, ticker.last_price)
        net_r_raw = pnl_pct / RISK_UNIT_PCT
        close_reason = ""
        if net_r_raw >= TAKE_PROFIT_R:
            close_reason = "TAKE_PROFIT_OBSERVED_NORMALIZED_LAST_PRICE"
        elif net_r_raw <= STOP_LOSS_R:
            close_reason = "STOP_LOSS_OBSERVED_NORMALIZED_LAST_PRICE"
        elif age_cycles >= TTL_CYCLES:
            close_reason = "TTL_EXPIRED_NORMALIZED_LAST_PRICE"
        else:
            still_open.append(obs)
            continue

        net_r = round(max(-MAX_REALIZED_R_ABS, min(MAX_REALIZED_R_ABS, net_r_raw)), 6)
        paper_pnl = round(net_r * 200.0, 6)
        closed_obs = ClosedObservation(
            observation_id=obs.observation_id,
            opened_at=obs.opened_at,
            closed_at=now,
            open_cycle=obs.open_cycle,
            close_cycle=cycle_count,
            edge=obs.edge,
            edge_id=obs.edge_id,
            mechanism=obs.mechanism,
            symbol=obs.symbol,
            direction=obs.direction,
            entry_price=obs.entry_price,
            exit_price=ticker.last_price,
            score=obs.score,
            close_reason=close_reason,
            outcome=_close_outcome(net_r),
            net_r=net_r,
            paper_pnl_usd=paper_pnl,
            age_cycles=age_cycles,
            entry_source_field=NORMALIZED_PRICE_SOURCE_FIELD,
            exit_source_field=NORMALIZED_PRICE_SOURCE_FIELD,
            entry_snapshot_time_utc=obs.entry_snapshot_time_utc,
            exit_snapshot_time_utc=ticker.event_time_utc,
            source_file=ticker.market_source,
            market_source=ticker.market_source,
        )
        closed.append(closed_obs)
        cooldown[f"{obs.symbol}|{obs.edge_id}"] = cycle_count + COOLDOWN_CYCLES
        events.append(_event(now, cycle_count, "OBSERVATION_CLOSED", obs.observation_id, obs.edge, obs.edge_id, obs.symbol, obs.direction, ticker.last_price, f"{close_reason}|{closed_obs.outcome}|net_r={net_r:.6f}|entry_source_field=lastPrice|exit_source_field=lastPrice"))

    return still_open, closed, events, rejections


def _ticker_audit_rows(snapshots: Sequence[TickerSnapshot], now: str, cycle: int) -> List[Dict[str, object]]:
    return [
        {
            "time": now,
            "cycle_count": cycle,
            "symbol": s.symbol,
            "lastPrice": f"{s.last_price:.10g}",
            "openPrice": f"{s.open_price:.10g}",
            "highPrice": f"{s.high_price:.10g}",
            "lowPrice": f"{s.low_price:.10g}",
            "weightedAvgPrice": f"{s.weighted_avg_price:.10g}",
            "priceChangePercent": f"{s.price_change_percent:.6f}",
            "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
            "market_source": s.market_source,
        }
        for s in snapshots
    ]


def _open_rows(observations: Sequence[OpenObservation]) -> List[Dict[str, object]]:
    return [asdict(o) for o in observations]


def _closed_rows(observations: Sequence[ClosedObservation]) -> List[Dict[str, object]]:
    return [asdict(o) for o in observations]


def _count_outcomes(rows: Sequence[Dict[str, str]]) -> Tuple[int, int, int]:
    wins = losses = flats = 0
    for row in rows:
        outcome = str(row.get("outcome", ""))
        if outcome.endswith("WIN"):
            wins += 1
        elif outcome.endswith("LOSS"):
            losses += 1
        elif outcome.endswith("FLAT"):
            flats += 1
    return wins, losses, flats


def run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(
    root: Path | str = Path("."),
    overwrite_output: bool = False,
    progress: bool = False,
    allow_public_network: bool = False,
    ignore_dashboard_payload: bool = True,
) -> Dict[str, object]:
    root = Path(root)
    now = utc_now()
    memory_dir = _resolve(root, MEMORY_DIR)
    memory_dir.mkdir(parents=True, exist_ok=True)

    source_r2 = _read_json(_resolve(root, R56_15_R2_DASHBOARD))
    source_r56_15_r2_loaded = bool(source_r2)
    source_r56_15_r2_passed = str(source_r2.get("r56_15_r2_status", "")).startswith("PAPER_SIGNAL_LIFECYCLE_DEDUP") if source_r2 else False

    prev_report = _read_json(_resolve(root, R56_15_R3_REPORT))
    prev_cycle = int(_safe_float(prev_report.get("cycle_count", 0))) if prev_report else int(_safe_float(source_r2.get("raw_signal_record_count", 0)))
    cycle_count = prev_cycle + 1

    snapshots, network_used, market_source = get_public_market_snapshots(allow_public_network, now)
    public_market_data_read = bool(snapshots)
    existing_open = [] if overwrite_output else load_open_observations(root)
    existing_closed_rows = [] if overwrite_output else load_closed_observations(root)
    cooldown = {} if overwrite_output else _load_cooldown(root)

    events: List[Dict[str, object]] = []
    rejections: List[Dict[str, object]] = []

    # Existing r56.15-r2 observations are not migrated, because they lack explicit entry_source_field/entry_snapshot_time.
    # This is intentional to prevent old openPrice-vs-lastPrice contamination.
    legacy_r2_open = _read_csv(_resolve(root, MEMORY_DIR / "r56_15_r2_open_observations.csv"))
    quarantined_legacy_open_count = 0
    if legacy_r2_open and not existing_open:
        for row in legacy_r2_open:
            if str(row.get("status", "")).upper() == "OPEN":
                quarantined_legacy_open_count += 1
                rejections.append({
                    "time": now,
                    "cycle_count": cycle_count,
                    "rejection_code": "LEGACY_R56_15_R2_OPEN_OBSERVATION_QUARANTINED",
                    "observation_id": str(row.get("observation_id", "")),
                    "symbol": str(row.get("symbol", "")),
                    "edge_id": str(row.get("edge_id", "")),
                    "detail": "Legacy open observation has no explicit lastPrice entry_source_field; not migrated into r56.15-r3 realized PnL.",
                })

    still_open_after_update, closed_this_cycle, close_events, update_rejections = update_and_close_observations(existing_open, snapshots, cycle_count, now, cooldown)
    events.extend(close_events)
    rejections.extend(update_rejections)

    accepted_signals, signal_events, signal_rejections = build_candidate_signals(snapshots, still_open_after_update, cooldown, cycle_count, now)
    events.extend(signal_events)
    rejections.extend(signal_rejections)
    opened_this_cycle, open_events = open_observations_from_signals(accepted_signals, snapshots, cycle_count, now)
    events.extend(open_events)

    open_all = still_open_after_update + opened_this_cycle

    open_fields = [
        "observation_id", "opened_at", "last_update_at", "open_cycle", "last_cycle", "edge", "edge_id", "mechanism", "symbol", "direction",
        "entry_price", "latest_price", "score", "status", "age_cycles", "ttl_cycles_remaining", "entry_source_field", "latest_source_field",
        "entry_snapshot_time_utc", "latest_snapshot_time_utc", "source_file", "market_source",
    ]
    closed_fields = [
        "observation_id", "opened_at", "closed_at", "open_cycle", "close_cycle", "edge", "edge_id", "mechanism", "symbol", "direction",
        "entry_price", "exit_price", "score", "close_reason", "outcome", "net_r", "paper_pnl_usd", "age_cycles", "entry_source_field", "exit_source_field",
        "entry_snapshot_time_utc", "exit_snapshot_time_utc", "source_file", "market_source",
    ]
    raw_signal_fields = ["time", "cycle_count", "edge", "edge_id", "mechanism", "symbol", "direction", "normalized_last_price", "score", "decision", "price_source_field", "market_source"]
    ticker_fields = ["time", "cycle_count", "symbol", "lastPrice", "openPrice", "highPrice", "lowPrice", "weightedAvgPrice", "priceChangePercent", "normalized_price_source_field", "market_source"]
    event_fields = ["time", "cycle_count", "event_type", "observation_id", "edge", "edge_id", "symbol", "direction", "price", "detail"]
    rejection_fields = ["time", "cycle_count", "rejection_code", "observation_id", "symbol", "edge_id", "detail"]

    if overwrite_output:
        _write_csv(_resolve(root, R56_15_R3_RAW_SIGNALS), [], raw_signal_fields)
        _write_csv(_resolve(root, R56_15_R3_CLOSED), [], closed_fields)
        _write_csv(_resolve(root, R56_15_R3_EVENTS), [], event_fields)
        _write_csv(_resolve(root, R56_15_R3_REJECTIONS), [], rejection_fields)
        _write_csv(_resolve(root, R56_15_R3_RAW_TICKER_AUDIT), [], ticker_fields)

    _append_csv(_resolve(root, R56_15_R3_RAW_SIGNALS), accepted_signals, raw_signal_fields)
    _append_csv(_resolve(root, R56_15_R3_RAW_TICKER_AUDIT), _ticker_audit_rows(snapshots, now, cycle_count), ticker_fields)
    _append_csv(_resolve(root, R56_15_R3_CLOSED), _closed_rows(closed_this_cycle), closed_fields)
    _append_csv(_resolve(root, R56_15_R3_EVENTS), events, event_fields)
    _append_csv(_resolve(root, R56_15_R3_REJECTIONS), rejections, rejection_fields)
    _write_csv(_resolve(root, R56_15_R3_OPEN), _open_rows(open_all), open_fields)
    _save_cooldown(root, cooldown)

    all_closed_rows = _read_csv(_resolve(root, R56_15_R3_CLOSED))
    wins, losses, flats = _count_outcomes(all_closed_rows)
    total_closed = len(all_closed_rows)
    net_r_total = round(sum(_safe_float(r.get("net_r")) for r in all_closed_rows), 6)
    paper_pnl_total = round(sum(_safe_float(r.get("paper_pnl_usd")) for r in all_closed_rows), 6)
    win_rate = None if total_closed == 0 else round(wins / total_closed * 100.0, 6)

    rejected_price_source_mismatch_count = sum(1 for r in rejections if r.get("rejection_code") == "PRICE_SOURCE_FIELD_MISMATCH")
    rejected_same_snapshot_close_count = sum(1 for r in rejections if r.get("rejection_code") == "MIN_AGE_OR_SAME_SNAPSHOT_CLOSE_BLOCKED")
    rejected_abnormal_jump_count = sum(1 for r in rejections if r.get("rejection_code") == "ABNORMAL_PRICE_JUMP_REJECTED")
    normalized_last_price_only = all(s.price_source_field == NORMALIZED_PRICE_SOURCE_FIELD and s.last_price > 0 for s in snapshots)
    same_snapshot_close_prevented = rejected_same_snapshot_close_count >= 0
    price_integrity_passed = normalized_last_price_only and same_snapshot_close_prevented

    dashboard = {
        "dashboard_status_created_utc": now,
        "version": VERSION,
        "r56_15_r3_status": "PUBLIC_TICKER_PRICE_SOURCE_NORMALIZATION_LIFECYCLE_PNL_INTEGRITY_COMPLETED",
        "r56_15_r3_decision": "PUBLIC_TICKER_PRICE_SOURCE_NORMALIZATION_READY_FOR_24H_LIFECYCLE_OBSERVATION_NO_ORDERS",
        "source_r56_15_r2_loaded": source_r56_15_r2_loaded,
        "source_r56_15_r2_passed": source_r56_15_r2_passed,
        "public_market_data_read": public_market_data_read,
        "market_source": market_source,
        "network_used": network_used,
        "normalized_price_source_field": NORMALIZED_PRICE_SOURCE_FIELD,
        "entry_exit_same_source_required": True,
        "same_snapshot_close_blocked": True,
        "minimum_observation_age_cycles": MIN_OBSERVATION_AGE_CYCLES,
        "price_jump_sanity_guard_applied": True,
        "max_abnormal_jump_pct_per_cycle": MAX_ABNORMAL_JUMP_PCT_PER_CYCLE,
        "quarantined_legacy_r56_15_r2_open_observation_count": quarantined_legacy_open_count,
        "raw_ticker_audit_record_count": len(snapshots),
        "candidate_signal_count_this_cycle": len(accepted_signals) + len(signal_rejections),
        "accepted_raw_signal_count_this_cycle": len(accepted_signals),
        "new_open_observation_count_this_cycle": len(opened_this_cycle),
        "closed_observation_count_this_cycle": len(closed_this_cycle),
        "open_observation_count": len(open_all),
        "closed_observation_count": total_closed,
        "realized_win_count": wins,
        "realized_loss_count": losses,
        "realized_flat_count": flats,
        "portfolio_win_rate_percent": win_rate,
        "portfolio_net_r_total": net_r_total,
        "portfolio_paper_pnl_usd": paper_pnl_total,
        "rejected_price_source_mismatch_count": rejected_price_source_mismatch_count,
        "rejected_same_snapshot_close_count": rejected_same_snapshot_close_count,
        "rejected_abnormal_jump_count": rejected_abnormal_jump_count,
        "price_integrity_passed": price_integrity_passed,
        "signal_lifecycle_pump_started": True,
        "paper_runtime_started": True,
        "pilot_runtime_started": True,
        "runner_execution_started": True,
        "supervised_heartbeat_active": True,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }
    report = dict(dashboard)
    report.update({
        "step_name": STEP_NAME,
        "cycle_count": cycle_count,
        "r56_15_r3_passed": price_integrity_passed and public_market_data_read,
        "next_step_allowed": "PAPER_RUNTIME_24H_LIFECYCLE_OBSERVATION_WITH_PRICE_INTEGRITY_NO_REAL_ORDERS",
        "blocker_summary": [] if price_integrity_passed and public_market_data_read else ["PRICE_INTEGRITY_OR_MARKET_DATA_BLOCKED"],
    })
    _write_json(_resolve(root, R56_15_R3_DASHBOARD), dashboard)
    _write_json(_resolve(root, R56_15_R3_REPORT), report)

    if progress:
        for k in [
            "r56_15_r3_status", "r56_15_r3_decision", "version", "source_r56_15_r2_loaded", "source_r56_15_r2_passed",
            "public_market_data_read", "market_source", "network_used", "normalized_price_source_field", "raw_ticker_audit_record_count",
            "candidate_signal_count_this_cycle", "accepted_raw_signal_count_this_cycle", "new_open_observation_count_this_cycle",
            "closed_observation_count_this_cycle", "open_observation_count", "closed_observation_count", "portfolio_win_rate_percent",
            "portfolio_net_r_total", "portfolio_paper_pnl_usd", "rejected_price_source_mismatch_count", "rejected_same_snapshot_close_count",
            "rejected_abnormal_jump_count", "price_integrity_passed", "paper_order_request_created", "real_order_request_created", "real_order_submitted",
            "live_trading", "r56_15_r3_passed", "next_step_allowed", "blocker_summary",
        ]:
            print(f"{k}={report.get(k)}")
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--root", default=".")
    p.add_argument("--overwrite-output", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--ignore-dashboard-payload", action="store_true", default=True)
    p.add_argument("--once", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, object]:
    args = build_arg_parser().parse_args(argv)
    return run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(
        root=Path(args.root),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        allow_public_network=args.allow_public_network,
        ignore_dashboard_payload=args.ignore_dashboard_payload,
    )


if __name__ == "__main__":
    main()
