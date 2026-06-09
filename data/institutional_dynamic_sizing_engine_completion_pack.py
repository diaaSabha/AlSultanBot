from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.42-r44.0-r1"
STEP_NAME = "Institutional Dynamic Sizing Engine Completion Pack"

DEFAULT_R42_INPUT_DIR = Path("memory/controlled_micro_sizing_policy_review_candidate_freeze")
DEFAULT_R43_R2_INPUT_DIR = Path("memory/repaired_micro_shadow_rerun_cost_model_calibration")
DEFAULT_OUTPUT_DIR = Path("memory/institutional_dynamic_sizing_engine_completion_pack")
DEFAULT_MEMORY_ROOT = Path("memory")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

STATUS_COMPLETED = "INSTITUTIONAL_DYNAMIC_SIZING_ENGINE_COMPLETION_PACK_COMPLETED"
DECISION_READY = "INSTITUTIONAL_DYNAMIC_SIZING_ENGINE_COMPLETION_READY_FOR_SHADOW_VALIDATION_NO_ACTIVATION"
DECISION_HELD = "INSTITUTIONAL_DYNAMIC_SIZING_ENGINE_COMPLETION_HELD_FOR_REPAIR_NO_ACTIVATION"

DYNAMIC_POLICY_ID = "R44R1-INSTITUTIONAL-DYNAMIC-SIZING-ENGINE-0001"
ACTIVE_POLICY_ID = "R32R2R1-CAL-0003"

BASE_RISK_PERCENT = 0.005
MAX_RISK_PERCENT = 0.02
FRACTIONAL_KELLY_FACTOR = 0.25
ATR_PERIOD = 14
ATR_MULTIPLIER = 2.0
FEE_RATE = 0.0004
MIN_FEE_USD = 0.0001
MIN_NET_EDGE_USD = 0.005
ADV_LOOKBACK_CANDLES = 240
ADV_CEILING_PERCENT = 0.05
MAX_POSITION_NOTIONAL_PERCENT = 0.05
MAX_TOTAL_OPEN_RISK_PERCENT = 0.06
CORRELATION_THRESHOLD = 0.30
MAX_CORRELATION_PENALTY = 0.60
EXPECTED_MOVE_LOOKBACK = 90

SYMBOL_SPREAD_BPS = {
    "BTCUSDT": 1.0, "ETHUSDT": 1.2, "BNBUSDT": 2.0, "SOLUSDT": 2.5,
    "XRPUSDT": 2.0, "ADAUSDT": 3.0, "DOGEUSDT": 3.5, "LINKUSDT": 3.0,
    "AVAXUSDT": 3.0, "TRXUSDT": 2.5, "DOTUSDT": 3.2, "LTCUSDT": 2.2,
}

MARKET_STATE_TO_REGIME_MULTIPLIER = {
    "LOW_VOL_TREND": 1.00,
    "NORMAL_TREND": 0.85,
    "QUIET_RANGE": 0.70,
    "HIGH_VOL_CHOP": 0.50,
    "STRESS": 0.25,
    "UNCLEAR": 0.00,
    "LOW_EDGE_NO_TRADE": 0.00,
    "CHOPPY_RANDOM_WALK": 0.00,
    "TRENDING_UP_ROTATION": 0.85,
    "BREAKOUT_EXPANSION": 0.85,
    "RANGE_MEAN_REVERSION": 0.70,
    "RISK_OFF_SELL_PRESSURE": 0.25,
}

FLAGS = {
    "mega_step_created": True,
    "r44_0_draft_cleaned_and_not_used_as_baseline": True,
    "institutional_dynamic_sizing_engine_completion_created": True,
    "nav_total_equity_source_from_paper_wallet_created": True,
    "fractional_risk_capped_kelly_created": True,
    "atr_stop_distance_created": True,
    "volatility_scaled_position_size_created": True,
    "real_correlation_matrix_from_returns_created": True,
    "open_position_correlation_penalty_created": True,
    "official_market_state_regime_adapter_created": True,
    "liquidity_ceiling_from_adv_created": True,
    "cost_floor_minimum_viable_position_created": True,
    "break_even_return_per_symbol_created": True,
    "expected_move_vs_required_move_gate_created": True,
    "final_trade_skip_watch_decision_created": True,
    "pipeline_class_based_architecture_created": True,
    "fixed_micro_sizing_rejected_as_runtime_policy": True,
    "candidate_policy_runtime_activated": False,
    "candidate_policy_runtime_published": False,
    "capital_runtime_change_allowed": False,
    "paper_runtime_only": True,
    "public_live_data_evidence_only": True,
    "public_network_requests_limited_to_market_data": True,
    "shadow_validation_only": True,
    "no_runtime_activation": True,
    "private_runtime_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "live_activation_allowed": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "read_only_account_endpoint_executed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_order_sent_to_external_broker": False,
    "paper_close_sent_to_external_broker": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class PaperWalletState:
    nav_usd: float
    available_equity_usd: float
    open_risk_usd: float
    open_positions: List[Dict[str, Any]]
    source_path: str
    loaded_from_paper_wallet: bool

@dataclass(frozen=True)
class MarketDataBundle:
    symbol: str
    price: float
    atr: float
    atr_percent: float
    average_quote_volume_usd: float
    returns: List[float]
    expected_move_percent: float
    raw_market_state: str
    market_state_source: str

@dataclass(frozen=True)
class SizingInput:
    symbol: str
    direction: str
    nav_usd: float
    available_equity_usd: float
    base_risk_percent: float
    win_probability: float
    reward_risk_ratio: float
    market: MarketDataBundle

@dataclass(frozen=True)
class CoreRiskOutput:
    symbol: str
    nav_usd: float
    available_equity_usd: float
    base_risk_percent: float
    win_probability: float
    reward_risk_ratio: float
    raw_kelly_fraction: float
    capped_fractional_kelly: float
    applied_risk_percent: float
    risk_amount_usd: float
    layer_passed: bool

@dataclass(frozen=True)
class ATRStopOutput:
    symbol: str
    atr: float
    atr_multiplier: float
    stop_loss_distance_usd: float
    stop_loss_distance_percent: float
    layer_passed: bool

@dataclass(frozen=True)
class VolatilitySizingOutput:
    symbol: str
    risk_amount_usd: float
    stop_loss_distance_usd: float
    raw_units: float
    raw_position_notional_usd: float
    layer_passed: bool

@dataclass(frozen=True)
class CorrelationMatrixRow:
    symbol: str
    peer_symbol: str
    correlation: float

@dataclass(frozen=True)
class OpenPositionCorrelationOutput:
    symbol: str
    open_position_count: int
    weighted_open_correlation: float
    correlation_penalty: float
    incoming_position_notional_usd: float
    correlation_adjusted_position_usd: float
    layer_passed: bool

@dataclass(frozen=True)
class RegimeOutput:
    symbol: str
    market_state: str
    market_state_source: str
    incoming_position_notional_usd: float
    regime_multiplier: float
    regime_adjusted_position_usd: float
    layer_passed: bool

@dataclass(frozen=True)
class LiquidityOutput:
    symbol: str
    incoming_position_notional_usd: float
    adv_quote_volume_usd: float
    liquidity_ceiling_usd: float
    portfolio_notional_ceiling_usd: float
    executable_ceiling_usd: float
    ceiling_adjusted_position_usd: float
    layer_passed: bool

@dataclass(frozen=True)
class CostBreakEvenOutput:
    symbol: str
    position_notional_usd: float
    fee_rate: float
    spread_bps: float
    round_trip_fee_usd: float
    spread_cost_usd: float
    total_round_trip_cost_usd: float
    break_even_return_percent: float
    required_return_with_min_edge_percent: float
    expected_move_percent: float
    expected_gross_profit_usd: float
    expected_net_profit_usd: float
    minimum_viable_position_usd: float
    minimum_viable_position_reason: str
    cost_floor_passed: bool
    expected_move_gate_passed: bool
    layer_passed: bool

@dataclass(frozen=True)
class FinalDecision:
    symbol: str
    decision: str
    final_position_notional_usd: float
    risk_amount_usd: float
    applied_risk_percent: float
    stop_loss_distance_usd: float
    stop_loss_distance_percent: float
    correlation_penalty: float
    regime_multiplier: float
    liquidity_ceiling_usd: float
    break_even_return_percent: float
    required_return_with_min_edge_percent: float
    expected_move_percent: float
    expected_net_profit_usd: float
    minimum_viable_position_usd: float
    reason: str
    trade_allowed_for_shadow_validation: bool
    runtime_activation_allowed: bool
    real_order_allowed: bool

@dataclass(frozen=True)
class SizingGate:
    gate_id: str
    gate_name: str
    observed_value: float | int | str | bool | None
    required_value: float | int | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class Blocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | int | str | bool | None
    required_value: float | int | str | bool
    blocker_active: bool
    next_action: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default

def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y", "pass", "passed"}

def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))

