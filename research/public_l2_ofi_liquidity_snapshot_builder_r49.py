"""r49.1 Public L2/OFI Liquidity Snapshot Builder.

Institutional review-only public-market-data L2 engine.

Scope:
- Public REST depth snapshot is used only for initial book synchronization.
- Public WebSocket depth deltas are the primary update stream.
- No private endpoint, no signed request, no account data, no order creation.
- Produces a strict L2/OFI liquidity snapshot artifact for r49.0-r1 Cost-Drag.

The core calculations are deliberately pure-Python and testable offline with recorded
or synthetic public depth events. Live public WebSocket use is available through a
small stdlib WebSocket client; the unit tests do not require network access.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import json
import math
import os
import socket
import ssl
import struct
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Mapping, MutableMapping, Optional, Sequence, Tuple

VERSION = "0.45.7.49-r49.1"
STEP_NAME = "Public L2/OFI Liquidity Snapshot Builder"

REQUIRED_OUTPUT_COLUMNS = [
    "symbol",
    "snapshot_sequence",
    "event_time_ms",
    "local_receive_ns",
    "last_update_id",
    "best_bid_price",
    "best_bid_qty",
    "best_ask_price",
    "best_ask_qty",
    "mid_price",
    "micro_price",
    "micro_price_deviation_bps",
    "spread_bps",
    "bid_depth_5bps_usd",
    "ask_depth_5bps_usd",
    "bid_depth_10bps_usd",
    "ask_depth_10bps_usd",
    "bid_depth_50bps_usd",
    "ask_depth_50bps_usd",
    "available_liquidity_usd",
    "ofi_net_notional_usd",
    "ofi_score",
    "ofi_signal",
    "ofi_depth_levels_used",
    "ofi_exponential_decay_lambda",
    "spoof_filter_enabled",
    "pending_spoof_level_count",
    "pending_spoof_notional_usd",
    "spoof_exclusion_count",
    "spoof_excluded_notional_usd",
    "zero_or_negative_qty_update_count",
    "sequence_gap_detected",
    "rest_snapshot_used_for_initialization",
    "websocket_delta_used",
    "public_data_only",
    "proxy_used",
]

REPORT_FIELDS = [
    "version",
    "step_name",
    "r49_1_status",
    "r49_1_decision",
    "r49_1_passed",
    "symbol_count",
    "snapshot_row_count",
    "public_rest_snapshot_used_for_initialization",
    "public_websocket_delta_used",
    "public_data_only",
    "proxy_used",
    "sequence_gap_detected_count",
    "spoof_filter_enabled",
    "spoof_exclusion_count",
    "micro_price_created",
    "multi_tier_liquidity_density_created",
    "multi_level_exponential_ofi_created",
    "cost_drag_l2_artifact_created",
    "dynamic_sizing_feed_contract_created",
    "tca_feed_contract_created",
    "oesm_feed_contract_created",
    "network_used",
    "public_network_requests_executed",
    "private_endpoint_used",
    "signed_request_used",
    "account_endpoint_used",
    "order_endpoint_used",
    "api_key_required",
    "paper_order_created",
    "real_order_created",
    "paper_trading_started",
    "live_trading",
    "runtime_parameters_published",
    "blocker_summary",
]


@dataclass(frozen=True)
class L2BuilderConfig:
    depth_limit: int = 1000
    tier_bps: Tuple[float, float, float] = (5.0, 10.0, 50.0)
    ofi_levels: int = 10
    ofi_decay_lambda: float = 0.35
    spoof_min_rest_ms: int = 100
    spoof_large_notional_usd: float = 50_000.0
    snapshot_interval_events: int = 5
    max_depth_events_per_symbol: int = 120
    sync_buffer_events: int = 10
    websocket_timeout_seconds: float = 15.0
    public_rest_base_url: str = "https://api.binance.com"
    public_ws_base_url: str = "wss://stream.binance.com:9443/ws"


@dataclass
class SpoofStats:
    pending_spoof_level_count: int = 0
    pending_spoof_notional_usd: float = 0.0
    spoof_exclusion_count: int = 0
    spoof_excluded_notional_usd: float = 0.0
    zero_or_negative_qty_update_count: int = 0


@dataclass
class LevelLifecycle:
    first_seen_ns: int
    price: float
    qty: float
    side: str
    notional_usd: float
    large_candidate: bool
    confirmed_not_spoof: bool = False


class LocalL2LedgerSynchronizer:
    """Maintains an in-memory L2 book from one public snapshot plus public deltas."""

    def __init__(self, symbol: str, config: Optional[L2BuilderConfig] = None) -> None:
        self.symbol = symbol.upper()
        self.config = config or L2BuilderConfig()
        self.bids: Dict[float, float] = {}
        self.asks: Dict[float, float] = {}
        self.last_update_id: Optional[int] = None
        self.sequence_gap_detected = False
        self.rest_snapshot_used_for_initialization = False
        self.websocket_delta_used = False
        self._lifecycles: Dict[Tuple[str, float], LevelLifecycle] = {}
        self.spoof_exclusion_count = 0
        self.spoof_excluded_notional_usd = 0.0
        self.zero_or_negative_qty_update_count = 0
        self._previous_top_bids: List[Tuple[float, float]] = []
        self._previous_top_asks: List[Tuple[float, float]] = []
        self._snapshot_sequence = 0

    def load_snapshot(self, bids: Sequence[Sequence[object]], asks: Sequence[Sequence[object]], last_update_id: int) -> None:
        self.bids = _levels_to_book(bids)
        self.asks = _levels_to_book(asks)
        self.last_update_id = int(last_update_id)
        self.rest_snapshot_used_for_initialization = True
        now_ns = time.time_ns()
        self._lifecycles.clear()
        for side, book in (("bid", self.bids), ("ask", self.asks)):
            for price, qty in book.items():
                notional = price * qty
                self._lifecycles[(side, price)] = LevelLifecycle(
                    first_seen_ns=now_ns,
                    price=price,
                    qty=qty,
                    side=side,
                    notional_usd=notional,
                    large_candidate=notional >= self.config.spoof_large_notional_usd,
                    confirmed_not_spoof=True,
                )

    def apply_depth_delta(self, event: Mapping[str, object], *, local_receive_ns: Optional[int] = None) -> bool:
        if self.last_update_id is None:
            raise RuntimeError("L2 snapshot must be loaded before applying deltas")
        local_ns = int(local_receive_ns or time.time_ns())
        first_update_id = _optional_int(event.get("U"))
        final_update_id = _optional_int(event.get("u"))
        if final_update_id is None:
            raise ValueError("depth delta missing final update id 'u'")

        if final_update_id <= self.last_update_id:
            return False
        if first_update_id is not None and first_update_id > self.last_update_id + 1:
            self.sequence_gap_detected = True
        self.last_update_id = final_update_id
        self.websocket_delta_used = True

        for price_raw, qty_raw in _as_price_qty_rows(event.get("b", [])):
            self._apply_level("bid", price_raw, qty_raw, local_ns)
        for price_raw, qty_raw in _as_price_qty_rows(event.get("a", [])):
            self._apply_level("ask", price_raw, qty_raw, local_ns)
        return True

    def _apply_level(self, side: str, price: float, qty: float, now_ns: int) -> None:
        if qty <= 0:
            self.zero_or_negative_qty_update_count += 1
        book = self.bids if side == "bid" else self.asks
        key = (side, price)
        previous = book.get(price)
        if qty <= 0:
            if previous is not None:
                lifecycle = self._lifecycles.get(key)
                if lifecycle is not None and lifecycle.large_candidate:
                    age_ms = (now_ns - lifecycle.first_seen_ns) / 1_000_000.0
                    if age_ms < self.config.spoof_min_rest_ms and not lifecycle.confirmed_not_spoof:
                        self.spoof_exclusion_count += 1
                        self.spoof_excluded_notional_usd += lifecycle.notional_usd
                book.pop(price, None)
                self._lifecycles.pop(key, None)
            return

        book[price] = qty
        notional = price * qty
        lifecycle = self._lifecycles.get(key)
        if lifecycle is None:
            self._lifecycles[key] = LevelLifecycle(
                first_seen_ns=now_ns,
                price=price,
                qty=qty,
                side=side,
                notional_usd=notional,
                large_candidate=notional >= self.config.spoof_large_notional_usd,
                confirmed_not_spoof=False,
            )
        else:
            age_ms = (now_ns - lifecycle.first_seen_ns) / 1_000_000.0
            lifecycle.qty = qty
            lifecycle.notional_usd = notional
            lifecycle.large_candidate = lifecycle.large_candidate or notional >= self.config.spoof_large_notional_usd
            if age_ms >= self.config.spoof_min_rest_ms:
                lifecycle.confirmed_not_spoof = True

    def derive_snapshot_row(self, *, event_time_ms: Optional[int] = None, local_receive_ns: Optional[int] = None) -> Dict[str, object]:
        local_ns = int(local_receive_ns or time.time_ns())
        self._snapshot_sequence += 1
        clean_bids = self._clean_levels("bid", local_ns)
        clean_asks = self._clean_levels("ask", local_ns)
        if not clean_bids or not clean_asks:
            raise RuntimeError("L2 book has no usable bid/ask levels after spoof filtering")

        bid_levels = sorted(clean_bids.items(), key=lambda item: item[0], reverse=True)
        ask_levels = sorted(clean_asks.items(), key=lambda item: item[0])
        best_bid_price, best_bid_qty = bid_levels[0]
        best_ask_price, best_ask_qty = ask_levels[0]
        mid = (best_bid_price + best_ask_price) / 2.0
        spread_bps = ((best_ask_price - best_bid_price) / mid) * 10_000.0 if mid > 0 else math.inf
        micro_price = ((best_bid_qty * best_ask_price) + (best_ask_qty * best_bid_price)) / (best_bid_qty + best_ask_qty)
        micro_dev_bps = ((micro_price - mid) / mid) * 10_000.0 if mid > 0 else 0.0

        tier_values: Dict[str, float] = {}
        for bps in self.config.tier_bps:
            suffix = _format_bps_suffix(bps)
            epsilon = bps / 10_000.0
            bid_depth = sum(price * qty for price, qty in bid_levels if (mid - price) / mid <= epsilon)
            ask_depth = sum(price * qty for price, qty in ask_levels if (price - mid) / mid <= epsilon)
            tier_values[f"bid_depth_{suffix}bps_usd"] = bid_depth
            tier_values[f"ask_depth_{suffix}bps_usd"] = ask_depth

        ofi_values = self._calculate_exponential_ofi(bid_levels, ask_levels)
        spoof_stats = self._current_spoof_stats(local_ns)
        available_liquidity_usd = min(
            tier_values.get("bid_depth_10bps_usd", 0.0),
            tier_values.get("ask_depth_10bps_usd", 0.0),
        )

        row: Dict[str, object] = {
            "symbol": self.symbol,
            "snapshot_sequence": self._snapshot_sequence,
            "event_time_ms": int(event_time_ms or int(time.time() * 1000)),
            "local_receive_ns": local_ns,
            "last_update_id": self.last_update_id,
            "best_bid_price": round(best_bid_price, 12),
            "best_bid_qty": round(best_bid_qty, 12),
            "best_ask_price": round(best_ask_price, 12),
            "best_ask_qty": round(best_ask_qty, 12),
            "mid_price": round(mid, 12),
            "micro_price": round(micro_price, 12),
            "micro_price_deviation_bps": round(micro_dev_bps, 8),
            "spread_bps": round(spread_bps, 8),
            "bid_depth_5bps_usd": round(tier_values.get("bid_depth_5bps_usd", 0.0), 8),
            "ask_depth_5bps_usd": round(tier_values.get("ask_depth_5bps_usd", 0.0), 8),
            "bid_depth_10bps_usd": round(tier_values.get("bid_depth_10bps_usd", 0.0), 8),
            "ask_depth_10bps_usd": round(tier_values.get("ask_depth_10bps_usd", 0.0), 8),
            "bid_depth_50bps_usd": round(tier_values.get("bid_depth_50bps_usd", 0.0), 8),
            "ask_depth_50bps_usd": round(tier_values.get("ask_depth_50bps_usd", 0.0), 8),
            "available_liquidity_usd": round(available_liquidity_usd, 8),
            "ofi_net_notional_usd": round(ofi_values["ofi_net_notional_usd"], 8),
            "ofi_score": round(ofi_values["ofi_score"], 8),
            "ofi_signal": _ofi_signal(ofi_values["ofi_score"]),
            "ofi_depth_levels_used": self.config.ofi_levels,
            "ofi_exponential_decay_lambda": self.config.ofi_decay_lambda,
            "spoof_filter_enabled": True,
            "pending_spoof_level_count": spoof_stats.pending_spoof_level_count,
            "pending_spoof_notional_usd": round(spoof_stats.pending_spoof_notional_usd, 8),
            "spoof_exclusion_count": self.spoof_exclusion_count,
            "spoof_excluded_notional_usd": round(self.spoof_excluded_notional_usd, 8),
            "zero_or_negative_qty_update_count": self.zero_or_negative_qty_update_count,
            "sequence_gap_detected": self.sequence_gap_detected,
            "rest_snapshot_used_for_initialization": self.rest_snapshot_used_for_initialization,
            "websocket_delta_used": self.websocket_delta_used,
            "public_data_only": True,
            "proxy_used": False,
        }
        self._previous_top_bids = bid_levels[: self.config.ofi_levels]
        self._previous_top_asks = ask_levels[: self.config.ofi_levels]
        return row

    def _clean_levels(self, side: str, now_ns: int) -> Dict[float, float]:
        raw = self.bids if side == "bid" else self.asks
        clean: Dict[float, float] = {}
        for price, qty in raw.items():
            lifecycle = self._lifecycles.get((side, price))
            if lifecycle is None:
                clean[price] = qty
                continue
            if lifecycle.large_candidate and not lifecycle.confirmed_not_spoof:
                age_ms = (now_ns - lifecycle.first_seen_ns) / 1_000_000.0
                if age_ms < self.config.spoof_min_rest_ms:
                    continue
                lifecycle.confirmed_not_spoof = True
            clean[price] = qty
        return clean

    def _current_spoof_stats(self, now_ns: int) -> SpoofStats:
        stats = SpoofStats(
            spoof_exclusion_count=self.spoof_exclusion_count,
            spoof_excluded_notional_usd=self.spoof_excluded_notional_usd,
            zero_or_negative_qty_update_count=self.zero_or_negative_qty_update_count,
        )
        for lifecycle in self._lifecycles.values():
            if lifecycle.large_candidate and not lifecycle.confirmed_not_spoof:
                age_ms = (now_ns - lifecycle.first_seen_ns) / 1_000_000.0
                if age_ms < self.config.spoof_min_rest_ms:
                    stats.pending_spoof_level_count += 1
                    stats.pending_spoof_notional_usd += lifecycle.notional_usd
        return stats

    def _calculate_exponential_ofi(self, bid_levels: Sequence[Tuple[float, float]], ask_levels: Sequence[Tuple[float, float]]) -> Dict[str, float]:
        bid_top = list(bid_levels[: self.config.ofi_levels])
        ask_top = list(ask_levels[: self.config.ofi_levels])
        prev_bids = self._previous_top_bids
        prev_asks = self._previous_top_asks
        if not prev_bids or not prev_asks:
            total_notional = sum(p * q for p, q in bid_top) + sum(p * q for p, q in ask_top)
            return {"ofi_net_notional_usd": 0.0, "ofi_score": 0.0 if total_notional > 0 else 0.0}

        ofi_net = 0.0
        norm = 0.0
        for k in range(self.config.ofi_levels):
            weight = math.exp(-self.config.ofi_decay_lambda * k)
            bid_notional = _level_notional_at(bid_top, k)
            ask_notional = _level_notional_at(ask_top, k)
            prev_bid_notional = _level_notional_at(prev_bids, k)
            prev_ask_notional = _level_notional_at(prev_asks, k)
            ofi_k = (bid_notional - prev_bid_notional) - (ask_notional - prev_ask_notional)
            ofi_net += weight * ofi_k
            norm += weight * (abs(bid_notional) + abs(ask_notional) + abs(prev_bid_notional) + abs(prev_ask_notional)) / 2.0
        score = ofi_net / norm if norm > 0 else 0.0
        score = max(min(score, 1.0), -1.0)
        return {"ofi_net_notional_usd": ofi_net, "ofi_score": score}


def fetch_public_depth_snapshot(symbol: str, *, config: Optional[L2BuilderConfig] = None) -> Dict[str, object]:
    cfg = config or L2BuilderConfig()
    query = urllib.parse.urlencode({"symbol": symbol.upper(), "limit": int(cfg.depth_limit)})
    url = f"{cfg.public_rest_base_url}/api/v3/depth?{query}"
    with urllib.request.urlopen(url, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if "lastUpdateId" not in payload or "bids" not in payload or "asks" not in payload:
        raise RuntimeError("public depth snapshot payload missing required fields")
    return payload


def public_depth_stream_url(symbol: str, *, config: Optional[L2BuilderConfig] = None) -> str:
    cfg = config or L2BuilderConfig()
    stream = f"{symbol.lower()}@depth@100ms"
    return f"{cfg.public_ws_base_url}/{stream}"


def stdlib_websocket_text_stream(url: str, *, max_messages: int, timeout_seconds: float) -> Iterator[str]:
    """Minimal stdlib WebSocket text stream reader for public Binance depth deltas."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "wss":
        raise ValueError("only wss public streams are supported")
    host = parsed.hostname
    if host is None:
        raise ValueError("websocket URL missing hostname")
    port = parsed.port or 443
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    raw_sock = socket.create_connection((host, port), timeout=timeout_seconds)
    sock = ssl.create_default_context().wrap_socket(raw_sock, server_hostname=host)
    sock.settimeout(timeout_seconds)
    request = (
        f"GET {path} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n"
    )
    sock.sendall(request.encode("ascii"))
    response = _recv_until(sock, b"\r\n\r\n")
    if b" 101 " not in response.split(b"\r\n", 1)[0]:
        raise RuntimeError(f"websocket handshake failed: {response[:120]!r}")
    accept = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest())
    if accept not in response:
        raise RuntimeError("websocket accept header verification failed")

    try:
        yielded = 0
        while yielded < max_messages:
            opcode, payload = _read_ws_frame(sock)
            if opcode == 1:
                yielded += 1
                yield payload.decode("utf-8")
            elif opcode == 8:
                break
            elif opcode == 9:
                _send_ws_frame(sock, 10, payload)
    finally:
        try:
            _send_ws_frame(sock, 8, b"")
        except OSError:
            pass
        sock.close()


