"""
r56.15-r2 — Paper Signal Lifecycle + De-Dup + Position State Repair
Paper Only / Public Market Data / No Credentials / No Orders

This module converts raw public-market paper signals into a proper paper observation
lifecycle. It deliberately does NOT create paper order requests, real order requests,
signed/private requests, or live trading actions.

Key repairs vs r56.15-r1:
- no immediate win/loss at signal time
- OPEN/CLOSED observation state
- no same-cycle duplicate symbol across edges by default
- no duplicate edge+symbol while an observation is OPEN
- cooldown after close
- realized PnL only on CLOSED observations
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.56-r56.15-r2"
STEP_NAME = "Paper Signal Lifecycle + De-Dup + Position State Repair"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
READ_ONLY_DASHBOARD_DIR = Path("memory") / "read_only_live_public_paper_dashboard_control_center"

R56_14_REPORT = MEMORY_DIR / "r56_14_report.json"
R56_15_REPORT = MEMORY_DIR / "r56_15_report.json"
R56_15_DASHBOARD_STATUS = MEMORY_DIR / "r56_15_dashboard_status.json"
R56_15_HEARTBEAT = MEMORY_DIR / "r56_15_supervised_heartbeat.json"
R56_15_LEDGER = MEMORY_DIR / "r56_15_paper_runtime_pilot_ledger.csv"
R56_15_R1_REPORT = MEMORY_DIR / "r56_15_r1_live_public_paper_signal_pump_report.json"
R56_15_R1_SIGNAL_LEDGER = MEMORY_DIR / "r56_15_r1_signal_pump_ledger.csv"

R56_15_R2_REPORT = MEMORY_DIR / "r56_15_r2_paper_signal_lifecycle_dedup_report.json"
R56_15_R2_DASHBOARD_STATUS = MEMORY_DIR / "r56_15_r2_dashboard_status.json"
R56_15_R2_MARKET_SNAPSHOT = MEMORY_DIR / "r56_15_r2_market_snapshot.csv"
R56_15_R2_RAW_SIGNAL_LEDGER = MEMORY_DIR / "r56_15_r2_raw_signal_ledger.csv"
R56_15_R2_OPEN_OBSERVATIONS = MEMORY_DIR / "r56_15_r2_open_observations.csv"
R56_15_R2_CLOSED_OBSERVATIONS = MEMORY_DIR / "r56_15_r2_closed_observations.csv"
R56_15_R2_LIFECYCLE_EVENTS = MEMORY_DIR / "r56_15_r2_lifecycle_events.csv"
R56_15_R2_COOLDOWN_STATE = MEMORY_DIR / "r56_15_r2_cooldown_state.json"
R56_15_R2_PID = MEMORY_DIR / "r56_15_r2_lifecycle_pump.pid"
R56_15_R2_NEXT_COMMANDS = MEMORY_DIR / "r56_15_r2_next_review_commands.txt"

PORTFOLIO_MANIFEST = MEMORY_DIR / "r56_6_portfolio_manifest.json"
DASHBOARD_API_PAYLOAD = READ_ONLY_DASHBOARD_DIR / "dashboard_api_payload.json"

DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT"]
DEFAULT_PAPER_RISK_USD = 200.0

STANDARD_LEDGER_FIELDS = ["time", "edge", "symbol", "direction", "entry", "exit", "outcome", "net_r", "source_file"]
RAW_SIGNAL_FIELDS = [
    "time",
    "cycle_count",
    "event_type",
    "edge",
    "edge_id",
    "mechanism",
    "symbol",
    "direction",
    "entry_price",
    "score",
    "dedup_reason",
    "source_file",
    "market_source",
]
OPEN_OBSERVATION_FIELDS = [
    "observation_id",
    "opened_at",
    "last_update_at",
    "open_cycle",
    "last_cycle",
    "edge",
    "edge_id",
    "mechanism",
    "symbol",
    "direction",
    "entry_price",
    "latest_price",
    "score",
    "status",
    "age_cycles",
    "ttl_cycles_remaining",
    "source_file",
    "market_source",
]
CLOSED_OBSERVATION_FIELDS = [
    "observation_id",
    "opened_at",
    "closed_at",
    "open_cycle",
    "close_cycle",
    "edge",
    "edge_id",
    "mechanism",
    "symbol",
    "direction",
    "entry_price",
    "exit_price",
    "score",
    "close_reason",
    "outcome",
    "net_r",
    "paper_pnl_usd",
    "age_cycles",
    "source_file",
    "market_source",
]
LIFECYCLE_EVENT_FIELDS = [
    "time",
    "cycle_count",
    "event_type",
    "observation_id",
    "edge",
    "edge_id",
    "symbol",
    "direction",
    "price",
    "detail",
]


@dataclass(frozen=True)
class MarketSnapshot:
    symbol: str
    price: float
    change_pct_24h: float
    quote_volume: float
    source: str


@dataclass(frozen=True)
class EdgePolicy:
    edge: str
    edge_id: str
    direction: str
    mechanism: str
    monitoring_tier: str
    symbols: Tuple[str, ...]
    min_score: float
    min_abs_change_pct: float


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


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


def _safe_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def read_json(path: Path, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if not path.exists():
        return dict(default or {})
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else dict(default or {})
    except Exception:
        return dict(default or {})


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)


def ensure_csv(path: Path, fields: Sequence[str], overwrite: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if overwrite or not path.exists() or path.stat().st_size == 0:
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(fields))
            writer.writeheader()


def append_csv_rows(path: Path, fields: Sequence[str], rows: Iterable[Dict[str, Any]]) -> int:
    ensure_csv(path, fields)
    count = 0
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fields), extrasaction="ignore")
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})
            count += 1
    return count


def write_csv_rows(path: Path, fields: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    ensure_csv(path, fields, overwrite=True)
    if rows:
        append_csv_rows(path, fields, rows)


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return [row for row in csv.DictReader(fh) if any(str(v or "").strip() for v in row.values())]


def load_source_state() -> Tuple[Dict[str, Any], List[str]]:
    blockers: List[str] = []
    r56_15 = read_json(R56_15_DASHBOARD_STATUS)
    r56_15_report = read_json(R56_15_REPORT)
    r56_14 = read_json(R56_14_REPORT)
    r56_15_r1 = read_json(R56_15_R1_REPORT)

    source_r56_15_loaded = bool(r56_15) or bool(r56_15_report)
    source_r56_15_pilot_started = bool(
        _safe_bool(r56_15.get("paper_runtime_started"))
        or _safe_bool(r56_15_report.get("r56_15_passed"))
        or _safe_bool(r56_15_r1.get("source_r56_15_pilot_started"))
    )
    source_r56_14_passed = bool(
        _safe_bool(r56_14.get("r56_14_passed"))
        or _safe_bool(r56_15_report.get("source_r56_14_passed"))
        or _safe_bool(r56_15_r1.get("source_r56_14_passed"))
    )
    source_r56_15_r1_loaded = bool(r56_15_r1) or R56_15_R1_SIGNAL_LEDGER.exists()
    source_r56_15_r1_passed = bool(
        _safe_bool(r56_15_r1.get("r56_15_r1_passed"))
        or _safe_bool(r56_15.get("signal_pump_started"))
        or R56_15_R1_SIGNAL_LEDGER.exists()
    )
    pilot_runtime_started = bool(
        _safe_bool(r56_15.get("pilot_runtime_started"))
        or _safe_bool(r56_15_report.get("pilot_runtime_started"))
        or _safe_bool(r56_15_r1.get("pilot_runtime_started"))
    )
    runner_execution_started = bool(
        _safe_bool(r56_15.get("runner_execution_started"))
        or _safe_bool(r56_15_report.get("runner_execution_started"))
        or _safe_bool(r56_15_r1.get("runner_execution_started"))
    )

    if not source_r56_15_loaded:
        blockers.append("SOURCE_R56_15_STATE_NOT_LOADED")
    if not source_r56_15_pilot_started:
        blockers.append("SOURCE_R56_15_PILOT_NOT_STARTED")
    if not source_r56_14_passed:
        blockers.append("SOURCE_R56_14_NOT_CONFIRMED")
    if not source_r56_15_r1_loaded:
        blockers.append("SOURCE_R56_15_R1_NOT_LOADED")
    if not source_r56_15_r1_passed:
        blockers.append("SOURCE_R56_15_R1_NOT_PASSED")
    if not pilot_runtime_started:
        blockers.append("PILOT_RUNTIME_NOT_STARTED")
    if not runner_execution_started:
        blockers.append("RUNNER_EXECUTION_NOT_STARTED")

    payload = {
        "source_r56_15_state_loaded": source_r56_15_loaded,
        "source_r56_15_pilot_started": source_r56_15_pilot_started,
        "source_r56_14_passed": source_r56_14_passed,
        "source_r56_15_r1_loaded": source_r56_15_r1_loaded,
        "source_r56_15_r1_passed": source_r56_15_r1_passed,
        "pilot_runtime_started": pilot_runtime_started,
        "runner_execution_started": runner_execution_started,
        "source_r56_15_decision": r56_15.get("r56_15_decision") or r56_15_report.get("r56_15_decision"),
        "source_r56_15_r1_decision": r56_15_r1.get("r56_15_r1_decision") or r56_15.get("r56_15_r1_decision"),
        "source_r56_15_r1_total_signal_count": _safe_int(r56_15_r1.get("total_signal_count") or r56_15.get("total_signal_count"), 0),
    }
    return payload, blockers


def default_edge_policies() -> List[EdgePolicy]:
    return [
        EdgePolicy(
            edge="Edge #1",
            edge_id="EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
            direction="SHORT",
            mechanism="LIQUIDATION_CASCADE",
            monitoring_tier="STANDARD",
            symbols=("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT"),
            min_score=0.52,
            min_abs_change_pct=0.15,
        ),
        EdgePolicy(
            edge="Edge #2",
            edge_id="EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
            direction="SHORT",
            mechanism="FUNDING_RATE_REVERSION",
            monitoring_tier="STRICT",
            symbols=("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT"),
            min_score=0.54,
            min_abs_change_pct=0.20,
        ),
    ]


def load_edge_policies() -> List[EdgePolicy]:
    manifest = read_json(PORTFOLIO_MANIFEST)
    policies = default_edge_policies()
    edges = manifest.get("edges") or manifest.get("edge_catalog") or []
    if isinstance(edges, list) and edges:
        enriched: List[EdgePolicy] = []
        for i, base in enumerate(policies):
            src = edges[i] if i < len(edges) and isinstance(edges[i], dict) else {}
            symbols = tuple(src.get("symbols") or src.get("allowed_symbols") or base.symbols)
            enriched.append(
                EdgePolicy(
                    edge=src.get("edge") or src.get("name") or base.edge,
                    edge_id=src.get("edge_id") or src.get("id") or base.edge_id,
                    direction=str(src.get("direction") or base.direction).upper(),
                    mechanism=src.get("mechanism") or base.mechanism,
                    monitoring_tier=src.get("monitoring_tier") or base.monitoring_tier,
                    symbols=symbols,
                    min_score=base.min_score,
                    min_abs_change_pct=base.min_abs_change_pct,
                )
            )
        return enriched
    return policies


def load_market_snapshots_from_dashboard_payload() -> List[MarketSnapshot]:
    data = read_json(DASHBOARD_API_PAYLOAD)
    candidates: List[Any] = []
    for key in ("market_snapshots", "markets", "market", "snapshots", "rows"):
        value = data.get(key)
        if isinstance(value, list):
            candidates = value
            break
    snapshots: List[MarketSnapshot] = []
    for row in candidates:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol") or row.get("Symbol") or "").upper().replace("/", "")
        if not symbol.endswith("USDT"):
            continue
        price = _safe_float(row.get("last_price") or row.get("price") or row.get("Last Price") or row.get("last"), 0.0)
        change = _safe_float(row.get("change_pct_24h") or row.get("24h_pct") or row.get("24h %") or row.get("change"), 0.0)
        volume = _safe_float(row.get("quote_volume") or row.get("Quote Volume") or row.get("volume") or row.get("quoteVolume"), 0.0)
        if price > 0:
            snapshots.append(MarketSnapshot(symbol=symbol, price=price, change_pct_24h=change, quote_volume=volume, source=str(DASHBOARD_API_PAYLOAD)))
    return snapshots


def load_market_snapshots_from_csv(path: Path) -> List[MarketSnapshot]:
    if not path.exists():
        return []
    snapshots: List[MarketSnapshot] = []
    for row in read_csv_rows(path):
        symbol = str(row.get("symbol") or row.get("Symbol") or "").upper().replace("/", "")
        price = _safe_float(row.get("price") or row.get("last_price") or row.get("Last Price"), 0.0)
        change = _safe_float(row.get("change_pct_24h") or row.get("24h_pct") or row.get("24h %"), 0.0)
        volume = _safe_float(row.get("quote_volume") or row.get("volume") or row.get("Quote Volume"), 0.0)
        if symbol and price > 0:
            snapshots.append(MarketSnapshot(symbol=symbol, price=price, change_pct_24h=change, quote_volume=volume, source=str(path)))
    return snapshots


def fetch_binance_public_tickers(symbols: Sequence[str], timeout_seconds: float = 8.0) -> List[MarketSnapshot]:
    url = "https://api.binance.com/api/v3/ticker/24hr"
    snapshots: List[MarketSnapshot] = []
    wanted = {s.upper() for s in symbols}
    with urllib.request.urlopen(url, timeout=timeout_seconds) as resp:  # nosec: public read-only endpoint
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, list):
        return []
    for row in payload:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol", "")).upper()
        if symbol not in wanted:
            continue
        price = _safe_float(row.get("lastPrice"), 0.0)
        change = _safe_float(row.get("priceChangePercent"), 0.0)
        volume = _safe_float(row.get("quoteVolume"), 0.0)
        if price > 0:
            snapshots.append(MarketSnapshot(symbol=symbol, price=price, change_pct_24h=change, quote_volume=volume, source="BINANCE_PUBLIC_24HR_TICKER"))
    return snapshots


def deterministic_public_like_fallback() -> List[MarketSnapshot]:
    return [
        MarketSnapshot("BTCUSDT", 73822.0, 0.24, 501_390_258.21, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("ETHUSDT", 2018.98, -0.02, 201_661_712.28, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("BNBUSDT", 723.29, 7.21, 468_839_892.41, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("SOLUSDT", 82.63, 0.23, 77_762_594.91, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
        MarketSnapshot("ADAUSDT", 0.24, 0.55, 12_330_338.88, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"),
    ]


def load_market_snapshots(args: argparse.Namespace, policies: Sequence[EdgePolicy]) -> Tuple[List[MarketSnapshot], bool, str]:
    if args.market_snapshot_csv:
        snapshots = load_market_snapshots_from_csv(Path(args.market_snapshot_csv))
        if snapshots:
            return snapshots, False, "LOCAL_MARKET_SNAPSHOT_CSV"

    symbols = sorted({s for p in policies for s in p.symbols} or set(DEFAULT_SYMBOLS))
    if args.allow_public_network and args.prefer_public_network:
        try:
            snapshots = fetch_binance_public_tickers(symbols, timeout_seconds=float(args.public_timeout_seconds))
            if snapshots:
                return snapshots, True, "BINANCE_PUBLIC_24HR_TICKER"
        except Exception:
            pass

    if not args.ignore_dashboard_payload:
        snapshots = load_market_snapshots_from_dashboard_payload()
        if snapshots:
            return snapshots, False, "LOCAL_DASHBOARD_PUBLIC_PAYLOAD"

    if args.allow_public_network:
        try:
            snapshots = fetch_binance_public_tickers(symbols, timeout_seconds=float(args.public_timeout_seconds))
            if snapshots:
                return snapshots, True, "BINANCE_PUBLIC_24HR_TICKER"
        except Exception:
            pass

    if args.local_public_fallback:
        snapshots = deterministic_public_like_fallback()
        if snapshots:
            return snapshots, False, "LOCAL_PUBLIC_SNAPSHOT_FALLBACK"

    return [], False, "NONE"


def write_market_snapshot_csv(path: Path, snapshots: Sequence[MarketSnapshot]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["time", "symbol", "price", "change_pct_24h", "quote_volume", "source"])
        writer.writeheader()
        now = utc_now()
        for snap in snapshots:
            writer.writerow(
                {
                    "time": now,
                    "symbol": snap.symbol,
                    "price": f"{snap.price:.10f}".rstrip("0").rstrip("."),
                    "change_pct_24h": f"{snap.change_pct_24h:.6f}",
                    "quote_volume": f"{snap.quote_volume:.2f}",
                    "source": snap.source,
                }
            )


def compute_score(policy: EdgePolicy, snap: MarketSnapshot) -> float:
    abs_change = abs(snap.change_pct_24h)
    volume_score = min(0.10, math.log10(max(snap.quote_volume, 1.0)) / 100.0)
    move_score = min(0.30, abs_change / 25.0)
    tier_bonus = 0.02 if policy.monitoring_tier.upper() == "STRICT" else 0.0
    mechanism_bonus = 0.02 if "FUNDING" in policy.mechanism.upper() and snap.change_pct_24h > 0 else 0.0
    return round(0.45 + volume_score + move_score + tier_bonus + mechanism_bonus, 6)


def signal_direction(policy: EdgePolicy) -> str:
    return "SELL_PAPER" if policy.direction.upper() in {"SHORT", "SELL", "SELL_PAPER"} else "BUY_PAPER"


def observation_key(edge_id: str, symbol: str) -> str:
    return f"{edge_id}|{symbol}"


def symbol_key(symbol: str) -> str:
    return symbol.upper()


def make_observation_id(edge_id: str, symbol: str, cycle_count: int, opened_at: str) -> str:
    seed = f"{VERSION}|{edge_id}|{symbol}|{cycle_count}|{opened_at}"
    return "OBS-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16].upper()


def read_open_observations() -> List[Dict[str, Any]]:
    rows = read_csv_rows(R56_15_R2_OPEN_OBSERVATIONS)
    return [row for row in rows if str(row.get("status", "")).upper() == "OPEN"]


def read_closed_observations() -> List[Dict[str, Any]]:
    return read_csv_rows(R56_15_R2_CLOSED_OBSERVATIONS)


def load_cooldown_state() -> Dict[str, int]:
    state = read_json(R56_15_R2_COOLDOWN_STATE)
    return {str(k): _safe_int(v, 0) for k, v in state.items()}


def save_cooldown_state(state: Dict[str, int]) -> None:
    write_json(R56_15_R2_COOLDOWN_STATE, {k: int(v) for k, v in state.items()})


def build_signal_candidates(policies: Sequence[EdgePolicy], snapshots: Sequence[MarketSnapshot]) -> List[Dict[str, Any]]:
    by_symbol = {s.symbol: s for s in snapshots}
    candidates: List[Dict[str, Any]] = []
    for policy in policies:
        for symbol in policy.symbols:
            snap = by_symbol.get(symbol)
            if not snap:
                continue
            score = compute_score(policy, snap)
            if score >= policy.min_score and abs(snap.change_pct_24h) >= policy.min_abs_change_pct:
                candidates.append(
                    {
                        "edge": policy.edge,
                        "edge_id": policy.edge_id,
                        "mechanism": policy.mechanism,
                        "symbol": snap.symbol,
                        "direction": signal_direction(policy),
                        "entry_price": snap.price,
                        "score": score,
                        "source_file": snap.source,
                        "market_source": snap.source,
                        "monitoring_tier": policy.monitoring_tier,
                        "change_pct_24h": snap.change_pct_24h,
                        "quote_volume": snap.quote_volume,
                    }
                )
    candidates.sort(
        key=lambda row: (
            _safe_float(row.get("score"), 0.0),
            abs(_safe_float(row.get("change_pct_24h"), 0.0)),
            _safe_float(row.get("quote_volume"), 0.0),
        ),
        reverse=True,
    )
    return candidates


def net_r_for_price(direction: str, entry_price: float, exit_price: float, stop_percent: float) -> float:
    if entry_price <= 0 or stop_percent <= 0:
        return 0.0
    raw_return = (exit_price - entry_price) / entry_price
    signed_return = -raw_return if direction == "SELL_PAPER" else raw_return
    return round(signed_return / stop_percent, 6)


def close_reason_for_observation(obs: Dict[str, Any], latest_price: float, cycle_count: int, args: argparse.Namespace) -> Tuple[bool, str, str, float]:
    entry = _safe_float(obs.get("entry_price"), 0.0)
    direction = str(obs.get("direction", ""))
    age_cycles = max(0, cycle_count - _safe_int(obs.get("open_cycle"), cycle_count))
    net_r = net_r_for_price(direction, entry, latest_price, float(args.observation_stop_percent))
    if net_r >= float(args.take_profit_r):
        return True, "TAKE_PROFIT_OBSERVED", "PAPER_OBSERVATION_CLOSED_WIN", net_r
    if net_r <= -abs(float(args.stop_loss_r)):
        return True, "STOP_LOSS_OBSERVED", "PAPER_OBSERVATION_CLOSED_LOSS", net_r
    if age_cycles >= int(args.ttl_cycles):
        if net_r > 0:
            outcome = "PAPER_OBSERVATION_CLOSED_WIN"
        elif net_r < 0:
            outcome = "PAPER_OBSERVATION_CLOSED_LOSS"
        else:
            outcome = "PAPER_OBSERVATION_CLOSED_FLAT"
        return True, "TTL_EXPIRED", outcome, net_r
    return False, "OBSERVATION_STILL_OPEN", "PAPER_OBSERVATION_OPEN", net_r


def update_existing_observations(
    open_rows: Sequence[Dict[str, Any]],
    snapshots: Sequence[MarketSnapshot],
    cycle_count: int,
    args: argparse.Namespace,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int]]:
    by_symbol = {s.symbol: s for s in snapshots}
    still_open: List[Dict[str, Any]] = []
    closed: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []
    cooldown_updates: Dict[str, int] = {}
    now = utc_now()

    for obs in open_rows:
        symbol = str(obs.get("symbol", "")).upper()
        snap = by_symbol.get(symbol)
        if not snap:
            obs = dict(obs)
            obs["last_update_at"] = now
            obs["last_cycle"] = cycle_count
            still_open.append(obs)
            events.append(
                {
                    "time": now,
                    "cycle_count": cycle_count,
                    "event_type": "OBSERVATION_NO_SNAPSHOT_HELD_OPEN",
                    "observation_id": obs.get("observation_id", ""),
                    "edge": obs.get("edge", ""),
                    "edge_id": obs.get("edge_id", ""),
                    "symbol": symbol,
                    "direction": obs.get("direction", ""),
                    "price": "",
                    "detail": "No current snapshot for open observation symbol.",
                }
            )
            continue

        should_close, reason, outcome, net_r = close_reason_for_observation(obs, snap.price, cycle_count, args)
        age_cycles = max(0, cycle_count - _safe_int(obs.get("open_cycle"), cycle_count))
        if should_close:
            closed_row = {
                "observation_id": obs.get("observation_id", ""),
                "opened_at": obs.get("opened_at", ""),
                "closed_at": now,
                "open_cycle": obs.get("open_cycle", ""),
                "close_cycle": cycle_count,
                "edge": obs.get("edge", ""),
                "edge_id": obs.get("edge_id", ""),
                "mechanism": obs.get("mechanism", ""),
                "symbol": symbol,
                "direction": obs.get("direction", ""),
                "entry_price": obs.get("entry_price", ""),
                "exit_price": f"{snap.price:.10f}".rstrip("0").rstrip("."),
                "score": obs.get("score", ""),
                "close_reason": reason,
                "outcome": outcome,
                "net_r": f"{net_r:.6f}",
                "paper_pnl_usd": f"{round(net_r * DEFAULT_PAPER_RISK_USD, 6):.6f}",
                "age_cycles": age_cycles,
                "source_file": snap.source,
                "market_source": snap.source,
            }
            closed.append(closed_row)
            cooldown_updates[observation_key(str(obs.get("edge_id", "")), symbol)] = cycle_count + int(args.cooldown_cycles)
            events.append(
                {
                    "time": now,
                    "cycle_count": cycle_count,
                    "event_type": "OBSERVATION_CLOSED",
                    "observation_id": obs.get("observation_id", ""),
                    "edge": obs.get("edge", ""),
                    "edge_id": obs.get("edge_id", ""),
                    "symbol": symbol,
                    "direction": obs.get("direction", ""),
                    "price": f"{snap.price:.10f}".rstrip("0").rstrip("."),
                    "detail": f"{reason}|{outcome}|net_r={net_r:.6f}",
                }
            )
        else:
            updated = dict(obs)
            updated["last_update_at"] = now
            updated["last_cycle"] = cycle_count
            updated["latest_price"] = f"{snap.price:.10f}".rstrip("0").rstrip(".")
            updated["age_cycles"] = age_cycles
            updated["ttl_cycles_remaining"] = max(0, int(args.ttl_cycles) - age_cycles)
            updated["status"] = "OPEN"
            updated["source_file"] = snap.source
            updated["market_source"] = snap.source
            still_open.append(updated)
            events.append(
                {
                    "time": now,
                    "cycle_count": cycle_count,
                    "event_type": "OBSERVATION_UPDATED_OPEN",
                    "observation_id": obs.get("observation_id", ""),
                    "edge": obs.get("edge", ""),
                    "edge_id": obs.get("edge_id", ""),
                    "symbol": symbol,
                    "direction": obs.get("direction", ""),
                    "price": f"{snap.price:.10f}".rstrip("0").rstrip("."),
                    "detail": f"net_r_unrealized={net_r:.6f}",
                }
            )
    return still_open, closed, events, cooldown_updates


def select_new_observations(
    candidates: Sequence[Dict[str, Any]],
    open_rows_after_update: Sequence[Dict[str, Any]],
    cooldown_state: Dict[str, int],
    cycle_count: int,
    args: argparse.Namespace,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], int, int, int]:
    now = utc_now()
    active_edge_symbol = {observation_key(str(row.get("edge_id", "")), str(row.get("symbol", "")).upper()) for row in open_rows_after_update}
    active_symbol = {symbol_key(str(row.get("symbol", ""))) for row in open_rows_after_update}
    accepted_symbols_this_cycle: set[str] = set()
    accepted: List[Dict[str, Any]] = []
    raw_rows: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []
    deduped_count = 0
    cooldown_blocked_count = 0
    same_cycle_symbol_blocked_count = 0

    for cand in candidates:
        edge_id = str(cand.get("edge_id", ""))
        symbol = str(cand.get("symbol", "")).upper()
        key = observation_key(edge_id, symbol)
        sym_key = symbol_key(symbol)
        reason = ""
        event_type = "RAW_SIGNAL_ACCEPTED"

        if key in active_edge_symbol:
            reason = "OPEN_EDGE_SYMBOL_OBSERVATION_EXISTS"
            event_type = "RAW_SIGNAL_DEDUPED_OPEN_EDGE_SYMBOL"
            deduped_count += 1
        elif args.cross_edge_symbol_lock and sym_key in active_symbol:
            reason = "OPEN_SYMBOL_OBSERVATION_EXISTS_CROSS_EDGE_LOCK"
            event_type = "RAW_SIGNAL_DEDUPED_OPEN_SYMBOL"
            deduped_count += 1
        elif args.cross_edge_symbol_lock and sym_key in accepted_symbols_this_cycle:
            reason = "SAME_CYCLE_SYMBOL_ALREADY_ACCEPTED_CROSS_EDGE_LOCK"
            event_type = "RAW_SIGNAL_DEDUPED_SAME_CYCLE_SYMBOL"
            deduped_count += 1
            same_cycle_symbol_blocked_count += 1
        elif cooldown_state.get(key, 0) > cycle_count:
            reason = f"COOLDOWN_ACTIVE_UNTIL_CYCLE_{cooldown_state.get(key)}"
            event_type = "RAW_SIGNAL_BLOCKED_COOLDOWN"
            cooldown_blocked_count += 1

        raw_rows.append(
            {
                "time": now,
                "cycle_count": cycle_count,
                "event_type": event_type,
                "edge": cand.get("edge", ""),
                "edge_id": edge_id,
                "mechanism": cand.get("mechanism", ""),
                "symbol": symbol,
                "direction": cand.get("direction", ""),
                "entry_price": f"{_safe_float(cand.get('entry_price'), 0.0):.10f}".rstrip("0").rstrip("."),
                "score": f"{_safe_float(cand.get('score'), 0.0):.6f}",
                "dedup_reason": reason,
                "source_file": cand.get("source_file", ""),
                "market_source": cand.get("market_source", ""),
            }
        )
        events.append(
            {
                "time": now,
                "cycle_count": cycle_count,
                "event_type": event_type,
                "observation_id": "",
                "edge": cand.get("edge", ""),
                "edge_id": edge_id,
                "symbol": symbol,
                "direction": cand.get("direction", ""),
                "price": f"{_safe_float(cand.get('entry_price'), 0.0):.10f}".rstrip("0").rstrip("."),
                "detail": reason or "Accepted raw signal for lifecycle observation opening.",
            }
        )
        if reason:
            continue

        observation_id = make_observation_id(edge_id, symbol, cycle_count, now)
        open_row = {
            "observation_id": observation_id,
            "opened_at": now,
            "last_update_at": now,
            "open_cycle": cycle_count,
            "last_cycle": cycle_count,
            "edge": cand.get("edge", ""),
            "edge_id": edge_id,
            "mechanism": cand.get("mechanism", ""),
            "symbol": symbol,
            "direction": cand.get("direction", ""),
            "entry_price": f"{_safe_float(cand.get('entry_price'), 0.0):.10f}".rstrip("0").rstrip("."),
            "latest_price": f"{_safe_float(cand.get('entry_price'), 0.0):.10f}".rstrip("0").rstrip("."),
            "score": f"{_safe_float(cand.get('score'), 0.0):.6f}",
            "status": "OPEN",
            "age_cycles": 0,
            "ttl_cycles_remaining": int(args.ttl_cycles),
            "source_file": cand.get("source_file", ""),
            "market_source": cand.get("market_source", ""),
        }
        accepted.append(open_row)
        active_edge_symbol.add(key)
        active_symbol.add(sym_key)
        accepted_symbols_this_cycle.add(sym_key)
        events.append(
            {
                "time": now,
                "cycle_count": cycle_count,
                "event_type": "OBSERVATION_OPENED",
                "observation_id": observation_id,
                "edge": cand.get("edge", ""),
                "edge_id": edge_id,
                "symbol": symbol,
                "direction": cand.get("direction", ""),
                "price": f"{_safe_float(cand.get('entry_price'), 0.0):.10f}".rstrip("0").rstrip("."),
                "detail": "OPEN state created; no immediate win/loss and no realized PnL.",
            }
        )
        if len(accepted) >= int(args.max_new_observations_per_cycle):
            break

    return accepted, raw_rows, events, deduped_count, cooldown_blocked_count, same_cycle_symbol_blocked_count


def append_standard_closed_ledger(closed_rows: Sequence[Dict[str, Any]]) -> int:
    standard_rows: List[Dict[str, Any]] = []
    for row in closed_rows:
        standard_rows.append(
            {
                "time": row.get("closed_at", ""),
                "edge": row.get("edge", ""),
                "symbol": row.get("symbol", ""),
                "direction": row.get("direction", ""),
                "entry": row.get("entry_price", ""),
                "exit": row.get("exit_price", ""),
                "outcome": row.get("outcome", ""),
                "net_r": row.get("net_r", ""),
                "source_file": row.get("source_file", ""),
            }
        )
    return append_csv_rows(R56_15_LEDGER, STANDARD_LEDGER_FIELDS, standard_rows)


def summarize_lifecycle() -> Dict[str, Any]:
    raw_rows = read_csv_rows(R56_15_R2_RAW_SIGNAL_LEDGER)
    open_rows = read_open_observations()
    closed_rows = read_closed_observations()
    realized_net_r = 0.0
    wins = 0
    losses = 0
    flats = 0
    by_edge: Dict[str, Dict[str, Any]] = {}
    for row in closed_rows:
        net_r = _safe_float(row.get("net_r"), 0.0)
        realized_net_r += net_r
        if net_r > 0:
            wins += 1
        elif net_r < 0:
            losses += 1
        else:
            flats += 1
        edge = row.get("edge") or "UNKNOWN"
        bucket = by_edge.setdefault(edge, {"closed": 0, "net_r": 0.0, "wins": 0, "losses": 0, "flats": 0})
        bucket["closed"] += 1
        bucket["net_r"] += net_r
        if net_r > 0:
            bucket["wins"] += 1
        elif net_r < 0:
            bucket["losses"] += 1
        else:
            bucket["flats"] += 1
    closed_count = len(closed_rows)
    win_rate = round((wins / closed_count) * 100.0, 6) if closed_count else None
    accepted_raw = [r for r in raw_rows if r.get("event_type") == "RAW_SIGNAL_ACCEPTED"]
    deduped_raw = [r for r in raw_rows if "DEDUPED" in str(r.get("event_type", ""))]
    cooldown_blocked = [r for r in raw_rows if r.get("event_type") == "RAW_SIGNAL_BLOCKED_COOLDOWN"]
    return {
        "raw_signal_record_count": len(raw_rows),
        "accepted_raw_signal_count": len(accepted_raw),
        "deduped_raw_signal_count": len(deduped_raw),
        "cooldown_blocked_signal_count": len(cooldown_blocked),
        "open_observation_count": len(open_rows),
        "closed_observation_count": closed_count,
        "realized_win_count": wins,
        "realized_loss_count": losses,
        "realized_flat_count": flats,
        "portfolio_win_rate_percent": win_rate,
        "portfolio_net_r_total": round(realized_net_r, 6),
        "portfolio_paper_pnl_usd": round(realized_net_r * DEFAULT_PAPER_RISK_USD, 6),
        "edge_summaries": {
            k: {
                "closed": v["closed"],
                "net_r": round(v["net_r"], 6),
                "wins": v["wins"],
                "losses": v["losses"],
                "flats": v["flats"],
                "win_rate_percent": round((v["wins"] / v["closed"]) * 100.0, 6) if v["closed"] else None,
            }
            for k, v in by_edge.items()
        },
    }


def current_cycle_count() -> int:
    hb = read_json(R56_15_HEARTBEAT)
    return _safe_int(hb.get("cycle_count"), 0)


def update_heartbeat(cycle_count: int, network_used: bool, public_market_data_read: bool) -> None:
    hb = read_json(R56_15_HEARTBEAT)
    hb.update(
        {
            "version": VERSION,
            "heartbeat_created_utc": utc_now(),
            "cycle_count": cycle_count,
            "supervised_heartbeat_active": True,
            "paper_runtime_started": True,
            "pilot_runtime_started": True,
            "runner_execution_started": True,
            "signal_lifecycle_pump_started": True,
            "public_market_data_read": public_market_data_read,
            "network_used": network_used,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
        }
    )
    write_json(R56_15_HEARTBEAT, hb)


def reset_outputs_for_overwrite() -> None:
    ensure_csv(R56_15_LEDGER, STANDARD_LEDGER_FIELDS, overwrite=True)
    ensure_csv(R56_15_R2_RAW_SIGNAL_LEDGER, RAW_SIGNAL_FIELDS, overwrite=True)
    ensure_csv(R56_15_R2_OPEN_OBSERVATIONS, OPEN_OBSERVATION_FIELDS, overwrite=True)
    ensure_csv(R56_15_R2_CLOSED_OBSERVATIONS, CLOSED_OBSERVATION_FIELDS, overwrite=True)
    ensure_csv(R56_15_R2_LIFECYCLE_EVENTS, LIFECYCLE_EVENT_FIELDS, overwrite=True)
    write_json(R56_15_R2_COOLDOWN_STATE, {})


def ensure_output_files() -> None:
    ensure_csv(R56_15_LEDGER, STANDARD_LEDGER_FIELDS)
    ensure_csv(R56_15_R2_RAW_SIGNAL_LEDGER, RAW_SIGNAL_FIELDS)
    ensure_csv(R56_15_R2_OPEN_OBSERVATIONS, OPEN_OBSERVATION_FIELDS)
    ensure_csv(R56_15_R2_CLOSED_OBSERVATIONS, CLOSED_OBSERVATION_FIELDS)
    ensure_csv(R56_15_R2_LIFECYCLE_EVENTS, LIFECYCLE_EVENT_FIELDS)
    if not R56_15_R2_COOLDOWN_STATE.exists():
        write_json(R56_15_R2_COOLDOWN_STATE, {})


def write_report(
    source_state: Dict[str, Any],
    blockers: Sequence[str],
    market_source: str,
    snapshots: Sequence[MarketSnapshot],
    cycle_count: int,
    network_used: bool,
    lifecycle_counts: Dict[str, int],
    runtime_policy: Dict[str, Any],
) -> Dict[str, Any]:
    summary = summarize_lifecycle()
    current_blockers = list(blockers)
    if not snapshots:
        current_blockers.append("MARKET_SNAPSHOT_NOT_AVAILABLE")
    lifecycle_core_passed = bool(snapshots) and not current_blockers
    no_immediate_win_loss = True
    open_rows = read_open_observations()
    closed_rows = read_closed_observations()
    for row in open_rows:
        if str(row.get("status", "")).upper() != "OPEN":
            no_immediate_win_loss = False
    for row in closed_rows:
        if row.get("entry_price") == row.get("exit_price") and row.get("outcome") == "PAPER_OBSERVATION_CLOSED_WIN":
            no_immediate_win_loss = False
    if not no_immediate_win_loss:
        current_blockers.append("IMMEDIATE_WIN_LOSS_OR_ENTRY_EQUALS_EXIT_WIN_DETECTED")

    passed = lifecycle_core_passed and no_immediate_win_loss
    decision = (
        "PAPER_SIGNAL_LIFECYCLE_DEDUP_READY_FOR_24H_OBSERVATION_REVIEW_NO_ORDERS"
        if passed
        else "PAPER_SIGNAL_LIFECYCLE_DEDUP_HELD_FOR_REPAIR_NO_ORDERS"
    )
    payload: Dict[str, Any] = {
        "r56_15_r2_status": "PAPER_SIGNAL_LIFECYCLE_DEDUP_COMPLETED",
        "r56_15_r2_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        **source_state,
        "public_market_data_read": bool(snapshots),
        "market_source": market_source,
        "market_snapshot_count": len(snapshots),
        "cycle_count": cycle_count,
        **summary,
        **lifecycle_counts,
        **runtime_policy,
        "paper_runtime_started": True,
        "pilot_runtime_started": True,
        "runner_execution_started": True,
        "signal_lifecycle_pump_started": passed,
        "paper_only": True,
        "real_credentials_loaded": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": network_used,
        "r56_15_r2_passed": passed,
        "next_step_allowed": "PAPER_RUNTIME_24H_PILOT_LIFECYCLE_OBSERVATION_REVIEW_NO_REAL_ORDERS" if passed else "REPAIR_SIGNAL_LIFECYCLE_NO_ORDERS",
        "blocker_summary": current_blockers,
    }
    write_json(R56_15_R2_REPORT, payload)

    dashboard_payload = {
        "dashboard_status_created_utc": utc_now(),
        "version": VERSION,
        "r56_15_r2_status": payload["r56_15_r2_status"],
        "r56_15_r2_decision": payload["r56_15_r2_decision"],
        "paper_runtime_started": True,
        "pilot_runtime_started": True,
        "runner_execution_started": True,
        "signal_lifecycle_pump_started": passed,
        "supervised_heartbeat_active": True,
        "public_market_data_read": bool(snapshots),
        "market_source": market_source,
        "raw_signal_record_count": summary["raw_signal_record_count"],
        "accepted_raw_signal_count": summary["accepted_raw_signal_count"],
        "deduped_raw_signal_count": summary["deduped_raw_signal_count"],
        "open_observation_count": summary["open_observation_count"],
        "closed_observation_count": summary["closed_observation_count"],
        "realized_win_count": summary["realized_win_count"],
        "realized_loss_count": summary["realized_loss_count"],
        "realized_flat_count": summary["realized_flat_count"],
        "portfolio_win_rate_percent": summary["portfolio_win_rate_percent"],
        "portfolio_net_r_total": summary["portfolio_net_r_total"],
        "portfolio_paper_pnl_usd": summary["portfolio_paper_pnl_usd"],
        "network_used": network_used,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }
    write_json(R56_15_DASHBOARD_STATUS, dashboard_payload)
    write_json(R56_15_R2_DASHBOARD_STATUS, dashboard_payload)

    R56_15_R2_NEXT_COMMANDS.write_text(
        "python tools/audit_r56_15_r2_paper_signal_lifecycle_dedup.py\n"
        "python -m unittest tests.test_paper_signal_lifecycle_dedup_r56_15_r2\n"
        "python -u -m data.paper_signal_lifecycle_dedup_r56_15_r2 --overwrite-output --progress --once --local-public-fallback\n"
        "python -m unittest discover -s tests\n"
        "python -u -m runtime.paper_signal_lifecycle_dedup_r56_15_r2 --loop --interval-seconds 60 --allow-public-network --ignore-dashboard-payload --progress\n",
        encoding="utf-8",
    )
    return payload


def run_once(args: argparse.Namespace) -> Dict[str, Any]:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    if bool(args.overwrite_output):
        reset_outputs_for_overwrite()
    else:
        ensure_output_files()

    source_state, blockers = load_source_state()
    policies = load_edge_policies()
    snapshots, network_used, market_source = load_market_snapshots(args, policies)
    write_market_snapshot_csv(R56_15_R2_MARKET_SNAPSHOT, snapshots)

    cycle_count = current_cycle_count() + 1
    existing_open = read_open_observations()
    updated_open, closed_now, update_events, cooldown_updates = update_existing_observations(existing_open, snapshots, cycle_count, args)

    cooldown_state = load_cooldown_state()
    cooldown_state.update(cooldown_updates)
    # expire old cooldown keys to keep the state readable
    cooldown_state = {k: v for k, v in cooldown_state.items() if v > cycle_count}

    candidates = build_signal_candidates(policies, snapshots)
    new_open, raw_rows, new_events, deduped_count, cooldown_blocked_count, same_cycle_symbol_blocked_count = select_new_observations(
        candidates,
        updated_open,
        cooldown_state,
        cycle_count,
        args,
    )
    all_open = updated_open + new_open

    write_csv_rows(R56_15_R2_OPEN_OBSERVATIONS, OPEN_OBSERVATION_FIELDS, all_open)
    append_csv_rows(R56_15_R2_CLOSED_OBSERVATIONS, CLOSED_OBSERVATION_FIELDS, closed_now)
    append_csv_rows(R56_15_R2_RAW_SIGNAL_LEDGER, RAW_SIGNAL_FIELDS, raw_rows)
    append_csv_rows(R56_15_R2_LIFECYCLE_EVENTS, LIFECYCLE_EVENT_FIELDS, update_events + new_events)
    append_standard_closed_ledger(closed_now)
    save_cooldown_state(cooldown_state)
    update_heartbeat(cycle_count=cycle_count, network_used=network_used, public_market_data_read=bool(snapshots))

    lifecycle_counts = {
        "candidate_signal_count_this_cycle": len(candidates),
        "raw_signal_rows_written_this_cycle": len(raw_rows),
        "new_open_observation_count_this_cycle": len(new_open),
        "closed_observation_count_this_cycle": len(closed_now),
        "deduped_signal_count_this_cycle": deduped_count,
        "cooldown_blocked_signal_count_this_cycle": cooldown_blocked_count,
        "same_cycle_symbol_blocked_count_this_cycle": same_cycle_symbol_blocked_count,
    }
    runtime_policy = {
        "lifecycle_state_model_created": True,
        "deduplication_guard_created": True,
        "cooldown_guard_created": True,
        "same_cycle_cross_edge_symbol_lock_created": bool(args.cross_edge_symbol_lock),
        "no_immediate_win_loss_created": True,
        "realized_pnl_only_on_close_created": True,
        "ttl_cycles": int(args.ttl_cycles),
        "cooldown_cycles": int(args.cooldown_cycles),
        "take_profit_r": float(args.take_profit_r),
        "stop_loss_r": float(args.stop_loss_r),
        "observation_stop_percent": float(args.observation_stop_percent),
    }
    return write_report(source_state, blockers, market_source, snapshots, cycle_count, network_used, lifecycle_counts, runtime_policy)


def print_report(report: Dict[str, Any]) -> None:
    keys = [
        "r56_15_r2_status",
        "r56_15_r2_decision",
        "version",
        "source_r56_15_state_loaded",
        "source_r56_15_pilot_started",
        "source_r56_14_passed",
        "source_r56_15_r1_loaded",
        "source_r56_15_r1_passed",
        "pilot_runtime_started",
        "runner_execution_started",
        "public_market_data_read",
        "market_source",
        "market_snapshot_count",
        "cycle_count",
        "candidate_signal_count_this_cycle",
        "raw_signal_rows_written_this_cycle",
        "new_open_observation_count_this_cycle",
        "closed_observation_count_this_cycle",
        "deduped_signal_count_this_cycle",
        "same_cycle_symbol_blocked_count_this_cycle",
        "raw_signal_record_count",
        "accepted_raw_signal_count",
        "deduped_raw_signal_count",
        "open_observation_count",
        "closed_observation_count",
        "portfolio_win_rate_percent",
        "portfolio_net_r_total",
        "portfolio_paper_pnl_usd",
        "signal_lifecycle_pump_started",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading",
        "network_used",
        "r56_15_r2_passed",
        "next_step_allowed",
        "blocker_summary",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite-output", action="store_true", help="Reset r56.15-r2 lifecycle ledgers and the legacy closed-only ledger.")
    parser.add_argument("--progress", action="store_true", help="Print status fields after execution.")
    parser.add_argument("--once", action="store_true", default=True, help="Run exactly one lifecycle signal pump cycle.")
    parser.add_argument("--market-snapshot-csv", default="", help="Optional local CSV with symbol, price, change_pct_24h, quote_volume.")
    parser.add_argument("--allow-public-network", action="store_true", help="Allow Binance public 24hr ticker read. No credentials are used.")
    parser.add_argument("--prefer-public-network", action="store_true", default=True, help="Prefer Binance public ticker over stale dashboard payload when public network is allowed.")
    parser.add_argument("--ignore-dashboard-payload", action="store_true", help="Ignore legacy dashboard_api_payload.json to avoid stale local market source.")
    parser.add_argument("--public-timeout-seconds", type=float, default=8.0)
    parser.add_argument("--local-public-fallback", action="store_true", default=True, help="Use deterministic local public-like fallback if no local/network snapshot exists.")
    parser.add_argument("--max-new-observations-per-cycle", type=int, default=4)
    parser.add_argument("--ttl-cycles", type=int, default=5)
    parser.add_argument("--cooldown-cycles", type=int, default=5)
    parser.add_argument("--take-profit-r", type=float, default=0.15)
    parser.add_argument("--stop-loss-r", type=float, default=0.15)
    parser.add_argument("--observation-stop-percent", type=float, default=0.01)
    parser.add_argument("--cross-edge-symbol-lock", action="store_true", default=True)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = build_parser()
    args = parser.parse_args(argv)
    report = run_once(args)
    if args.progress:
        print_report(report)
    return report


if __name__ == "__main__":
    main()