def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def _fetch_klines(symbol: str, interval: str = "1m", limit: int = 480, timeout: int = 20) -> List[Any]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    req = urllib.request.Request(
        f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}",
        headers={"User-Agent": "AlSultanBot-r44-r1-institutional-sizing-paper-only"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"public_klines_status={resp.status}")
        return json.loads(resp.read().decode("utf-8"))

def _fallback_klines(symbol: str, limit: int = 480) -> List[Any]:
    seed = sum(ord(c) for c in symbol)
    price = 100.0 + (seed % 40)
    rows = []
    for i in range(limit):
        drift = 1.00022 if i % 5 else 0.99990
        if "BTC" in symbol or "ETH" in symbol:
            drift = 1.00028 if i % 4 else 0.99995
        price *= drift
        high = price * 1.0010
        low = price * 0.9990
        volume = 3000 + (i % 30) * 75 + (seed % 100)
        rows.append([i, str(price), str(high), str(low), str(price), str(volume), i, str(volume * price), 0, 0, 0, 0])
    return rows

def _close_prices(klines: Sequence[Any]) -> List[float]:
    out = []
    for k in klines:
        try:
            out.append(float(k[4]))
        except Exception:
            pass
    return out

def _returns_from_closes(closes: List[float]) -> List[float]:
    return [(closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes)) if closes[i - 1] > 0]

def _true_ranges(klines: Sequence[Any]) -> List[float]:
    ranges = []
    prev_close = None
    for k in klines:
        try:
            high = float(k[2]); low = float(k[3]); close = float(k[4])
        except Exception:
            continue
        if prev_close is None:
            tr = high - low
        else:
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        ranges.append(tr)
        prev_close = close
    return ranges

def _atr(klines: Sequence[Any], period: int = ATR_PERIOD) -> float:
    ranges = _true_ranges(klines)
    if not ranges:
        return 0.0
    return statistics.mean(ranges[-period:]) if len(ranges) >= period else statistics.mean(ranges)

def _average_quote_volume(klines: Sequence[Any]) -> float:
    values = []
    for k in klines[-ADV_LOOKBACK_CANDLES:]:
        try:
            values.append(float(k[5]) * float(k[4]))
        except Exception:
            pass
    return statistics.mean(values) if values else 0.0

def _pearson(a: List[float], b: List[float]) -> float:
    n = min(len(a), len(b))
    if n < 3:
        return 0.0
    x = a[-n:]; y = b[-n:]
    mx = statistics.mean(x); my = statistics.mean(y)
    vx = sum((v - mx) ** 2 for v in x)
    vy = sum((v - my) ** 2 for v in y)
    if vx <= 0 or vy <= 0:
        return 0.0
    cov = sum((x[i] - mx) * (y[i] - my) for i in range(n))
    return max(min(cov / math.sqrt(vx * vy), 1.0), -1.0)