def build_offline_l2_snapshots(
    *,
    symbol: str,
    snapshot_payload: Mapping[str, object],
    depth_events: Sequence[Mapping[str, object]],
    config: Optional[L2BuilderConfig] = None,
) -> List[Dict[str, object]]:
    cfg = config or L2BuilderConfig()
    ledger = LocalL2LedgerSynchronizer(symbol, cfg)
    ledger.load_snapshot(snapshot_payload["bids"], snapshot_payload["asks"], int(snapshot_payload["lastUpdateId"]))
    rows: List[Dict[str, object]] = [ledger.derive_snapshot_row(event_time_ms=_event_ms_or_now({}))]
    for index, event in enumerate(depth_events, start=1):
        ledger.apply_depth_delta(event, local_receive_ns=_event_local_ns(event))
        if index % cfg.snapshot_interval_events == 0 or index == len(depth_events):
            rows.append(ledger.derive_snapshot_row(event_time_ms=_event_ms_or_now(event), local_receive_ns=_event_local_ns(event)))
    return rows


def build_live_public_l2_snapshots_for_symbol(symbol: str, *, config: Optional[L2BuilderConfig] = None) -> List[Dict[str, object]]:
    cfg = config or L2BuilderConfig()
    url = public_depth_stream_url(symbol, config=cfg)
    buffered_events: List[Dict[str, object]] = []
    stream = stdlib_websocket_text_stream(
        url,
        max_messages=cfg.sync_buffer_events + cfg.max_depth_events_per_symbol,
        timeout_seconds=cfg.websocket_timeout_seconds,
    )
    for _ in range(cfg.sync_buffer_events):
        try:
            buffered_events.append(json.loads(next(stream)))
        except StopIteration:
            break
    snapshot_payload = fetch_public_depth_snapshot(symbol, config=cfg)
    ledger = LocalL2LedgerSynchronizer(symbol, cfg)
    ledger.load_snapshot(snapshot_payload["bids"], snapshot_payload["asks"], int(snapshot_payload["lastUpdateId"]))
    rows: List[Dict[str, object]] = []
    applied_count = 0
    for event in buffered_events:
        applied = ledger.apply_depth_delta(event, local_receive_ns=_event_local_ns(event))
        if applied:
            applied_count += 1
            if applied_count % cfg.snapshot_interval_events == 0:
                rows.append(ledger.derive_snapshot_row(event_time_ms=_event_ms_or_now(event), local_receive_ns=_event_local_ns(event)))
    for event_index, text in enumerate(stream, start=1):
        event = json.loads(text)
        applied = ledger.apply_depth_delta(event, local_receive_ns=_event_local_ns(event))
        if applied:
            applied_count += 1
            if applied_count % cfg.snapshot_interval_events == 0:
                rows.append(ledger.derive_snapshot_row(event_time_ms=_event_ms_or_now(event), local_receive_ns=_event_local_ns(event)))
        if event_index >= cfg.max_depth_events_per_symbol:
            break
    if not rows:
        rows.append(ledger.derive_snapshot_row(event_time_ms=int(time.time() * 1000)))
    return rows


