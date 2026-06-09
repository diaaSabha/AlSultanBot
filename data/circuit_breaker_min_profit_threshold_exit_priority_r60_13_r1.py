
from __future__ import annotations

"""
r60.13-r1 — Circuit Breaker Minimum Profit Threshold + Exit Priority Calibration

Paper Observation Close Only / No Orders

Purpose:
- Patch r60.13 Exit Intelligence Engine v1 so portfolio-level circuit breaker does not close tiny single-position profits too early.
- Replay r60.11 cycle rows through calibrated exit engine.
- Keep all outputs paper-observation close only.
- No runtime start, no live network, no orders, no private/signed/order endpoints.

Critical fix:
- CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK is allowed only if session_hwm >= account_size_usd * 0.005.
- For 500 USD account, min threshold = 2.50 USD.
- Small paper profit fluctuations must be handled by ProfitProtection, MarketSignal, or Time/Momentum layers, not Portfolio Circuit Breaker.
"""

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

VERSION = "0.45.7.60-r60.13-r1"
STEP_NAME = "Circuit Breaker Minimum Profit Threshold + Exit Priority Calibration"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_11_OBSERVATION_PATH = R60_ROOT / "r60_11_1h_public_paper_observation_latest.json"
R60_11_CYCLES_PATH = R60_ROOT / "r60_11_1h_public_paper_observation_cycles.csv"
R60_12_REVIEW_PATH = R60_ROOT / "r60_12_1h_observation_attribution_exit_policy_review_latest.json"
R60_13_SOURCE_PATH = R60_ROOT / "r60_13_exit_intelligence_engine_latest.json"

POSITION_STATE_JSON_PATH = R60_ROOT / "r60_13_r1_position_state_latest.json"
EXIT_DECISION_LEDGER_CSV_PATH = R60_ROOT / "r60_13_r1_exit_decision_ledger.csv"
CLOSED_OBSERVATIONS_CSV_PATH = R60_ROOT / "r60_13_r1_closed_observations.csv"
EXIT_ENGINE_JSON_PATH = R60_ROOT / "r60_13_r1_exit_intelligence_engine_latest.json"
DASHBOARD_STATUS_PATH = R60_ROOT / "r60_13_r1_latest_runtime_status_exit_engine.json"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_13_r1_source_of_truth.json"

LEGACY_DASHBOARD_PATH = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/latest_runtime_status.json")

ACCOUNT_SIZE_USD = 500.0
CIRCUIT_BREAK_MIN_PROTECT_FRACTION = 0.005
CIRCUIT_BREAK_MIN_PROTECT_USD = round(ACCOUNT_SIZE_USD * CIRCUIT_BREAK_MIN_PROTECT_FRACTION, 8)

PROFIT_LOCK_ARM_FRACTION_OF_RISK_HEAT = 0.20
HWM_GIVEBACK_EXIT_FRACTION_OF_RISK_HEAT = 0.35
PROFIT_LOCK_HWM_GIVEBACK_PCT = 0.50
TAKER_WEAKNESS_THRESHOLD = 0.35
DEPTH50_BEARISH_THRESHOLD = -0.50
BOOK_SELLERS_DOMINANT_THRESHOLD = 0.40
MARKET_SIGNAL_CUT_LOSS_RISK_FRACTION = 0.50
DEFAULT_CYCLE_SECONDS = 60

STRUCTURAL_STOP_MULTIPLIERS = {
    "TREND_BULL_LONG": 1.35,
    "VOLATILITY_PULLBACK": 1.20,
    "FUNDING_SHORT": 1.25,
    "MEAN_REVERSION": 0.90,
}
TP1_ATR_MULT = 1.00
TP2_ATR_MULT = 2.30
EARLY_ADVERSE_ATR_MULT = 0.60
TRAIL_ARM_ATR_MULT = 2.00
TRAIL_DISTANCE_ATR_MULT = 1.00

