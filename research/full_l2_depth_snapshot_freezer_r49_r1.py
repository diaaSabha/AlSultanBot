"""
r49.1-r1 — Full L2 Depth Snapshot Freezer / Review Only.

This module freezes a deep public L2 order-book snapshot for institutional review use.
It does not create orders, does not use private endpoints, does not require API keys,
and does not publish runtime parameters.
"""
from __future__ import annotations

import hashlib
import json
import math
import queue
import threading
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


Number = float


@dataclass(frozen=True)
class DepthLevel:
    price: float
    quantity: float

    @property
    def notional_usd(self) -> float:
        return self.price * self.quantity


@dataclass(frozen=True)
class SlippagePrediction:
    target_notional_usd: float
    side: str
    fillable: bool
    filled_notional_usd: float
    filled_quantity: float
    vwap_price: float
    slippage_bps: float
    levels_consumed: int


@dataclass(frozen=True)
class FullDepthSnapshot:
    snapshot_id: str
    timestamp_ms: int
    local_receive_ns: int
    timestamp_source: str
    symbol: str
    trigger_source: str
    last_update_id: int
    mid_price: float
    micro_price: float
    spread_bps: float
    order_book_imbalance: float
    order_book_imbalance_notional: float
    obi_depth_levels: int
    liquidity_density: Dict[str, float]
    slippage_predictions: List[Dict[str, Any]]
    l2_state: Dict[str, List[List[float]]]
    depth_level_count_bid: int
    depth_level_count_ask: int
    max_depth_levels_requested: int
    deep_book_aggregator_used: bool
    liquidity_density_mapper_used: bool
    vwap_slippage_predictor_used: bool
    async_jsonl_serializer_required: bool
    public_data_only: bool
    proxy_used: bool
    runtime_publish_allowed: bool
    order_creation_allowed: bool
    cryptographic_hash: str

    def to_json_line(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))