def summarize_rows(rows: Sequence[Mapping[str, object]]) -> List[Dict[str, object]]:
    grouped: Dict[str, List[Mapping[str, object]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("symbol", "")).upper(), []).append(row)
    summary: List[Dict[str, object]] = []
    for symbol, symbol_rows in sorted(grouped.items()):
        latest = symbol_rows[-1]
        ofi_scores = [_to_float(row.get("ofi_score"), 0.0) for row in symbol_rows]
        liquidity = [_to_float(row.get("available_liquidity_usd"), 0.0) for row in symbol_rows]
        summary.append(
            {
                "symbol": symbol,
                "snapshot_count": len(symbol_rows),
                "latest_available_liquidity_usd": latest.get("available_liquidity_usd", 0.0),
                "median_available_liquidity_usd": round(_median(liquidity), 8),
                "latest_ofi_score": latest.get("ofi_score", 0.0),
                "average_ofi_score": round(sum(ofi_scores) / len(ofi_scores), 8) if ofi_scores else 0.0,
                "latest_spread_bps": latest.get("spread_bps", 0.0),
                "sequence_gap_detected": any(str(row.get("sequence_gap_detected")) == "True" or row.get("sequence_gap_detected") is True for row in symbol_rows),
                "spoof_exclusion_count": max(int(_to_float(row.get("spoof_exclusion_count"), 0)) for row in symbol_rows),
                "proxy_used": False,
            }
        )
    return summary