MAX_AGE_SECONDS_BY_EDGE = {
    "TREND_BULL_LONG": 3600,
    "VOLATILITY_PULLBACK": 1800,
    "FUNDING_SHORT": 7200,
    "MEAN_REVERSION": 900,
}
MOMENTUM_CHECK_AFTER_SECONDS = 900
MIN_PROGRESS_ATR = 0.30
NEGATIVE_STREAK_EXIT_CYCLES = 10


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def governance_locks() -> Dict[str, object]:
    return {
        "public_data_only": True,
        "paper_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "paper_order_request_created": False,
        "paper_position_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "paper_smoke_auto_started": False,
        "auto_start_enabled": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "network_used": False,
        "position_opening_enabled": False,
        "paper_observation_close_only": True,
        "actual_runtime_executed": False,
        "runtime_logic_changed": False,
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _f(value, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def read_cycles_from_csv(path: Path) -> List[Dict[str, object]]:
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def load_cycle_rows(obs: dict) -> List[Dict[str, object]]:
    rows = list(obs.get("cycle_rows", []) or [])
    if rows:
        return sorted(rows, key=lambda r: int(r.get("cycle_index", 0) or 0))
    return sorted(read_cycles_from_csv(R60_11_CYCLES_PATH), key=lambda r: int(r.get("cycle_index", 0) or 0))


def pnl_usd(direction: str, entry_price: float, current_price: float, allocation_usd: float) -> float:
    if entry_price <= 0 or current_price <= 0 or allocation_usd <= 0:
        return 0.0
    raw = (current_price - entry_price) / entry_price
    if direction == "SHORT":
        raw = -raw
    return round(allocation_usd * raw, 8)


@dataclass
class ExitDecision:
    action: str
    fraction: float
    priority: str
    layer: str
    detail: Dict[str, object]
    warnings: List[str]


@dataclass
class PositionState:
    observation_id: str
    symbol: str
    edge_type: str
    direction: str
    state: str
    entry_price: float
    allocation_usd: float
    risk_heat_usd: float
    atr15_at_entry_pct: float
    remaining_fraction: float = 1.0
    realized_paper_pnl_usd: float = 0.0
    hwm_price: float = 0.0
    hwm_pnl_usd: float = 0.0
    lwm_pnl_usd: float = 0.0
    profit_lock_armed: bool = False
    profit_lock_level_usd: float = 0.0
    partial_tp1_reviewed: bool = False
    opened_cycle_index: int = 1
    closed_cycle_index: Optional[int] = None
    close_reason: Optional[str] = None
    close_price: Optional[float] = None
    close_timestamp_utc: Optional[str] = None


def hold(layer: str, warnings: Optional[List[str]] = None) -> ExitDecision:
    return ExitDecision(action="HOLD", fraction=0.0, priority="NONE", layer=layer, detail={}, warnings=warnings or [])


class CalibratedPortfolioCircuitBreaker:
    def __init__(self, account_size_usd: float = ACCOUNT_SIZE_USD, regime: str = "EXTREME_BULL"):
        self.account_size_usd = max(account_size_usd, 1.0)
        self.regime = regime
        self.session_hwm = 0.0
        self.min_profit_protect_threshold_usd = round(self.account_size_usd * CIRCUIT_BREAK_MIN_PROTECT_FRACTION, 8)
        self.session_loss_limits = {
            "EXTREME_BULL": 0.03,
            "BULL": 0.03,
            "HIGH_VOL": 0.015,
            "SIDEWAYS": 0.02,
            "BEAR": 0.03,
            "EXTREME_BEAR": 0.025,
        }

    def update(self, total_session_pnl: float) -> ExitDecision:
        if total_session_pnl > self.session_hwm:
            self.session_hwm = total_session_pnl

        limit = self.session_loss_limits.get(self.regime, 0.02)
        session_loss_pct = abs(min(0.0, total_session_pnl)) / self.account_size_usd
        if session_loss_pct > limit:
            return ExitDecision("CIRCUIT_BREAK_SESSION_LOSS_LIMIT", 1.0, "CRITICAL", "CIRCUIT_BREAKER", {"session_loss_pct": round(session_loss_pct, 8), "limit": limit}, [])

        if self.session_hwm > 0 and total_session_pnl > 0:
            drawdown_pct = (self.session_hwm - total_session_pnl) / self.session_hwm
            if drawdown_pct > 0.50:
                if self.session_hwm < self.min_profit_protect_threshold_usd:
                    return ExitDecision(
                        "HOLD",
                        0.0,
                        "NONE",
                        "CIRCUIT_BREAKER",
                        {
                            "circuit_break_suppressed": True,
                            "reason": "SESSION_HWM_BELOW_MIN_PROTECT_THRESHOLD",
                            "session_hwm_usd": round(self.session_hwm, 8),
                            "min_profit_protect_threshold_usd": self.min_profit_protect_threshold_usd,
                            "drawdown_pct": round(drawdown_pct, 8),
                        },
                        ["CIRCUIT_BREAK_SUPPRESSED_SMALL_PROFIT_HWM"],
                    )
                return ExitDecision("CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK", 1.0, "CRITICAL", "CIRCUIT_BREAKER", {"drawdown_pct": round(drawdown_pct, 8), "session_hwm_usd": round(self.session_hwm, 8), "min_profit_protect_threshold_usd": self.min_profit_protect_threshold_usd}, [])

        return hold("CIRCUIT_BREAKER")


class StructuralExitEngine:
    def __init__(self, position: PositionState):
        self.entry = position.entry_price
        self.direction = position.direction
        self.edge_type = position.edge_type
        self.atr_pct = position.atr15_at_entry_pct
        self.mult = STRUCTURAL_STOP_MULTIPLIERS.get(position.edge_type, 1.35)
        if self.direction == "LONG":
            self.initial_stop = self.entry * (1 - self.mult * self.atr_pct / 100.0)
            self.tp1 = self.entry * (1 + TP1_ATR_MULT * self.atr_pct / 100.0)
            self.tp2 = self.entry * (1 + TP2_ATR_MULT * self.atr_pct / 100.0)
        else:
            self.initial_stop = self.entry * (1 + self.mult * self.atr_pct / 100.0)
            self.tp1 = self.entry * (1 - TP1_ATR_MULT * self.atr_pct / 100.0)
            self.tp2 = self.entry * (1 - TP2_ATR_MULT * self.atr_pct / 100.0)
        self.current_stop = self.initial_stop

    def update(self, pos: PositionState, price: float, current_atr_pct: float) -> ExitDecision:
        if price <= 0:
            return hold("STRUCTURAL", warnings=["PRICE_UNAVAILABLE"])

        if pos.direction == "LONG":
            if price > pos.hwm_price:
                pos.hwm_price = price

            if price >= self.tp1 and not pos.partial_tp1_reviewed:
                self.current_stop = max(self.current_stop, pos.entry_price)
                return ExitDecision("EXIT_TP1_PARTIAL_REVIEW", 0.5, "HIGH", "STRUCTURAL", {"tp1": round(self.tp1, 8), "current_stop": round(self.current_stop, 8)}, [])

            if pos.hwm_price >= pos.entry_price * (1 + TRAIL_ARM_ATR_MULT * current_atr_pct / 100.0):
                trail_stop = pos.hwm_price * (1 - TRAIL_DISTANCE_ATR_MULT * current_atr_pct / 100.0)
                self.current_stop = max(self.current_stop, trail_stop)

            if price < pos.entry_price * (1 - EARLY_ADVERSE_ATR_MULT * current_atr_pct / 100.0):
                return ExitDecision("EXIT_EARLY_ADVERSE", 1.0, "HIGH", "STRUCTURAL", {"atr_pct": current_atr_pct}, [])

            if price <= self.current_stop:
                return ExitDecision("EXIT_STOP", 1.0, "HIGH", "STRUCTURAL", {"current_stop": round(self.current_stop, 8)}, [])

            if price >= self.tp2 and pos.partial_tp1_reviewed:
                return ExitDecision("EXIT_TP2_FULL", 1.0, "HIGH", "STRUCTURAL", {"tp2": round(self.tp2, 8)}, [])

        return hold("STRUCTURAL")


class ProfitProtectionEngine:
    def update(self, pos: PositionState, current_pnl_usd: float) -> ExitDecision:
        if current_pnl_usd > pos.hwm_pnl_usd:
            pos.hwm_pnl_usd = current_pnl_usd
        if current_pnl_usd < pos.lwm_pnl_usd:
            pos.lwm_pnl_usd = current_pnl_usd

        arm_threshold = max(0.01, pos.risk_heat_usd * PROFIT_LOCK_ARM_FRACTION_OF_RISK_HEAT)
        if pos.hwm_pnl_usd >= arm_threshold and not pos.profit_lock_armed:
            pos.profit_lock_armed = True
            pos.profit_lock_level_usd = max(0.0, pos.hwm_pnl_usd * 0.10)
            if pos.state == "OPEN":
                pos.state = "PROFIT_LOCK_ARMED"
            return ExitDecision("ARM_PROFIT_LOCK", 0.0, "INFO", "PROFIT_PROTECTION", {"arm_threshold_usd": round(arm_threshold, 8), "hwm_pnl_usd": round(pos.hwm_pnl_usd, 8), "lock_level_usd": round(pos.profit_lock_level_usd, 8)}, [])

        if pos.profit_lock_armed and pos.hwm_pnl_usd > 0:
            giveback = pos.hwm_pnl_usd - current_pnl_usd
            giveback_pct = giveback / pos.hwm_pnl_usd if pos.hwm_pnl_usd > 0 else 0.0
            if giveback_pct > PROFIT_LOCK_HWM_GIVEBACK_PCT:
                return ExitDecision("EXIT_PROFIT_LOCK_BREACH", 1.0, "HIGH", "PROFIT_PROTECTION", {"hwm_pnl_usd": round(pos.hwm_pnl_usd, 8), "current_pnl_usd": round(current_pnl_usd, 8), "giveback_pct": round(giveback_pct, 8)}, [])
            if current_pnl_usd < pos.profit_lock_level_usd:
                return ExitDecision("EXIT_BELOW_PROFIT_LOCK", 1.0, "HIGH", "PROFIT_PROTECTION", {"lock_level_usd": round(pos.profit_lock_level_usd, 8), "current_pnl_usd": round(current_pnl_usd, 8)}, [])
            if giveback > pos.risk_heat_usd * HWM_GIVEBACK_EXIT_FRACTION_OF_RISK_HEAT:
                return ExitDecision("WARNING_HWM_GIVEBACK_ELEVATED", 0.0, "WARNING", "PROFIT_PROTECTION", {"giveback_usd": round(giveback, 8)}, ["WARNING_HWM_GIVEBACK_ELEVATED"])

        return hold("PROFIT_PROTECTION")


class MarketSignalExitEngine:
    def __init__(self, direction: str):
        self.direction = direction
        self.taker_weakness_streak = 0
        self.depth_bearish_streak = 0

    def update(self, taker_buy_ratio: float, depth50_imbalance: float, book_imbalance: float, current_pnl_usd: float, risk_heat_usd: float) -> ExitDecision:
        warnings = []
        if self.direction == "LONG":
            self.taker_weakness_streak = self.taker_weakness_streak + 1 if taker_buy_ratio <= TAKER_WEAKNESS_THRESHOLD else 0
            self.depth_bearish_streak = self.depth_bearish_streak + 1 if depth50_imbalance <= DEPTH50_BEARISH_THRESHOLD else 0
            sellers_dominant = book_imbalance < BOOK_SELLERS_DOMINANT_THRESHOLD
            all_bearish = self.taker_weakness_streak >= 1 and self.depth_bearish_streak >= 1 and sellers_dominant

            if all_bearish:
                if current_pnl_usd > 0:
                    return ExitDecision("EXIT_MARKET_SIGNAL_PROTECT_PROFIT", 1.0, "MEDIUM", "MARKET_SIGNAL", {"taker_buy_ratio": taker_buy_ratio, "depth50_imbalance": depth50_imbalance, "book_imbalance": book_imbalance}, [])
                if current_pnl_usd < -MARKET_SIGNAL_CUT_LOSS_RISK_FRACTION * abs(risk_heat_usd):
                    return ExitDecision("EXIT_MARKET_SIGNAL_CUT_LOSS", 1.0, "MEDIUM", "MARKET_SIGNAL", {"current_pnl_usd": current_pnl_usd}, [])

            if self.taker_weakness_streak >= 5:
                return ExitDecision("EXIT_TAKER_WEAKNESS_PERSISTENT", 1.0, "MEDIUM", "MARKET_SIGNAL", {"taker_weakness_streak": self.taker_weakness_streak}, [])
            if self.taker_weakness_streak >= 3 or self.depth_bearish_streak >= 2:
                warnings.append("WARNING_MARKET_DETERIORATING")

        return hold("MARKET_SIGNAL", warnings=warnings)


class TimeAndMomentumExitEngine:
    def __init__(self, edge_type: str, atr15_pct: float):
        self.edge_type = edge_type
        self.atr15_pct = max(atr15_pct, 0.000001)
        self.negative_streak = 0
        self.max_age_seconds = MAX_AGE_SECONDS_BY_EDGE.get(edge_type, 3600)

    def update(self, current_pnl_usd: float, entry_price: float, current_price: float, direction: str, elapsed_seconds: int) -> ExitDecision:
        self.negative_streak = self.negative_streak + 1 if current_pnl_usd < 0 else 0

        if elapsed_seconds > self.max_age_seconds:
            if current_pnl_usd > 0:
                return ExitDecision("EXIT_MAX_AGE_TAKE_PROFIT", 1.0, "LOW", "TIME_MOMENTUM", {"elapsed_seconds": elapsed_seconds}, [])
            return ExitDecision("EXIT_MAX_AGE_CUT_LOSS", 1.0, "LOW", "TIME_MOMENTUM", {"elapsed_seconds": elapsed_seconds}, [])

        if elapsed_seconds > MOMENTUM_CHECK_AFTER_SECONDS and entry_price > 0 and current_price > 0:
            move_pct = abs(current_price - entry_price) / entry_price * 100.0
            move_atr = move_pct / self.atr15_pct
            if move_atr < MIN_PROGRESS_ATR:
                return ExitDecision("EXIT_MOMENTUM_FAILURE_NO_PROGRESS", 1.0, "LOW", "TIME_MOMENTUM", {"move_atr": round(move_atr, 8)}, [])

        if self.negative_streak >= NEGATIVE_STREAK_EXIT_CYCLES:
            return ExitDecision("EXIT_NEGATIVE_STREAK_PERSISTENT", 1.0, "LOW", "TIME_MOMENTUM", {"negative_streak": self.negative_streak}, [])

        return hold("TIME_MOMENTUM")


class CalibratedExitIntelligenceOrchestrator:
    def __init__(self, position: PositionState):
        self.position = position
        self.structural = StructuralExitEngine(position)
        self.profit = ProfitProtectionEngine()
        self.market = MarketSignalExitEngine(position.direction)
        self.time_momentum = TimeAndMomentumExitEngine(position.edge_type, position.atr15_at_entry_pct)
        self.circuit = CalibratedPortfolioCircuitBreaker()

    def evaluate(self, row: dict, elapsed_seconds: int) -> ExitDecision:
        price = _f(row.get("public_price"))
        current_atr = _f(row.get("true_natr15_percent"), self.position.atr15_at_entry_pct)
        current_pnl = pnl_usd(self.position.direction, self.position.entry_price, price, self.position.allocation_usd) * self.position.remaining_fraction

        if price > self.position.hwm_price:
            self.position.hwm_price = price
        if current_pnl > self.position.hwm_pnl_usd:
            self.position.hwm_pnl_usd = current_pnl
        if current_pnl < self.position.lwm_pnl_usd:
            self.position.lwm_pnl_usd = current_pnl

        warnings = []

        circuit_dec = self.circuit.update(current_pnl)
        if circuit_dec.action != "HOLD":
            return circuit_dec
        warnings.extend(circuit_dec.warnings)

        structural_dec = self.structural.update(self.position, price, current_atr)
        if structural_dec.action != "HOLD":
            structural_dec.warnings = warnings + structural_dec.warnings
            return structural_dec

        profit_dec = self.profit.update(self.position, current_pnl)
        if profit_dec.action.startswith("EXIT") or profit_dec.action == "ARM_PROFIT_LOCK":
            profit_dec.warnings = warnings + profit_dec.warnings
            return profit_dec
        warnings.extend(profit_dec.warnings)

        market_dec = self.market.update(
            taker_buy_ratio=_f(row.get("taker_buy_ratio_5m_time_window")),
            depth50_imbalance=_f(row.get("depth50_imbalance")),
            book_imbalance=_f(row.get("depth20_imbalance")),
            current_pnl_usd=current_pnl,
            risk_heat_usd=self.position.risk_heat_usd,
        )
        if market_dec.action.startswith("EXIT"):
            market_dec.warnings = warnings + market_dec.warnings
            return market_dec
        warnings.extend(market_dec.warnings)

        tm_dec = self.time_momentum.update(current_pnl, self.position.entry_price, price, self.position.direction, elapsed_seconds)
        if tm_dec.action.startswith("EXIT"):
            tm_dec.warnings = warnings + tm_dec.warnings
            return tm_dec

        return hold("ORCHESTRATOR", warnings=warnings)


def init_position_from_observation(obs: dict, rows: List[dict]) -> PositionState:
    first = rows[0] if rows else {}
    entry_price = _f(obs.get("entry_reference_price"), _f(first.get("paper_entry_reference_price"), _f(first.get("public_price"))))
    atr = _f(first.get("true_natr15_percent"), _f(obs.get("latest_true_natr15_percent"), 0.60))
    return PositionState(
        observation_id=f"R60_13_R1_{obs.get('symbol', 'BTCUSDT')}_{utc_now()}",
        symbol=obs.get("symbol", "BTCUSDT"),
        edge_type=obs.get("edge_type", "TREND_BULL_LONG"),
        direction=obs.get("direction", "LONG"),
        state="OPEN",
        entry_price=entry_price,
        allocation_usd=_f(obs.get("allocation_usd"), 29.4),
        risk_heat_usd=_f(obs.get("risk_heat_usd"), 0.3264),
        atr15_at_entry_pct=atr,
        hwm_price=entry_price,
        hwm_pnl_usd=0.0,
        lwm_pnl_usd=0.0,
    )


def apply_decision(position: PositionState, decision: ExitDecision, row: dict) -> Dict[str, object]:
    price = _f(row.get("public_price"))
    current_pnl_full = pnl_usd(position.direction, position.entry_price, price, position.allocation_usd)
    realized_now = 0.0
    paper_closed = False
    paper_partial = False

    if decision.action == "EXIT_TP1_PARTIAL_REVIEW" and not position.partial_tp1_reviewed:
        paper_partial = True
        position.partial_tp1_reviewed = True
        position.state = "PARTIAL_TP1_REVIEWED"
        close_fraction = min(decision.fraction, position.remaining_fraction)
        realized_now = round(current_pnl_full * close_fraction, 8)
        position.realized_paper_pnl_usd += realized_now
        position.remaining_fraction = round(position.remaining_fraction - close_fraction, 8)

    elif decision.action.startswith("EXIT") or decision.action.startswith("CIRCUIT_BREAK"):
        paper_closed = True
        close_fraction = position.remaining_fraction
        realized_now = round(current_pnl_full * close_fraction, 8)
        position.realized_paper_pnl_usd += realized_now
        position.remaining_fraction = 0.0
        position.state = "CLOSED_PAPER_OBSERVATION"
        position.closed_cycle_index = int(row.get("cycle_index", 0) or 0)
        position.close_reason = decision.action
        position.close_price = price
        position.close_timestamp_utc = row.get("cycle_timestamp_utc") or utc_now()

    elif decision.action == "ARM_PROFIT_LOCK":
        position.state = "PROFIT_LOCK_ARMED"

    return {
        "paper_partial_reviewed": paper_partial,
        "paper_observation_closed": paper_closed,
        "realized_now_usd": round(realized_now, 8),
        "remaining_fraction_after_decision": position.remaining_fraction,
        "position_state_after_decision": position.state,
    }


def replay_exit_engine(obs: dict, rows: List[dict]) -> Tuple[PositionState, List[Dict[str, object]], List[Dict[str, object]]]:
    position = init_position_from_observation(obs, rows)
    orchestrator = CalibratedExitIntelligenceOrchestrator(position)
    ledger: List[Dict[str, object]] = []
    closed_rows: List[Dict[str, object]] = []

    for row in rows:
        if position.state == "CLOSED_PAPER_OBSERVATION":
            break
        cycle_index = int(row.get("cycle_index", 0) or 0)
        elapsed_seconds = max(0, (cycle_index - 1) * DEFAULT_CYCLE_SECONDS)
        price = _f(row.get("public_price"))
        current_pnl = pnl_usd(position.direction, position.entry_price, price, position.allocation_usd) * position.remaining_fraction
        decision = orchestrator.evaluate(row, elapsed_seconds)
        applied = apply_decision(position, decision, row)

        ledger_row = {
            "cycle_index": cycle_index,
            "cycle_timestamp_utc": row.get("cycle_timestamp_utc"),
            "symbol": position.symbol,
            "edge_type": position.edge_type,
            "direction": position.direction,
            "public_price": price,
            "entry_price": position.entry_price,
            "allocation_usd": position.allocation_usd,
            "risk_heat_usd": position.risk_heat_usd,
            "unrealized_pnl_usd_before_decision": round(current_pnl, 8),
            "hwm_pnl_usd": round(position.hwm_pnl_usd, 8),
            "lwm_pnl_usd": round(position.lwm_pnl_usd, 8),
            "position_state_before_write": position.state,
            "exit_action": decision.action,
            "exit_fraction": decision.fraction,
            "exit_priority": decision.priority,
            "exit_layer": decision.layer,
            "exit_detail": json.dumps(decision.detail, sort_keys=True),
            "exit_warnings": "|".join(decision.warnings),
            **applied,
            "paper_order_request_created": False,
            "real_order_submitted": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
        }
        ledger.append(ledger_row)

        if applied["paper_observation_closed"]:
            closed_rows.append({
                "observation_id": position.observation_id,
                "symbol": position.symbol,
                "edge_type": position.edge_type,
                "direction": position.direction,
                "entry_price": position.entry_price,
                "close_price": position.close_price,
                "entry_cycle_index": position.opened_cycle_index,
                "close_cycle_index": position.closed_cycle_index,
                "close_timestamp_utc": position.close_timestamp_utc,
                "close_reason": position.close_reason,
                "allocation_usd": position.allocation_usd,
                "risk_heat_usd": position.risk_heat_usd,
                "realized_paper_pnl_usd": round(position.realized_paper_pnl_usd, 8),
                "hwm_pnl_usd": round(position.hwm_pnl_usd, 8),
                "lwm_pnl_usd": round(position.lwm_pnl_usd, 8),
                "paper_observation_closed": True,
                "paper_position_created": False,
                "paper_order_request_created": False,
                "real_order_submitted": False,
            })

    return position, ledger, closed_rows


def build_exit_engine_r1() -> Dict[str, object]:
    obs = _read_json(R60_11_OBSERVATION_PATH)
    review = _read_json(R60_12_REVIEW_PATH)
    r60_13 = _read_json(R60_13_SOURCE_PATH)
    rows = load_cycle_rows(obs)

    blockers: List[str] = []
    if not obs:
        blockers.append("SOURCE_R60_11_OBSERVATION_MISSING")
    if not obs.get("r60_11_passed"):
        blockers.append("SOURCE_R60_11_NOT_PASSED")
    if not review:
        blockers.append("SOURCE_R60_12_EXIT_REVIEW_MISSING")
    if not review.get("r60_12_passed"):
        blockers.append("SOURCE_R60_12_NOT_PASSED")
    if not r60_13:
        blockers.append("SOURCE_R60_13_MISSING")
    if not r60_13.get("r60_13_passed"):
        blockers.append("SOURCE_R60_13_NOT_PASSED")
    if not rows:
        blockers.append("SOURCE_R60_11_CYCLE_ROWS_MISSING")
    if obs and obs.get("paper_order_request_created") is not False:
        blockers.append("SOURCE_R60_11_CREATED_ORDER_REQUEST_UNEXPECTED")
    if obs and obs.get("real_order_submitted") is not False:
        blockers.append("SOURCE_R60_11_SUBMITTED_REAL_ORDER_UNEXPECTED")

    if blockers:
        position = init_position_from_observation(obs or {}, rows or [])
        ledger = []
        closed_rows = []
    else:
        position, ledger, closed_rows = replay_exit_engine(obs, rows)

    close = closed_rows[0] if closed_rows else {}
    original_final = _f(obs.get("final_unrealized_pnl_usd")) if obs else 0.0
    r60_13_close_reason = r60_13.get("first_close_reason") if r60_13 else None
    r60_13_close_cycle = r60_13.get("first_close_cycle_index") if r60_13 else None
    realized = _f(close.get("realized_paper_pnl_usd"), 0.0)
    improvement_vs_r60_11 = round(realized - original_final, 8) if close else 0.0
    circuit_suppressed_count = sum(1 for row in ledger if "CIRCUIT_BREAK_SUPPRESSED_SMALL_PROFIT_HWM" in str(row.get("exit_warnings", "")))
    circuit_close_count = sum(1 for row in ledger if str(row.get("exit_action", "")).startswith("CIRCUIT_BREAK"))

    regression_fixed = (
        len(blockers) == 0 and
        r60_13_close_reason == "CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK" and
        r60_13_close_cycle == 3 and
        (not close or close.get("close_reason") != "CIRCUIT_BREAK_SESSION_PROFIT_GIVEBACK" or close.get("close_cycle_index") != 3) and
        circuit_suppressed_count >= 1
    )

    engine_passed = len(blockers) == 0 and bool(ledger) and regression_fixed

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "exit_engine_status": "CIRCUIT_BREAKER_MIN_PROFIT_THRESHOLD_EXIT_PRIORITY_CALIBRATION_COMPLETED" if engine_passed else "CIRCUIT_BREAKER_MIN_PROFIT_THRESHOLD_EXIT_PRIORITY_CALIBRATION_HELD",
        "exit_engine_decision": "R60_13_R1_READY_FOR_R60_14_1H_RERUN_WITH_CALIBRATED_EXIT_ENGINE_NO_ORDERS" if engine_passed else "R60_13_R1_HELD_FOR_REPAIR",
        "source_r60_11_observation_loaded": bool(obs),
        "source_r60_11_passed": bool(obs.get("r60_11_passed")),
        "source_r60_12_review_loaded": bool(review),
        "source_r60_12_passed": bool(review.get("r60_12_passed")),
        "source_r60_13_loaded": bool(r60_13),
        "source_r60_13_passed": bool(r60_13.get("r60_13_passed")),
        "source_r60_13_first_close_reason": r60_13_close_reason,
        "source_r60_13_first_close_cycle_index": r60_13_close_cycle,
        "cycle_count_loaded": len(rows),
        "exit_decision_count": len(ledger),
        "closed_observation_count": len(closed_rows),
        "position_state": asdict(position),
        "exit_decision_ledger": ledger,
        "closed_observations": closed_rows,
        "account_size_usd": ACCOUNT_SIZE_USD,
        "circuit_break_min_protect_fraction": CIRCUIT_BREAK_MIN_PROTECT_FRACTION,
        "circuit_break_min_protect_usd": CIRCUIT_BREAK_MIN_PROTECT_USD,
        "circuit_break_small_profit_suppressed_count": circuit_suppressed_count,
        "circuit_break_close_count": circuit_close_count,
        "regression_fixed_circuit_break_cycle3": regression_fixed,
        "original_r60_11_final_unrealized_pnl_usd": original_final,
        "realized_paper_pnl_usd_after_exit_engine": realized if close else None,
        "improvement_vs_r60_11_final_pnl_usd": improvement_vs_r60_11 if close else None,
        "first_close_reason": close.get("close_reason"),
        "first_close_cycle_index": close.get("close_cycle_index"),
        "first_close_price": close.get("close_price"),
        "paper_observation_close_only": True,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "runtime_logic_changed": False,
        "actual_runtime_executed": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "legacy_dashboard_update_ready": True,
        "next_step_allowed": "r60.14_1H_RERUN_WITH_CALIBRATED_EXIT_ENGINE_PAPER_CLOSE_ONLY_NO_ORDERS",
        "blocker_summary": blockers,
        "r60_13_r1_passed": engine_passed,
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(EXIT_ENGINE_JSON_PATH, payload)
    _write_json(POSITION_STATE_JSON_PATH, payload.get("position_state", {}))
    _write_json(DASHBOARD_STATUS_PATH, {
        "version": VERSION,
        "mode": "R60_EXIT_ENGINE_V1_R1_CALIBRATED_CIRCUIT_BREAKER",
        "exit_engine_status": payload.get("exit_engine_status"),
        "exit_engine_decision": payload.get("exit_engine_decision"),
        "symbol": (payload.get("position_state") or {}).get("symbol"),
        "position_state": (payload.get("position_state") or {}).get("state"),
        "closed_observation_count": payload.get("closed_observation_count"),
        "first_close_reason": payload.get("first_close_reason"),
        "first_close_cycle_index": payload.get("first_close_cycle_index"),
        "source_r60_13_first_close_reason": payload.get("source_r60_13_first_close_reason"),
        "source_r60_13_first_close_cycle_index": payload.get("source_r60_13_first_close_cycle_index"),
        "circuit_break_min_protect_usd": payload.get("circuit_break_min_protect_usd"),
        "circuit_break_small_profit_suppressed_count": payload.get("circuit_break_small_profit_suppressed_count"),
        "regression_fixed_circuit_break_cycle3": payload.get("regression_fixed_circuit_break_cycle3"),
        "realized_paper_pnl_usd_after_exit_engine": payload.get("realized_paper_pnl_usd_after_exit_engine"),
        "original_r60_11_final_unrealized_pnl_usd": payload.get("original_r60_11_final_unrealized_pnl_usd"),
        "improvement_vs_r60_11_final_pnl_usd": payload.get("improvement_vs_r60_11_final_pnl_usd"),
        "paper_observation_close_only": True,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "r60_13_r1_passed": payload.get("r60_13_r1_passed"),
        "blocker_summary": payload.get("blocker_summary", []),
    })
    if payload.get("legacy_dashboard_update_ready"):
        _write_json(LEGACY_DASHBOARD_PATH, {
            "version": VERSION,
            "dashboard_family": "legacy_r58_1_compatible",
            "latest_runtime_status_source": "r60.13-r1",
            "mode": "R60_EXIT_ENGINE_V1_R1_CALIBRATED_PAPER_CLOSE_ONLY",
            "closed_observation_count": payload.get("closed_observation_count"),
            "open_observation_count": 0 if payload.get("closed_observation_count") else 1,
            "first_close_reason": payload.get("first_close_reason"),
            "first_close_cycle_index": payload.get("first_close_cycle_index"),
            "circuit_break_min_protect_usd": payload.get("circuit_break_min_protect_usd"),
            "circuit_break_small_profit_suppressed_count": payload.get("circuit_break_small_profit_suppressed_count"),
            "regression_fixed_circuit_break_cycle3": payload.get("regression_fixed_circuit_break_cycle3"),
            "realized_paper_pnl_usd_after_exit_engine": payload.get("realized_paper_pnl_usd_after_exit_engine"),
            "paper_observation_close_only": True,
            "paper_order_request_created": False,
            "real_order_submitted": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "live_trading": False,
            "approval_ready": False,
            "budget_expansion_allowed_now": False,
            "r60_13_r1_passed": payload.get("r60_13_r1_passed"),
            "blocker_summary": payload.get("blocker_summary", []),
        })

    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.13-r1 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "CALIBRATED_EXIT_ENGINE_R1_REVIEW_ONLY",
        "exit_engine_path": str(EXIT_ENGINE_JSON_PATH),
        "position_state_path": str(POSITION_STATE_JSON_PATH),
        "exit_decision_ledger_csv_path": str(EXIT_DECISION_LEDGER_CSV_PATH),
        "closed_observations_csv_path": str(CLOSED_OBSERVATIONS_CSV_PATH),
        "dashboard_status_path": str(DASHBOARD_STATUS_PATH),
        "legacy_dashboard_path": str(LEGACY_DASHBOARD_PATH),
        "next_implementation_step": payload.get("next_step_allowed"),
        "r60_13_r1_passed": payload.get("r60_13_r1_passed"),
        "circuit_break_min_protect_usd": payload.get("circuit_break_min_protect_usd"),
        **governance_locks(),
    })

    ledger_fields = [
        "cycle_index", "cycle_timestamp_utc", "symbol", "edge_type", "direction", "public_price",
        "entry_price", "allocation_usd", "risk_heat_usd", "unrealized_pnl_usd_before_decision",
        "hwm_pnl_usd", "lwm_pnl_usd", "position_state_before_write", "exit_action",
        "exit_fraction", "exit_priority", "exit_layer", "exit_detail", "exit_warnings",
        "paper_partial_reviewed", "paper_observation_closed", "realized_now_usd",
        "remaining_fraction_after_decision", "position_state_after_decision",
        "paper_order_request_created", "real_order_submitted", "private_endpoint_used",
        "signed_request_used", "order_endpoint_used",
    ]
    with EXIT_DECISION_LEDGER_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=ledger_fields)
        writer.writeheader()
        for row in payload.get("exit_decision_ledger", []):
            writer.writerow({k: row.get(k) for k in ledger_fields})

    closed_fields = [
        "observation_id", "symbol", "edge_type", "direction", "entry_price", "close_price",
        "entry_cycle_index", "close_cycle_index", "close_timestamp_utc", "close_reason",
        "allocation_usd", "risk_heat_usd", "realized_paper_pnl_usd", "hwm_pnl_usd",
        "lwm_pnl_usd", "paper_observation_closed", "paper_position_created",
        "paper_order_request_created", "real_order_submitted",
    ]
    with CLOSED_OBSERVATIONS_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=closed_fields)
        writer.writeheader()
        for row in payload.get("closed_observations", []):
            writer.writerow({k: row.get(k) for k in closed_fields})