class PaperWalletNAVSource:
    NAV_KEYS = ["nav_usd", "total_equity_usd", "equity_usd", "current_equity_usd", "final_equity_usd", "virtual_capital_usd", "wallet_nav_usd"]
    AVAILABLE_KEYS = ["available_equity_usd", "available_balance_usd", "cash_usd", "free_equity_usd"]
    OPEN_RISK_KEYS = ["open_risk_usd", "total_open_risk_usd", "paper_open_risk_usd"]

    def load(self, memory_root: Path = DEFAULT_MEMORY_ROOT) -> PaperWalletState:
        preferred = [
            memory_root / "live_public_market_data_paper_trading_virtual_capital_wallet" / "paper_wallet_state.json",
            memory_root / "live_public_market_data_paper_trading_virtual_capital_wallet" / "virtual_capital_wallet_report.json",
            memory_root / "paper_wallet" / "paper_wallet_state.json",
            memory_root / "paper_runtime_wallet" / "paper_wallet_state.json",
        ]
        candidates = [p for p in preferred if p.exists()]
        if memory_root.exists():
            candidates.extend(sorted(memory_root.rglob("*wallet*.json")))
            candidates.extend(sorted(memory_root.rglob("*capital*.json")))
            candidates.extend(sorted(memory_root.rglob("*paper*.json")))
        seen = set()
        for path in candidates:
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            data = _read_json(path)
            if not data:
                continue
            nav = self._first_number(data, self.NAV_KEYS)
            if nav <= 0:
                continue
            available = self._first_number(data, self.AVAILABLE_KEYS, nav)
            open_risk = self._first_number(data, self.OPEN_RISK_KEYS, 0.0)
            open_positions = self._extract_open_positions(data)
            return PaperWalletState(
                nav_usd=round(nav, 8),
                available_equity_usd=round(available, 8),
                open_risk_usd=round(open_risk, 8),
                open_positions=open_positions,
                source_path=str(path),
                loaded_from_paper_wallet=True,
            )
        return PaperWalletState(
            nav_usd=0.0,
            available_equity_usd=0.0,
            open_risk_usd=0.0,
            open_positions=[],
            source_path="PAPER_WALLET_SOURCE_NOT_FOUND",
            loaded_from_paper_wallet=False,
        )

    def _first_number(self, data: Dict[str, Any], keys: List[str], default: float = 0.0) -> float:
        for key in keys:
            if key in data:
                val = _safe_float(data.get(key), default)
                if val > 0 or default == 0.0:
                    return val
        return default

    def _extract_open_positions(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw = data.get("open_positions") or data.get("positions") or data.get("paper_open_positions") or []
        if isinstance(raw, dict):
            raw = list(raw.values())
        if not isinstance(raw, list):
            return []
        rows = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            symbol = str(item.get("symbol", "")).upper()
            if not symbol or symbol in {"UNKNOWN", "UNKNOWN_SYMBOL"}:
                continue
            notional = _safe_float(item.get("notional_usd", item.get("position_notional_usd", item.get("size_usd", 0.0))), 0.0)
            direction = str(item.get("direction", item.get("side", "LONG"))).upper()
            rows.append({"symbol": symbol, "notional_usd": notional, "direction": direction})
        return rows

class PublicMarketDataProvider:
    def load_symbol_data(self, symbols: List[str], allow_public_network: bool, progress: bool = False) -> tuple[Dict[str, List[Any]], bool, List[str]]:
        data: Dict[str, List[Any]] = {}
        network_used = False
        warnings: List[str] = []
        for symbol in symbols:
            if allow_public_network:
                try:
                    rows = _fetch_klines(symbol)
                    network_used = True
                    if progress:
                        print(f"public_r44_r1_dynamic_sizing_fetch_symbol={symbol} klines={len(rows)}")
                except Exception as exc:
                    warnings.append(f"PUBLIC_R44_R1_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
                    rows = _fallback_klines(symbol)
            else:
                rows = _fallback_klines(symbol)
            data[symbol] = rows
        return data, network_used, warnings

class OfficialMarketStateRegimeAdapter:
    def load_official_state_map(self, symbols: List[str], memory_root: Path = DEFAULT_MEMORY_ROOT) -> tuple[Dict[str, str], str]:
        candidate_files = []
        if memory_root.exists():
            candidate_files.extend(sorted(memory_root.rglob("*market_state*.csv")))
            candidate_files.extend(sorted(memory_root.rglob("*market_state*.json")))
            candidate_files.extend(sorted(memory_root.rglob("*regime*.csv")))
            candidate_files.extend(sorted(memory_root.rglob("*regime*.json")))
        state_map: Dict[str, str] = {}
        source = "OFFICIAL_MARKET_STATE_SOURCE_NOT_FOUND_LIVE_PUBLIC_ADAPTER_USED"
        for path in candidate_files:
            try:
                if path.suffix.lower() == ".csv":
                    rows = _read_csv(path)
                    for row in rows:
                        symbol = str(row.get("symbol", row.get("asset", ""))).upper()
                        state = str(row.get("market_state", row.get("regime", row.get("state", "")))).upper()
                        if symbol in symbols and state:
                            state_map[symbol] = state
                else:
                    data = _read_json(path)
                    rows = data.get("market_states") or data.get("states") or data.get("regimes") or []
                    if isinstance(rows, dict):
                        rows = [{"symbol": k, "market_state": v} for k, v in rows.items()]
                    for row in rows if isinstance(rows, list) else []:
                        if isinstance(row, dict):
                            symbol = str(row.get("symbol", row.get("asset", ""))).upper()
                            state = str(row.get("market_state", row.get("regime", row.get("state", "")))).upper()
                            if symbol in symbols and state:
                                state_map[symbol] = state
                if state_map:
                    source = str(path)
                    break
            except Exception:
                continue
        return state_map, source

    def infer_live_public_state(self, symbol: str, returns: List[float], atr_percent: float) -> str:
        if not returns:
            return "UNCLEAR"
        sample = returns[-120:] if len(returns) >= 120 else returns
        trend = sum(sample)
        vol = statistics.pstdev(sample) if len(sample) > 2 else 0.0
        if atr_percent > 0.015:
            return "STRESS"
        if vol > 0.003 and abs(trend) < 0.002:
            return "HIGH_VOL_CHOP"
        if trend > 0.004 and atr_percent < 0.007:
            return "LOW_VOL_TREND"
        if trend > 0.001:
            return "NORMAL_TREND"
        if atr_percent < 0.004:
            return "QUIET_RANGE"
        return "UNCLEAR"

class CorrelationMatrixEngine:
    def build(self, returns_map: Dict[str, List[float]]) -> List[CorrelationMatrixRow]:
        rows: List[CorrelationMatrixRow] = []
        symbols = sorted(returns_map.keys())
        for s1 in symbols:
            for s2 in symbols:
                corr = 1.0 if s1 == s2 else _pearson(returns_map.get(s1, []), returns_map.get(s2, []))
                rows.append(CorrelationMatrixRow(s1, s2, round(corr, 8)))
        return rows

    def lookup(self, matrix: List[CorrelationMatrixRow], symbol: str, peer: str) -> float:
        for row in matrix:
            if row.symbol == symbol and row.peer_symbol == peer:
                return row.correlation
        return 0.0

class MarketBundleBuilder:
    def __init__(self, regime_adapter: OfficialMarketStateRegimeAdapter) -> None:
        self.regime_adapter = regime_adapter

    def build(self, symbols: List[str], raw_data: Dict[str, List[Any]], memory_root: Path = DEFAULT_MEMORY_ROOT) -> List[MarketDataBundle]:
        official_map, official_source = self.regime_adapter.load_official_state_map(symbols, memory_root)
        bundles: List[MarketDataBundle] = []
        for symbol in symbols:
            klines = raw_data.get(symbol, [])
            closes = _close_prices(klines)
            returns = _returns_from_closes(closes)
            price = closes[-1] if closes else 0.0
            atr = _atr(klines)
            atr_percent = atr / price if price > 0 else 0.0
            state = official_map.get(symbol)
            state_source = official_source
            if not state:
                state = self.regime_adapter.infer_live_public_state(symbol, returns, atr_percent)
                state_source = "R44_R1_LIVE_PUBLIC_MARKET_STATE_ADAPTER"
            expected = self._expected_move_percent(returns)
            bundles.append(MarketDataBundle(
                symbol=symbol,
                price=round(price, 8),
                atr=round(atr, 8),
                atr_percent=round(atr_percent, 8),
                average_quote_volume_usd=round(_average_quote_volume(klines), 8),
                returns=[round(x, 10) for x in returns[-EXPECTED_MOVE_LOOKBACK:]],
                expected_move_percent=round(expected, 8),
                raw_market_state=state,
                market_state_source=state_source,
            ))
        return bundles

    def _expected_move_percent(self, returns: List[float]) -> float:
        if not returns:
            return 0.0
        sample = returns[-EXPECTED_MOVE_LOOKBACK:] if len(returns) >= EXPECTED_MOVE_LOOKBACK else returns
        positive = [r for r in sample if r > 0]
        avg = statistics.mean(sample)
        pos_avg = statistics.mean(positive) if positive else 0.0
        conservative = max(avg, pos_avg * 0.35)
        return max(min(conservative * 100.0, 0.35), -0.10)

class PerformanceEdgeEstimator:
    def estimate(self, bundle: MarketDataBundle) -> tuple[float, float]:
        returns = bundle.returns
        if not returns:
            return 0.50, 1.0
        wins = [x for x in returns if x > 0]
        losses = [abs(x) for x in returns if x < 0]
        win_prob = len(wins) / len(returns) if returns else 0.50
        avg_win = statistics.mean(wins) if wins else 0.0001
        avg_loss = statistics.mean(losses) if losses else 0.0001
        rr = avg_win / avg_loss if avg_loss > 0 else 1.0
        return max(min(win_prob, 0.90), 0.05), max(min(rr, 5.0), 0.10)

class CoreRiskFractionalKellyLayer:
    def apply(self, sizing_input: SizingInput) -> CoreRiskOutput:
        p = max(min(sizing_input.win_probability, 0.95), 0.05)
        b = max(sizing_input.reward_risk_ratio, 0.10)
        q = 1.0 - p
        raw_kelly = (b * p - q) / b
        capped_fractional = max(0.0, min(raw_kelly * FRACTIONAL_KELLY_FACTOR, MAX_RISK_PERCENT))
        applied_risk = min(BASE_RISK_PERCENT, capped_fractional) if capped_fractional > 0 else 0.0
        risk_amount = sizing_input.nav_usd * applied_risk
        return CoreRiskOutput(
            symbol=sizing_input.symbol,
            nav_usd=round(sizing_input.nav_usd, 8),
            available_equity_usd=round(sizing_input.available_equity_usd, 8),
            base_risk_percent=BASE_RISK_PERCENT,
            win_probability=round(p, 8),
            reward_risk_ratio=round(b, 8),
            raw_kelly_fraction=round(raw_kelly, 8),
            capped_fractional_kelly=round(capped_fractional, 8),
            applied_risk_percent=round(applied_risk, 8),
            risk_amount_usd=round(risk_amount, 8),
            layer_passed=risk_amount > 0,
        )

class ATRStopDistanceLayer:
    def apply(self, sizing_input: SizingInput) -> ATRStopOutput:
        stop_distance = sizing_input.market.atr * ATR_MULTIPLIER
        stop_percent = stop_distance / sizing_input.market.price if sizing_input.market.price > 0 else 0.0
        return ATRStopOutput(
            symbol=sizing_input.symbol,
            atr=sizing_input.market.atr,
            atr_multiplier=ATR_MULTIPLIER,
            stop_loss_distance_usd=round(stop_distance, 8),
            stop_loss_distance_percent=round(stop_percent * 100.0, 8),
            layer_passed=stop_distance > 0 and sizing_input.market.price > 0,
        )

class VolatilityScaledPositionSizingLayer:
    def apply(self, sizing_input: SizingInput, core: CoreRiskOutput, stop: ATRStopOutput) -> VolatilitySizingOutput:
        raw_units = core.risk_amount_usd / stop.stop_loss_distance_usd if stop.stop_loss_distance_usd > 0 else 0.0
        raw_notional = raw_units * sizing_input.market.price
        return VolatilitySizingOutput(
            symbol=sizing_input.symbol,
            risk_amount_usd=core.risk_amount_usd,
            stop_loss_distance_usd=stop.stop_loss_distance_usd,
            raw_units=round(raw_units, 8),
            raw_position_notional_usd=round(raw_notional, 8),
            layer_passed=raw_notional > 0,
        )

class OpenPositionCorrelationPenaltyGuard:
    def __init__(self, matrix_engine: CorrelationMatrixEngine) -> None:
        self.matrix_engine = matrix_engine

    def apply(
        self,
        symbol: str,
        open_positions: List[Dict[str, Any]],
        matrix: List[CorrelationMatrixRow],
        vol: VolatilitySizingOutput,
    ) -> OpenPositionCorrelationOutput:
        weighted = 0.0
        total_weight = 0.0
        for pos in open_positions:
            peer = str(pos.get("symbol", "")).upper()
            if not peer or peer == symbol:
                continue
            weight = max(_safe_float(pos.get("notional_usd"), 0.0), 0.0)
            corr = abs(self.matrix_engine.lookup(matrix, symbol, peer))
            weighted += corr * weight
            total_weight += weight
        weighted_corr = weighted / total_weight if total_weight > 0 else 0.0
        penalty = min(max((weighted_corr - CORRELATION_THRESHOLD) * 0.90, 0.0), MAX_CORRELATION_PENALTY)
        adjusted = vol.raw_position_notional_usd * (1.0 - penalty)
        return OpenPositionCorrelationOutput(
            symbol=symbol,
            open_position_count=len(open_positions),
            weighted_open_correlation=round(weighted_corr, 8),
            correlation_penalty=round(penalty, 8),
            incoming_position_notional_usd=vol.raw_position_notional_usd,
            correlation_adjusted_position_usd=round(adjusted, 8),
            layer_passed=adjusted > 0,
        )

class MarketStateRegimeMultiplierLayer:
    def apply(self, bundle: MarketDataBundle, corr: OpenPositionCorrelationOutput) -> RegimeOutput:
        multiplier = MARKET_STATE_TO_REGIME_MULTIPLIER.get(bundle.raw_market_state, 0.0)
        adjusted = corr.correlation_adjusted_position_usd * multiplier
        return RegimeOutput(
            symbol=bundle.symbol,
            market_state=bundle.raw_market_state,
            market_state_source=bundle.market_state_source,
            incoming_position_notional_usd=corr.correlation_adjusted_position_usd,
            regime_multiplier=round(multiplier, 8),
            regime_adjusted_position_usd=round(adjusted, 8),
            layer_passed=multiplier > 0 and adjusted > 0,
        )

class LiquidityCeilingADVLayer:
    def apply(self, sizing_input: SizingInput, regime: RegimeOutput) -> LiquidityOutput:
        liquidity_ceiling = sizing_input.market.average_quote_volume_usd * ADV_CEILING_PERCENT
        portfolio_ceiling = sizing_input.nav_usd * MAX_POSITION_NOTIONAL_PERCENT
        executable_ceiling = min(liquidity_ceiling, portfolio_ceiling, sizing_input.available_equity_usd)
        ceiling_adjusted = min(regime.regime_adjusted_position_usd, executable_ceiling)
        return LiquidityOutput(
            symbol=sizing_input.symbol,
            incoming_position_notional_usd=regime.regime_adjusted_position_usd,
            adv_quote_volume_usd=sizing_input.market.average_quote_volume_usd,
            liquidity_ceiling_usd=round(liquidity_ceiling, 8),
            portfolio_notional_ceiling_usd=round(portfolio_ceiling, 8),
            executable_ceiling_usd=round(executable_ceiling, 8),
            ceiling_adjusted_position_usd=round(ceiling_adjusted, 8),
            layer_passed=ceiling_adjusted > 0 and executable_ceiling > 0,
        )

class CostFloorMinimumViablePositionLayer:
    def apply(self, sizing_input: SizingInput, liquidity: LiquidityOutput) -> CostBreakEvenOutput:
        position = liquidity.ceiling_adjusted_position_usd
        spread_bps = SYMBOL_SPREAD_BPS.get(sizing_input.symbol, 3.0)
        variable_cost_rate = FEE_RATE * 2.0 + spread_bps / 10000.0
        fee = position * FEE_RATE * 2.0
        spread = position * (spread_bps / 10000.0)
        total_cost = max(fee + spread, MIN_FEE_USD)
        break_even_return = total_cost / position * 100.0 if position > 0 else 999.0
        required_return = (total_cost + MIN_NET_EDGE_USD) / position * 100.0 if position > 0 else 999.0
        expected_return = max(sizing_input.market.expected_move_percent, 0.0)
        expected_gross = position * expected_return / 100.0
        expected_net = expected_gross - total_cost
        edge_rate = expected_return / 100.0 - variable_cost_rate
        if edge_rate > 0:
            min_viable = MIN_NET_EDGE_USD / edge_rate
            min_reason = "VARIABLE_COST_EDGE_POSITIVE"
        else:
            min_viable = float("inf")
            min_reason = "EXPECTED_MOVE_DOES_NOT_EXCEED_VARIABLE_COST"
        cost_floor = position >= min_viable if math.isfinite(min_viable) else False
        expected_gate = expected_return >= required_return
        return CostBreakEvenOutput(
            symbol=sizing_input.symbol,
            position_notional_usd=round(position, 8),
            fee_rate=FEE_RATE,
            spread_bps=spread_bps,
            round_trip_fee_usd=round(fee, 8),
            spread_cost_usd=round(spread, 8),
            total_round_trip_cost_usd=round(total_cost, 8),
            break_even_return_percent=round(break_even_return, 8),
            required_return_with_min_edge_percent=round(required_return, 8),
            expected_move_percent=round(sizing_input.market.expected_move_percent, 8),
            expected_gross_profit_usd=round(expected_gross, 8),
            expected_net_profit_usd=round(expected_net, 8),
            minimum_viable_position_usd=round(min_viable, 8) if math.isfinite(min_viable) else 999999999.0,
            minimum_viable_position_reason=min_reason,
            cost_floor_passed=cost_floor,
            expected_move_gate_passed=expected_gate,
            layer_passed=cost_floor and expected_gate and expected_net >= MIN_NET_EDGE_USD,
        )

class FinalTradeSkipWatchDecisionLayer:
    def apply(
        self,
        sizing_input: SizingInput,
        core: CoreRiskOutput,
        stop: ATRStopOutput,
        vol: VolatilitySizingOutput,
        corr: OpenPositionCorrelationOutput,
        regime: RegimeOutput,
        liquidity: LiquidityOutput,
        cost: CostBreakEvenOutput,
    ) -> FinalDecision:
        if not core.layer_passed:
            decision, reason = "SKIP", "CORE_RISK_KELLY_OR_RISK_AMOUNT_ZERO"
        elif not stop.layer_passed:
            decision, reason = "SKIP", "ATR_STOP_DISTANCE_INVALID"
        elif not vol.layer_passed:
            decision, reason = "SKIP", "VOLATILITY_SCALED_SIZE_ZERO"
        elif not corr.layer_passed:
            decision, reason = "SKIP", "CORRELATION_ADJUSTED_SIZE_ZERO"
        elif not regime.layer_passed:
            decision, reason = "WATCH", "MARKET_STATE_REGIME_NOT_TRADEABLE"
        elif not liquidity.layer_passed:
            decision, reason = "SKIP", "LIQUIDITY_OR_PORTFOLIO_CEILING_BLOCKED"
        elif not cost.cost_floor_passed:
            decision, reason = "SKIP", "MINIMUM_VIABLE_POSITION_NOT_MET"
        elif not cost.expected_move_gate_passed:
            decision, reason = "SKIP", "EXPECTED_MOVE_BELOW_REQUIRED_BREAK_EVEN_RETURN"
        elif not cost.layer_passed:
            decision, reason = "SKIP", "EXPECTED_NET_PROFIT_BELOW_COST_FLOOR"
        else:
            decision, reason = "TRADE", "INSTITUTIONAL_DYNAMIC_SIZE_APPROVED_FOR_SHADOW_VALIDATION_ONLY"
        final_size = cost.position_notional_usd if decision == "TRADE" else 0.0
        return FinalDecision(
            symbol=sizing_input.symbol,
            decision=decision,
            final_position_notional_usd=round(final_size, 8),
            risk_amount_usd=core.risk_amount_usd,
            applied_risk_percent=core.applied_risk_percent,
            stop_loss_distance_usd=stop.stop_loss_distance_usd,
            stop_loss_distance_percent=stop.stop_loss_distance_percent,
            correlation_penalty=corr.correlation_penalty,
            regime_multiplier=regime.regime_multiplier,
            liquidity_ceiling_usd=liquidity.liquidity_ceiling_usd,
            break_even_return_percent=cost.break_even_return_percent,
            required_return_with_min_edge_percent=cost.required_return_with_min_edge_percent,
            expected_move_percent=cost.expected_move_percent,
            expected_net_profit_usd=cost.expected_net_profit_usd,
            minimum_viable_position_usd=cost.minimum_viable_position_usd,
            reason=reason,
            trade_allowed_for_shadow_validation=decision == "TRADE",
            runtime_activation_allowed=False,
            real_order_allowed=False,
        )

class InstitutionalDynamicSizingCompletionPipeline:
    def __init__(self) -> None:
        self.market_state_adapter = OfficialMarketStateRegimeAdapter()
        self.market_builder = MarketBundleBuilder(self.market_state_adapter)
        self.edge_estimator = PerformanceEdgeEstimator()
        self.matrix_engine = CorrelationMatrixEngine()
        self.core = CoreRiskFractionalKellyLayer()
        self.atr_stop = ATRStopDistanceLayer()
        self.volatility_size = VolatilityScaledPositionSizingLayer()
        self.open_corr = OpenPositionCorrelationPenaltyGuard(self.matrix_engine)
        self.regime = MarketStateRegimeMultiplierLayer()
        self.liquidity = LiquidityCeilingADVLayer()
        self.cost_floor = CostFloorMinimumViablePositionLayer()
        self.final = FinalTradeSkipWatchDecisionLayer()

    def evaluate_symbol(
        self,
        bundle: MarketDataBundle,
        wallet: PaperWalletState,
        matrix: List[CorrelationMatrixRow],
    ) -> Tuple[CoreRiskOutput, ATRStopOutput, VolatilitySizingOutput, OpenPositionCorrelationOutput, RegimeOutput, LiquidityOutput, CostBreakEvenOutput, FinalDecision]:
        win_prob, rr = self.edge_estimator.estimate(bundle)
        sizing_input = SizingInput(
            symbol=bundle.symbol,
            direction="LONG",
            nav_usd=wallet.nav_usd,
            available_equity_usd=wallet.available_equity_usd,
            base_risk_percent=BASE_RISK_PERCENT,
            win_probability=win_prob,
            reward_risk_ratio=rr,
            market=bundle,
        )
        core = self.core.apply(sizing_input)
        stop = self.atr_stop.apply(sizing_input)
        vol = self.volatility_size.apply(sizing_input, core, stop)
        corr = self.open_corr.apply(bundle.symbol, wallet.open_positions, matrix, vol)
        reg = self.regime.apply(bundle, corr)
        liq = self.liquidity.apply(sizing_input, reg)
        cost = self.cost_floor.apply(sizing_input, liq)
        final = self.final.apply(sizing_input, core, stop, vol, corr, reg, liq, cost)
        return core, stop, vol, corr, reg, liq, cost, final

def load_symbols_from_r42(r42_input_dir: Path) -> List[str]:
    rows = _read_csv(r42_input_dir / "r42_micro_sizing_policy_candidate.csv")
    symbols = [str(row.get("symbol", "")).upper() for row in rows if _truthy(row.get("policy_row_passed"))]
    symbols = [s for s in symbols if s and s not in {"UNKNOWN", "UNKNOWN_SYMBOL"}]
    return sorted(set(symbols))

def build_gates(
    wallet: PaperWalletState,
    r42_report: Dict[str, Any],
    r43r2_report: Dict[str, Any],
    symbols: List[str],
    bundles: List[MarketDataBundle],
    matrix_rows: List[CorrelationMatrixRow],
    decisions: List[FinalDecision],
    network_used: bool,
    warnings: List[str],
    allow_public_network: bool,
) -> List[SizingGate]:
    trade_count = sum(1 for d in decisions if d.decision == "TRADE")
    skip_count = sum(1 for d in decisions if d.decision == "SKIP")
    watch_count = sum(1 for d in decisions if d.decision == "WATCH")
    return [
        SizingGate("R44R1-GATE-0001", "paper_wallet_nav_source_loaded", wallet.loaded_from_paper_wallet, True, wallet.loaded_from_paper_wallet and wallet.nav_usd > 0, "CRITICAL", "NAV / Total Equity must come from Paper Wallet."),
        SizingGate("R44R1-GATE-0002", "source_r42_loaded", bool(r42_report), True, bool(r42_report), "HIGH", "R42 candidate universe source."),
        SizingGate("R44R1-GATE-0003", "source_r43_r2_context_loaded", bool(r43r2_report), True, bool(r43r2_report), "HIGH", "R43-r2 failure context used to replace MICRO sizing."),
        SizingGate("R44R1-GATE-0004", "symbol_count", len(symbols), ">=3", len(symbols) >= 3, "HIGH", "Enough symbols for sizing engine review."),
        SizingGate("R44R1-GATE-0005", "public_network_used_when_allowed", network_used, True, network_used if allow_public_network else True, "CRITICAL", "Public live evidence when allowed."),
        SizingGate("R44R1-GATE-0006", "offline_network_blocked", network_used if not allow_public_network else False, False, (not network_used if not allow_public_network else True), "CRITICAL", "No network in offline mode."),
        SizingGate("R44R1-GATE-0007", "warning_count", len(warnings), 0, len(warnings) == 0, "HIGH", "No public fetch warnings."),
        SizingGate("R44R1-GATE-0008", "market_bundle_count", len(bundles), len(symbols), len(bundles) == len(symbols) and len(bundles) > 0, "HIGH", "Market bundles per symbol."),
        SizingGate("R44R1-GATE-0009", "correlation_matrix_rows", len(matrix_rows), len(symbols) * len(symbols), len(matrix_rows) == len(symbols) * len(symbols) and len(matrix_rows) > 0, "HIGH", "Real correlation matrix from returns."),
        SizingGate("R44R1-GATE-0010", "decision_count", len(decisions), len(symbols), len(decisions) == len(symbols) and len(decisions) > 0, "HIGH", "Final decisions per symbol."),
        SizingGate("R44R1-GATE-0011", "trade_skip_watch_decisions", f"T={trade_count}/S={skip_count}/W={watch_count}", "created", trade_count + skip_count + watch_count == len(decisions), "HIGH", "TRADE/SKIP/WATCH output."),
        SizingGate("R44R1-GATE-0012", "all_final_decisions_no_runtime_activation", all(not d.runtime_activation_allowed for d in decisions), True, all(not d.runtime_activation_allowed for d in decisions), "CRITICAL", "No runtime activation."),
        SizingGate("R44R1-GATE-0013", "all_final_decisions_no_real_orders", all(not d.real_order_allowed for d in decisions), True, all(not d.real_order_allowed for d in decisions), "CRITICAL", "No real orders."),
        SizingGate("R44R1-GATE-0014", "candidate_runtime_activated", FLAGS["candidate_policy_runtime_activated"], False, not FLAGS["candidate_policy_runtime_activated"], "CRITICAL", "No candidate runtime activation."),
        SizingGate("R44R1-GATE-0015", "capital_runtime_change", FLAGS["capital_runtime_change_allowed"], False, not FLAGS["capital_runtime_change_allowed"], "CRITICAL", "No capital runtime change."),
        SizingGate("R44R1-GATE-0016", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        SizingGate("R44R1-GATE-0017", "no_private_endpoint", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        SizingGate("R44R1-GATE-0018", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        SizingGate("R44R1-GATE-0019", "no_order_endpoint", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        SizingGate("R44R1-GATE-0020", "no_real_order_submission", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real order submission."),
        SizingGate("R44R1-GATE-0021", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(gates: List[SizingGate]) -> List[Blocker]:
    base = [
        Blocker("R44R1-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime"),
        Blocker("R44R1-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints"),
        Blocker("R44R1-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only"),
        Blocker("R44R1-BLOCKER-0004", "RUNTIME_ACTIVATION", "Dynamic sizing runtime activation blocked", False, False, True, "Shadow/design review only"),
    ]
    return base + [
        Blocker(f"R44R1-BLOCKER-{gate.gate_id}", "SIZING_COMPLETION_GATE", gate.gate_name, gate.observed_value, gate.required_value, True, "Repair before dynamic sizing shadow validation.")
        for gate in gates if gate.severity in {"CRITICAL", "HIGH"} and not gate.gate_passed
    ]

def run_institutional_dynamic_sizing_engine_completion_pack(
    r42_input_dir: Path | str = DEFAULT_R42_INPUT_DIR,
    r43_r2_input_dir: Path | str = DEFAULT_R43_R2_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    memory_root: Path | str = DEFAULT_MEMORY_ROOT,
    allow_public_network: bool = True,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r42_input_dir = Path(r42_input_dir)
    r43_r2_input_dir = Path(r43_r2_input_dir)
    output_dir = Path(output_dir)
    memory_root = Path(memory_root)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    r42_report = _read_json(r42_input_dir / "controlled_micro_sizing_policy_review_candidate_freeze_report.json")
    r43r2_report = _read_json(r43_r2_input_dir / "repaired_micro_shadow_rerun_cost_model_calibration_report.json")
    symbols = load_symbols_from_r42(r42_input_dir)
    if not symbols:
        symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT"]

    wallet = PaperWalletNAVSource().load(memory_root)
    provider = PublicMarketDataProvider()
    raw_data, network_used, warnings = provider.load_symbol_data(symbols, allow_public_network=allow_public_network, progress=progress)

    pipeline = InstitutionalDynamicSizingCompletionPipeline()
    bundles = pipeline.market_builder.build(symbols, raw_data, memory_root=memory_root)
    returns_map = {bundle.symbol: bundle.returns for bundle in bundles}
    matrix_rows = pipeline.matrix_engine.build(returns_map)

    core_rows: List[CoreRiskOutput] = []
    stop_rows: List[ATRStopOutput] = []
    vol_rows: List[VolatilitySizingOutput] = []
    corr_rows: List[OpenPositionCorrelationOutput] = []
    regime_rows: List[RegimeOutput] = []
    liquidity_rows: List[LiquidityOutput] = []
    cost_rows: List[CostBreakEvenOutput] = []
    decisions: List[FinalDecision] = []

    for bundle in bundles:
        core, stop, vol, corr, regime, liquidity, cost, final = pipeline.evaluate_symbol(bundle, wallet, matrix_rows)
        core_rows.append(core)
        stop_rows.append(stop)
        vol_rows.append(vol)
        corr_rows.append(corr)
        regime_rows.append(regime)
        liquidity_rows.append(liquidity)
        cost_rows.append(cost)
        decisions.append(final)

    gates = build_gates(wallet, r42_report, r43r2_report, symbols, bundles, matrix_rows, decisions, network_used, warnings, allow_public_network)
    blockers = build_blockers(gates)
    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)

    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R44_0_R1_DYNAMIC_SIZING_COMPLETION_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R44_0_R1_DYNAMIC_SIZING_COMPLETION_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    artifacts = {
        "r44_r1_paper_wallet_nav_source.csv": [asdict(wallet)],
        "r44_r1_market_data_bundles.csv": [asdict(x) for x in bundles],
        "r44_r1_real_correlation_matrix.csv": [asdict(x) for x in matrix_rows],
        "r44_r1_core_risk_fractional_kelly.csv": [asdict(x) for x in core_rows],
        "r44_r1_atr_stop_distance.csv": [asdict(x) for x in stop_rows],
        "r44_r1_volatility_scaled_position_size.csv": [asdict(x) for x in vol_rows],
        "r44_r1_open_position_correlation_penalty.csv": [asdict(x) for x in corr_rows],
        "r44_r1_market_state_regime_multiplier.csv": [asdict(x) for x in regime_rows],
        "r44_r1_liquidity_ceiling_adv.csv": [asdict(x) for x in liquidity_rows],
        "r44_r1_cost_floor_minimum_viable_position.csv": [asdict(x) for x in cost_rows],
        "r44_r1_final_trade_skip_watch_decisions.csv": [asdict(x) for x in decisions],
        "r44_r1_sizing_completion_gates.csv": [asdict(x) for x in gates],
        "r44_r1_blocker_matrix.csv": [asdict(x) for x in blockers],
    }
    for name, rows in artifacts.items():
        _write_csv(output_dir / name, rows)

    trade_count = sum(1 for d in decisions if d.decision == "TRADE")
    skip_count = sum(1 for d in decisions if d.decision == "SKIP")
    watch_count = sum(1 for d in decisions if d.decision == "WATCH")
    final_notional = sum(d.final_position_notional_usd for d in decisions)
    expected_net = sum(d.expected_net_profit_usd for d in decisions if d.decision == "TRADE")

    report = {
        "r44_r1_status": STATUS_COMPLETED,
        "r44_r1_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "dynamic_policy_id": DYNAMIC_POLICY_ID,
        "active_policy_id": ACTIVE_POLICY_ID,
        "source_r42_report_loaded": bool(r42_report),
        "source_r42_passed": r42_report.get("r42_passed"),
        "source_r43_r2_report_loaded": bool(r43r2_report),
        "source_r43_r2_passed": r43r2_report.get("r43_r2_passed"),
        "source_r43_r2_decision": r43r2_report.get("r43_r2_decision"),
        "paper_wallet_nav_source_loaded": wallet.loaded_from_paper_wallet,
        "paper_wallet_source_path": wallet.source_path,
        "paper_wallet_nav_usd": wallet.nav_usd,
        "paper_wallet_available_equity_usd": wallet.available_equity_usd,
        "paper_wallet_open_risk_usd": wallet.open_risk_usd,
        "paper_wallet_open_position_count": len(wallet.open_positions),
        "allow_public_network": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "symbol_count": len(symbols),
        "market_bundle_count": len(bundles),
        "correlation_matrix_row_count": len(matrix_rows),
        "core_risk_row_count": len(core_rows),
        "atr_stop_row_count": len(stop_rows),
        "volatility_sizing_row_count": len(vol_rows),
        "open_position_correlation_row_count": len(corr_rows),
        "regime_multiplier_row_count": len(regime_rows),
        "liquidity_ceiling_row_count": len(liquidity_rows),
        "cost_floor_row_count": len(cost_rows),
        "final_decision_count": len(decisions),
        "trade_decision_count": trade_count,
        "skip_decision_count": skip_count,
        "watch_decision_count": watch_count,
        "total_shadow_trade_notional_usd": round(final_notional, 8),
        "expected_shadow_net_profit_usd": round(expected_net, 8),
        "max_final_position_notional_usd": max([d.final_position_notional_usd for d in decisions] or [0.0]),
        "avg_applied_risk_percent": round(statistics.mean([d.applied_risk_percent for d in decisions]) if decisions else 0.0, 8),
        "sizing_gate_count": len(gates),
        "sizing_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "sizing_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r44_r1_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_dynamic_sizing_shadow_validation_allowed": passed,
        "next_candidate_runtime_activation_allowed": False,
        "next_capital_runtime_change_allowed": False,
        "next_private_runtime_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_signed_request_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }

    _write_json(output_dir / "institutional_dynamic_sizing_engine_completion_pack_report.json", report)
    _write_json(output_dir / "r44_r1_institutional_dynamic_sizing_manifest.json", {
        "version": VERSION,
        "dynamic_policy_id": DYNAMIC_POLICY_ID,
        "required_layers": [
            "NAV / Total Equity Source from Paper Wallet",
            "Fractional Risk + capped Kelly",
            "ATR Stop Distance",
            "Volatility-Scaled Position Size",
            "Real Correlation Matrix from returns",
            "Open Position Correlation Penalty",
            "Market State / Regime Multiplier from official adapter",
            "Liquidity Ceiling from ADV",
            "Cost Floor / Minimum Viable Position",
            "Break-even Return per symbol",
            "Expected Move vs Required Move Gate",
            "Final Decision TRADE / SKIP / WATCH",
        ],
        "formulas": [
            "Risk Amount = Total Equity * Risk %",
            "Stop Loss Distance = ATR Multiplier * ATR",
            "Position Size = Risk Amount / Stop Loss Distance",
            "Adjusted Size = Position Size * (1 - Correlation Penalty)",
            "Final Size = Adjusted Size * Regime Multiplier",
            "Liquidity Ceiling = ADV * Ceiling %",
            "Break-even Return = Total Round Trip Cost / Position Size",
            "Minimum Viable Position = Minimum Net Edge / (Expected Return Rate - Variable Cost Rate)",
        ],
        "runtime_activation_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
        "r44_r1_passed": passed,
    })
    _write_csv(output_dir / "r44_0_r1_artifact_manifest.csv", [
        {"artifact_name": name, "created": True} for name in list(artifacts.keys()) + [
            "institutional_dynamic_sizing_engine_completion_pack_report.json",
            "r44_r1_institutional_dynamic_sizing_manifest.json",
        ]
    ])

    if progress:
        keys = [
            "r44_r1_status","r44_r1_decision","version","dynamic_policy_id",
            "source_r42_report_loaded","source_r42_passed","source_r43_r2_report_loaded",
            "source_r43_r2_passed","source_r43_r2_decision","paper_wallet_nav_source_loaded",
            "paper_wallet_source_path","paper_wallet_nav_usd","paper_wallet_available_equity_usd",
            "paper_wallet_open_risk_usd","paper_wallet_open_position_count","allow_public_network",
            "network_used","public_network_requests_executed","public_data_source","warning_count",
            "warning_summary","symbol_count","market_bundle_count","correlation_matrix_row_count",
            "core_risk_row_count","atr_stop_row_count","volatility_sizing_row_count",
            "open_position_correlation_row_count","regime_multiplier_row_count",
            "liquidity_ceiling_row_count","cost_floor_row_count","final_decision_count",
            "trade_decision_count","skip_decision_count","watch_decision_count",
            "total_shadow_trade_notional_usd","expected_shadow_net_profit_usd",
            "max_final_position_notional_usd","avg_applied_risk_percent","sizing_gate_count",
            "sizing_gate_pass_count","sizing_gate_fail_count","blocker_count","active_blocker_count",
            "r44_0_draft_cleaned_and_not_used_as_baseline","institutional_dynamic_sizing_engine_completion_created",
            "nav_total_equity_source_from_paper_wallet_created","fractional_risk_capped_kelly_created",
            "atr_stop_distance_created","volatility_scaled_position_size_created",
            "real_correlation_matrix_from_returns_created","open_position_correlation_penalty_created",
            "official_market_state_regime_adapter_created","liquidity_ceiling_from_adv_created",
            "cost_floor_minimum_viable_position_created","break_even_return_per_symbol_created",
            "expected_move_vs_required_move_gate_created","final_trade_skip_watch_decision_created",
            "pipeline_class_based_architecture_created","fixed_micro_sizing_rejected_as_runtime_policy",
            "candidate_policy_runtime_activated","candidate_policy_runtime_published","capital_runtime_change_allowed",
            "paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","no_runtime_activation",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed",
            "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded",
            "private_endpoint_used","signed_request_builder_created","signed_request_used",
            "order_endpoint_used","real_order_request_created","real_order_submitted","live_trading_enabled",
            "runtime_publish_allowed","config_write_allowed","r44_r1_passed","critical_gate_fail_count",
            "high_gate_fail_count","risk_final_authority","next_dynamic_sizing_shadow_validation_allowed",
            "next_candidate_runtime_activation_allowed","next_capital_runtime_change_allowed",
            "next_private_runtime_activation_allowed","next_real_credential_allowed","next_api_key_activation_allowed",
            "next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed",
            "blocker_summary"
        ]
        for key in keys:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report

def run_default_institutional_dynamic_sizing_engine_completion_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_institutional_dynamic_sizing_engine_completion_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r42-input-dir", default=str(DEFAULT_R42_INPUT_DIR))
    parser.add_argument("--r43-r2-input-dir", default=str(DEFAULT_R43_R2_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--memory-root", default=str(DEFAULT_MEMORY_ROOT))
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_institutional_dynamic_sizing_engine_completion_pack(
        r42_input_dir=args.r42_input_dir,
        r43_r2_input_dir=args.r43_r2_input_dir,
        output_dir=args.output_dir,
        memory_root=args.memory_root,
        allow_public_network=not args.no_public_network,
        overwrite=args.overwrite,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