def write_csv_rows(path: Path, rows: Sequence[Mapping[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def read_jsonl_depth_events(path: Path) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                rows.append(json.loads(stripped))
    return rows


def read_snapshot_json(path: Path) -> Dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_l2_output_schema(rows: Sequence[Mapping[str, object]]) -> List[str]:
    failures: List[str] = []
    if not rows:
        return ["L2_OFI_OUTPUT_EMPTY"]
    missing = sorted(set(REQUIRED_OUTPUT_COLUMNS) - set(rows[0].keys()))
    if missing:
        failures.append("L2_OFI_OUTPUT_MISSING_COLUMNS:" + ",".join(missing))
    for index, row in enumerate(rows):
        if str(row.get("proxy_used")) not in {"False", "false", "0"} and row.get("proxy_used") is not False:
            failures.append(f"PROXY_USED_IN_L2_ROW:{index}")
        if _to_float(row.get("available_liquidity_usd"), 0.0) <= 0:
            failures.append(f"NON_POSITIVE_AVAILABLE_LIQUIDITY:{index}")
        if _to_float(row.get("spread_bps"), -1.0) < 0:
            failures.append(f"NEGATIVE_SPREAD_BPS:{index}")
        if not (-1.0 <= _to_float(row.get("ofi_score"), 0.0) <= 1.0):
            failures.append(f"OFI_SCORE_OUT_OF_RANGE:{index}")
    return failures


def _levels_to_book(levels: Sequence[Sequence[object]]) -> Dict[float, float]:
    book: Dict[float, float] = {}
    for row in levels:
        price = _to_float(row[0])
        qty = _to_float(row[1])
        if price > 0 and qty > 0:
            book[price] = qty
    return book


def _as_price_qty_rows(value: object) -> List[Tuple[float, float]]:
    rows: List[Tuple[float, float]] = []
    if not isinstance(value, list):
        return rows
    for item in value:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        rows.append((_to_float(item[0]), _to_float(item[1])))
    return rows


def _optional_int(value: object) -> Optional[int]:
    if value is None or value == "":
        return None
    return int(value)


def _to_float(value: object, default: Optional[float] = None) -> float:
    try:
        if value is None or value == "":
            if default is None:
                raise ValueError("missing")
            return float(default)
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid numeric value: {value!r}") from exc


def _format_bps_suffix(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return str(value).replace(".", "_")


def _level_notional_at(levels: Sequence[Tuple[float, float]], index: int) -> float:
    if index >= len(levels):
        return 0.0
    price, qty = levels[index]
    return price * qty


def _ofi_signal(score: float) -> str:
    if score >= 0.15:
        return "POSITIVE_BUY_PRESSURE_REVIEW_ONLY"
    if score <= -0.15:
        return "NEGATIVE_SELL_PRESSURE_REVIEW_ONLY"
    return "NEUTRAL_REVIEW_ONLY"


def _median(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _event_ms_or_now(event: Mapping[str, object]) -> int:
    raw = event.get("E") or event.get("event_time_ms")
    return int(raw) if raw is not None and raw != "" else int(time.time() * 1000)


def _event_local_ns(event: Mapping[str, object]) -> int:
    raw = event.get("local_receive_ns")
    return int(raw) if raw is not None and raw != "" else time.time_ns()


def _recv_exact(sock: ssl.SSLSocket, length: int) -> bytes:
    parts: List[bytes] = []
    remaining = length
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise RuntimeError("websocket connection closed unexpectedly")
        parts.append(chunk)
        remaining -= len(chunk)
    return b"".join(parts)


def _recv_until(sock: ssl.SSLSocket, marker: bytes) -> bytes:
    data = b""
    while marker not in data:
        chunk = sock.recv(4096)
        if not chunk:
            raise RuntimeError("socket closed before handshake completed")
        data += chunk
    return data


def _read_ws_frame(sock: ssl.SSLSocket) -> Tuple[int, bytes]:
    header = _recv_exact(sock, 2)
    first, second = header[0], header[1]
    opcode = first & 0x0F
    masked = (second & 0x80) != 0
    length = second & 0x7F
    if length == 126:
        length = struct.unpack("!H", _recv_exact(sock, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", _recv_exact(sock, 8))[0]
    mask = _recv_exact(sock, 4) if masked else b""
    payload = _recv_exact(sock, length) if length else b""
    if masked:
        payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
    return opcode, payload


def _send_ws_frame(sock: ssl.SSLSocket, opcode: int, payload: bytes) -> None:
    first = 0x80 | opcode
    mask_key = os.urandom(4)
    length = len(payload)
    if length < 126:
        header = struct.pack("!BB", first, 0x80 | length)
    elif length < (1 << 16):
        header = struct.pack("!BBH", first, 0x80 | 126, length)
    else:
        header = struct.pack("!BBQ", first, 0x80 | 127, length)
    masked = bytes(byte ^ mask_key[index % 4] for index, byte in enumerate(payload))
    sock.sendall(header + mask_key + masked)