class AsyncJsonlSerializer:
    """Background JSONL writer using a queue so the caller does not block on disk I/O."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._queue: "queue.Queue[Optional[str]]" = queue.Queue()
        self._errors: List[str] = []
        self._thread = threading.Thread(target=self._worker, name="r49_1_r1_async_jsonl_writer", daemon=True)
        self._started = False
        self.enqueued_count = 0

    def __enter__(self) -> "AsyncJsonlSerializer":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def start(self) -> None:
        if not self._started:
            self._thread.start()
            self._started = True

    def enqueue(self, payload: Dict[str, Any] | FullDepthSnapshot) -> None:
        if not self._started:
            self.start()
        if isinstance(payload, FullDepthSnapshot):
            line = payload.to_json_line()
        else:
            line = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        self._queue.put(line)
        self.enqueued_count += 1

    def close(self) -> None:
        if self._started:
            self._queue.put(None)
            self._thread.join(timeout=20)
            if self._thread.is_alive():
                raise TimeoutError("async JSONL writer did not flush before timeout")
            if self._errors:
                raise RuntimeError(";".join(self._errors))

    def _worker(self) -> None:
        try:
            with self.path.open("w", encoding="utf-8", newline="") as handle:
                while True:
                    item = self._queue.get()
                    if item is None:
                        break
                    handle.write(item + "\n")
                    self._queue.task_done()
        except Exception as exc:  # pragma: no cover - defensive
            self._errors.append(str(exc))


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except Exception:
        return 0.0


def parse_depth_levels(raw_levels: Sequence[Sequence[Any]], max_levels: int) -> List[DepthLevel]:
    levels: List[DepthLevel] = []
    for row in raw_levels[:max_levels]:
        if len(row) < 2:
            continue
        price = _safe_float(row[0])
        qty = _safe_float(row[1])
        if price > 0 and qty > 0:
            levels.append(DepthLevel(price=price, quantity=qty))
    return levels


def canonical_sha256(payload: Dict[str, Any]) -> str:
    stripped = dict(payload)
    stripped.pop("cryptographic_hash", None)
    raw = json.dumps(stripped, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def compute_mid_price(best_bid: float, best_ask: float) -> float:
    if best_bid <= 0 or best_ask <= 0:
        return 0.0
    return (best_bid + best_ask) / 2.0


def compute_micro_price(best_bid: float, best_bid_qty: float, best_ask: float, best_ask_qty: float) -> float:
    denom = best_bid_qty + best_ask_qty
    if denom <= 0:
        return compute_mid_price(best_bid, best_ask)
    return ((best_bid_qty * best_ask) + (best_ask_qty * best_bid)) / denom


def compute_spread_bps(best_bid: float, best_ask: float, mid_price: float) -> float:
    if mid_price <= 0:
        return 0.0
    return ((best_ask - best_bid) / mid_price) * 10000.0


def compute_order_book_imbalance(bids: Sequence[DepthLevel], asks: Sequence[DepthLevel], depth_levels: int = 20, use_notional: bool = False) -> float:
    b = bids[:depth_levels]
    a = asks[:depth_levels]
    if use_notional:
        bid_total = sum(x.notional_usd for x in b)
        ask_total = sum(x.notional_usd for x in a)
    else:
        bid_total = sum(x.quantity for x in b)
        ask_total = sum(x.quantity for x in a)
    denom = bid_total + ask_total
    if denom <= 0:
        return 0.0
    return (bid_total - ask_total) / denom


def compute_liquidity_density(bids: Sequence[DepthLevel], asks: Sequence[DepthLevel], mid_price: float, bps_buckets: Iterable[int] = (5, 10, 50)) -> Dict[str, float]:
    density: Dict[str, float] = {}
    for bps in bps_buckets:
        bid_qty = 0.0
        bid_usd = 0.0
        ask_qty = 0.0
        ask_usd = 0.0
        for lvl in bids:
            distance_bps = ((mid_price - lvl.price) / mid_price) * 10000.0 if mid_price else math.inf
            if 0 <= distance_bps <= bps:
                bid_qty += lvl.quantity
                bid_usd += lvl.notional_usd
        for lvl in asks:
            distance_bps = ((lvl.price - mid_price) / mid_price) * 10000.0 if mid_price else math.inf
            if 0 <= distance_bps <= bps:
                ask_qty += lvl.quantity
                ask_usd += lvl.notional_usd
        density[f"bid_{bps}bps_qty"] = round(bid_qty, 12)
        density[f"ask_{bps}bps_qty"] = round(ask_qty, 12)
        density[f"bid_{bps}bps_usd"] = round(bid_usd, 12)
        density[f"ask_{bps}bps_usd"] = round(ask_usd, 12)
    return density


def predict_vwap_slippage(levels: Sequence[DepthLevel], side: str, target_notional_usd: float, mid_price: float) -> SlippagePrediction:
    remaining = float(target_notional_usd)
    if remaining <= 0 or mid_price <= 0:
        return SlippagePrediction(target_notional_usd, side, False, 0.0, 0.0, 0.0, 0.0, 0)
    filled_notional = 0.0
    filled_qty = 0.0
    levels_consumed = 0
    for lvl in levels:
        lvl_notional = lvl.notional_usd
        if lvl_notional <= 0:
            continue
        take_notional = min(remaining, lvl_notional)
        take_qty = take_notional / lvl.price
        filled_notional += take_notional
        filled_qty += take_qty
        remaining -= take_notional
        levels_consumed += 1
        if remaining <= 1e-9:
            break
    fillable = remaining <= 1e-9 and filled_qty > 0
    vwap = filled_notional / filled_qty if filled_qty > 0 else 0.0
    if side.upper() == "BUY":
        slippage_bps = ((vwap - mid_price) / mid_price) * 10000.0 if fillable else math.inf
    else:
        slippage_bps = ((mid_price - vwap) / mid_price) * 10000.0 if fillable else math.inf
    if not fillable:
        slippage_bps = 999999.0
    return SlippagePrediction(
        target_notional_usd=round(target_notional_usd, 8),
        side=side.upper(),
        fillable=fillable,
        filled_notional_usd=round(filled_notional, 8),
        filled_quantity=round(filled_qty, 12),
        vwap_price=round(vwap, 12),
        slippage_bps=round(slippage_bps, 8),
        levels_consumed=levels_consumed,
    )


def build_full_depth_snapshot(
    *,
    symbol: str,
    raw_depth: Dict[str, Any],
    trigger_source: str = "DYNAMIC_SIZING_EVALUATION",
    max_levels: int = 50,
    obi_depth_levels: int = 20,
    bps_buckets: Iterable[int] = (5, 10, 50),
    slippage_notional_usd: Iterable[float] = (1000.0, 2500.0, 5000.0, 10000.0),
    local_receive_ns: Optional[int] = None,
) -> FullDepthSnapshot:
    receive_ns = int(local_receive_ns if local_receive_ns is not None else time.time_ns())
    timestamp_ms = receive_ns // 1_000_000
    bids = parse_depth_levels(raw_depth.get("bids", []), max_levels)
    asks = parse_depth_levels(raw_depth.get("asks", []), max_levels)
    if not bids or not asks:
        raise ValueError(f"empty public depth snapshot for {symbol}")
    best_bid = bids[0]
    best_ask = asks[0]
    mid = compute_mid_price(best_bid.price, best_ask.price)
    micro = compute_micro_price(best_bid.price, best_bid.quantity, best_ask.price, best_ask.quantity)
    spread_bps = compute_spread_bps(best_bid.price, best_ask.price, mid)
    density = compute_liquidity_density(bids, asks, mid, bps_buckets)
    slippage_predictions: List[Dict[str, Any]] = []
    for target in slippage_notional_usd:
        slippage_predictions.append(asdict(predict_vwap_slippage(asks, "BUY", float(target), mid)))
        slippage_predictions.append(asdict(predict_vwap_slippage(bids, "SELL", float(target), mid)))
    base_payload: Dict[str, Any] = {
        "snapshot_id": f"L2-{symbol}-{timestamp_ms}",
        "timestamp_ms": timestamp_ms,
        "local_receive_ns": receive_ns,
        "timestamp_source": "LOCAL_RECEIVE_TIME_FOR_PUBLIC_REST_DEPTH_FREEZE",
        "symbol": symbol,
        "trigger_source": trigger_source,
        "last_update_id": int(raw_depth.get("lastUpdateId", 0) or 0),
        "mid_price": round(mid, 12),
        "micro_price": round(micro, 12),
        "spread_bps": round(spread_bps, 8),
        "order_book_imbalance": round(compute_order_book_imbalance(bids, asks, obi_depth_levels, use_notional=False), 12),
        "order_book_imbalance_notional": round(compute_order_book_imbalance(bids, asks, obi_depth_levels, use_notional=True), 12),
        "obi_depth_levels": obi_depth_levels,
        "liquidity_density": density,
        "slippage_predictions": slippage_predictions,
        "l2_state": {
            "bids": [[round(x.price, 12), round(x.quantity, 12)] for x in bids],
            "asks": [[round(x.price, 12), round(x.quantity, 12)] for x in asks],
        },
        "depth_level_count_bid": len(bids),
        "depth_level_count_ask": len(asks),
        "max_depth_levels_requested": max_levels,
        "deep_book_aggregator_used": True,
        "liquidity_density_mapper_used": True,
        "vwap_slippage_predictor_used": True,
        "async_jsonl_serializer_required": True,
        "public_data_only": True,
        "proxy_used": False,
        "runtime_publish_allowed": False,
        "order_creation_allowed": False,
    }
    base_payload["cryptographic_hash"] = canonical_sha256(base_payload)
    return FullDepthSnapshot(**base_payload)