def run_exit_engine_r1(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_exit_engine_r1()
    write_outputs(payload)
    if progress:
        print(f"r60.13-r1 status={payload['exit_engine_status']}")
        print(f"r60.13-r1 source_close={payload['source_r60_13_first_close_reason']}@{payload['source_r60_13_first_close_cycle_index']} new_close={payload['first_close_reason']}@{payload['first_close_cycle_index']}")
        print(f"r60.13-r1 suppressed_small_profit_circuit_breaks={payload['circuit_break_small_profit_suppressed_count']} min_protect={payload['circuit_break_min_protect_usd']}")
        print(f"r60.13-r1 realized_pnl={payload['realized_paper_pnl_usd_after_exit_engine']} improvement={payload['improvement_vs_r60_11_final_pnl_usd']}")
        print(f"r60.13-r1 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_exit_engine_r1(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "exit_engine_status",
        "exit_engine_decision",
        "version",
        "source_r60_11_observation_loaded",
        "source_r60_11_passed",
        "source_r60_12_review_loaded",
        "source_r60_12_passed",
        "source_r60_13_loaded",
        "source_r60_13_passed",
        "source_r60_13_first_close_reason",
        "source_r60_13_first_close_cycle_index",
        "cycle_count_loaded",
        "exit_decision_count",
        "closed_observation_count",
        "account_size_usd",
        "circuit_break_min_protect_fraction",
        "circuit_break_min_protect_usd",
        "circuit_break_small_profit_suppressed_count",
        "circuit_break_close_count",
        "regression_fixed_circuit_break_cycle3",
        "original_r60_11_final_unrealized_pnl_usd",
        "realized_paper_pnl_usd_after_exit_engine",
        "improvement_vs_r60_11_final_pnl_usd",
        "first_close_reason",
        "first_close_cycle_index",
        "first_close_price",
        "paper_observation_close_only",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_submitted",
        "runtime_logic_changed",
        "actual_runtime_executed",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "network_used",
        "r60_13_r1_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_13_r1_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
