"""r48.3 No-Trade Intelligence Core.

This module is intentionally a decision-filter layer only. It consumes
RegimeSnapshot-like and DriftSnapshot-like objects, plus optional edge,
portfolio, drawdown, and session context. It does not create entries,
orders, model predictions, or sizing decisions. It returns a documented
NoTradeDecision with layer-level pass/block/reduce results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from statistics import mean
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.48-r48.3"
STEP_NAME = "No-Trade Intelligence Core"

# Layer 1: Regime-Based Gate
REGIME_TRADE_PERMISSION: Dict[str, Tuple[bool, float, str]] = {
    "TREND_BULL": (True, 1.00, "full edge environment"),
    "TREND_BEAR": (True, 1.00, "full edge environment"),
    "RANGE": (True, 0.80, "mean-reversion edge present"),
    "BREAKOUT_IMMINENT": (False, 0.00, "direction unclear - wait for break"),
    "UNCLEAR": (False, 0.00, "timeframe conflict - no consensus"),
    "CHAOS": (False, 0.00, "risk undefined - capital protection"),
    "LOW_LIQUIDITY": (False, 0.00, "slippage risk too high"),
    "UNKNOWN": (False, 0.00, "classifier not ready"),
}

MIN_REGIME_CONFIDENCE: Dict[str, float] = {
    "TREND_BULL": 0.50,
    "TREND_BEAR": 0.50,
    "RANGE": 0.55,
}

# Layer 2: Drift-Aware Gate
DRIFT_TRADE_ACTION: Dict[str, Dict[str, Any]] = {
    "NONE": {"allowed": True, "size_mult": 1.00},
    "MILD": {"allowed": True, "size_mult": 0.50, "warning": "MILD_DRIFT_HALF_SIZE"},
    "SEVERE": {"allowed": False, "size_mult": 0.00, "reason": "SEVERE_DRIFT_MODEL_INVALID"},
}

FEATURE_DRIFT_RESPONSE: Dict[str, Dict[str, str]] = {
    "log_returns": {"MILD": "reduce_size_0.5", "SEVERE": "halt"},
    "volume_zscore": {"MILD": "reduce_size_0.7", "SEVERE": "reduce_size_0.3"},
    "atr_normalized": {"MILD": "widen_sl_only", "SEVERE": "halt"},
}

# Layer 3: MTF Alignment Gate
MTF_ALIGNMENT_RULES: Dict[str, float] = {
    "min_alignment_for_full_size": 0.67,
    "min_alignment_for_reduced_size": 0.33,
    "min_alignment_to_trade": 0.33,
}

# Layer 4: Statistical Edge Gate
EDGE_GATES: Dict[str, float] = {
    "min_kelly": 0.00,
    "min_ev_r": 0.02,
    "min_win_rate": 0.48,
    "min_profit_factor": 1.05,
}

# Layer 5: Session & Liquidity Timing Gate
SESSION_MULTIPLIERS: Dict[str, Dict[str, Any]] = {
    "LONDON_OPEN": {"hours": (8, 10), "mult": 1.20, "note": "highest institutional flow"},
    "LONDON_NY": {"hours": (13, 16), "mult": 1.15, "note": "highest overlap liquidity"},
    "ASIA_STANDARD": {"hours": (1, 7), "mult": 0.85, "note": "lower liquidity"},
    "DEAD_ZONE": {"hours": (20, 24), "mult": 0.50, "note": "weekend-like liquidity"},
}
NEWS_BLACKOUT_MINUTES = 30

SYMBOL_PEAK_HOURS: Dict[str, List[int]] = {
    "BTCUSDT": [8, 9, 13, 14, 15],
    "ETHUSDT": [8, 9, 13, 14, 15],
    "BNBUSDT": [8, 9, 10, 13, 14],
    "XRPUSDT": [8, 9, 14, 15],
    "DOGEUSDT": [14, 15, 16],
}

# Layer 6: Portfolio-Level Gate
PORTFOLIO_RULES: Dict[str, float] = {
    "max_portfolio_risk_pct": 5.0,
    "max_single_symbol_risk_pct": 2.0,
    "max_same_regime_risk_pct": 3.0,
    "max_concurrent_positions": 4,
}

# Layer 7: Drawdown-Adaptive Gate
DRAWDOWN_RULES: Dict[float, Dict[str, Any]] = {
    0.02: {"mult": 1.00, "action": "NORMAL"},
    0.05: {"mult": 0.75, "action": "REDUCED_SIZE", "note": "2% drawdown warning"},
    0.10: {"mult": 0.50, "action": "HALF_SIZE", "note": "5% drawdown caution"},
    0.15: {"mult": 0.25, "action": "QUARTER_SIZE", "note": "10% drawdown serious"},
    0.20: {"mult": 0.00, "action": "TRADING_HALT", "note": "15% drawdown - stop"},
}

CONSECUTIVE_LOSS_RULES: Dict[int, Dict[str, Any]] = {
    3: {"mult": 0.75, "action": "MILD_CAUTION"},
    5: {"mult": 0.50, "action": "MODERATE_CAUTION"},
    7: {"mult": 0.00, "action": "HALT_REVIEW_REQUIRED"},
}


class NoTradeReason(str, Enum):
    # Regime-based
    CHAOS_REGIME = "CHAOS_REGIME"
    LOW_LIQUIDITY_REGIME = "LOW_LIQUIDITY_REGIME"
    BREAKOUT_IMMINENT_WAIT = "BREAKOUT_IMMINENT_WAIT"
    UNCLEAR_REGIME_CONFLICT = "UNCLEAR_REGIME_CONFLICT"
    LOW_REGIME_CONFIDENCE = "LOW_REGIME_CONFIDENCE"

    # Drift-based
    SEVERE_DRIFT_MODEL_INVALID = "SEVERE_DRIFT_MODEL_INVALID"
    MILD_DRIFT_HALF_SIZE = "MILD_DRIFT_HALF_SIZE"

    # MTF-based
    WEAK_MTF_ALIGNMENT = "WEAK_MTF_ALIGNMENT"
    DIRECTION_AGAINST_4H = "DIRECTION_AGAINST_4H"

    # Edge-based
    KELLY_NON_POSITIVE = "KELLY_NON_POSITIVE"
    EV_BELOW_BREAKEVEN = "EV_BELOW_BREAKEVEN"
    WIN_RATE_BELOW_GATE = "WIN_RATE_BELOW_GATE"

    # Portfolio-based
    PORTFOLIO_RISK_LIMIT = "PORTFOLIO_RISK_LIMIT"
    REGIME_CONCENTRATION_LIMIT = "REGIME_CONCENTRATION_LIMIT"
    MAX_CONCURRENT_POSITIONS = "MAX_CONCURRENT_POSITIONS"

    # Drawdown-based
    DRAWDOWN_HALT = "DRAWDOWN_HALT"
    CONSECUTIVE_LOSS_HALT = "CONSECUTIVE_LOSS_HALT"

    # Session-based
    DEAD_ZONE_SESSION = "DEAD_ZONE_SESSION"
    NEWS_BLACKOUT = "NEWS_BLACKOUT"

    # System-based
    REFERENCE_NOT_BUILT = "REFERENCE_NOT_BUILT"
    INSUFFICIENT_BARS = "INSUFFICIENT_BARS"
    CLASSIFIER_NOT_READY = "CLASSIFIER_NOT_READY"


@dataclass(frozen=True)
class EdgeAssessment:
    kelly_fraction: float
    expected_value_r: float
    win_rate_ema: float
    profit_factor: float
    regime_win_rate: float = 0.0


@dataclass(frozen=True)
class Position:
    symbol: str
    risk_usd: float
    regime_at_entry: str


@dataclass(frozen=True)
class NoTradeCheck:
    status: str  # PASS / BLOCK / REDUCE
    layer: str
    reason: Optional[NoTradeReason] = None
    message: str = ""
    size_multiplier: float = 1.0


@dataclass(frozen=True)
class NoTradeDecision:
    trade_allowed: bool
    size_multiplier: float
    primary_reason: Optional[NoTradeReason]
    all_reasons: Tuple[str, ...]
    blocking_layer: str
    regime_gate: str
    drift_gate: str
    mtf_gate: str
    edge_gate: str
    portfolio_gate: str
    drawdown_gate: str
    session_gate: str
    evaluation_timestamp: int
    symbol: str
    proposed_direction: str
    current_regime: str
    current_confidence: float
    no_trade_streak: int
    gate_pass_count: int
    gate_total_count: int


@dataclass
class NoTradeAnalytics:
    reason_counts: Dict[str, int] = field(default_factory=dict)
    layer_block_counts: Dict[str, int] = field(default_factory=dict)
    counterfactual_pnl: List[float] = field(default_factory=list)
    total_evaluations: int = 0
    no_trade_count: int = 0

    def update(self, decision: NoTradeDecision, outcome: Optional[float] = None) -> None:
        self.total_evaluations += 1
        if not decision.trade_allowed:
            self.no_trade_count += 1
        reason_key = decision.primary_reason.value if decision.primary_reason else "TRADE_ALLOWED"
        self.reason_counts[reason_key] = self.reason_counts.get(reason_key, 0) + 1
        layer_key = decision.blocking_layer or "none"
        self.layer_block_counts[layer_key] = self.layer_block_counts.get(layer_key, 0) + 1
        if outcome is not None:
            self.counterfactual_pnl.append(float(outcome))

    def get_insights(self) -> Dict[str, Any]:
        top_reason = max(self.reason_counts, key=self.reason_counts.get) if self.reason_counts else None
        top_layer = max(self.layer_block_counts, key=self.layer_block_counts.get) if self.layer_block_counts else None
        return {
            "top_no_trade_reason": top_reason,
            "top_blocking_layer": top_layer,
            "no_trade_rate": self.no_trade_count / max(1, self.total_evaluations),
            "regime_gate_block_rate": self.layer_block_counts.get("regime", 0) / max(1, self.total_evaluations),
            "counterfactual_avg_pnl": mean(self.counterfactual_pnl) if self.counterfactual_pnl else 0.0,
            "total_evaluations": self.total_evaluations,
            "no_trade_count": self.no_trade_count,
        }


def _value(obj: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(obj, dict) and name in obj:
            return obj[name]
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


def _as_state_name(value: Any) -> str:
    if value is None:
        return "UNKNOWN"
    if hasattr(value, "value"):
        return str(value.value)
    return str(value)


def _as_reason(reason: Optional[NoTradeReason]) -> Optional[NoTradeReason]:
    return reason


def _reason_for_regime(state: str) -> NoTradeReason:
    mapping = {
        "CHAOS": NoTradeReason.CHAOS_REGIME,
        "LOW_LIQUIDITY": NoTradeReason.LOW_LIQUIDITY_REGIME,
        "BREAKOUT_IMMINENT": NoTradeReason.BREAKOUT_IMMINENT_WAIT,
        "UNCLEAR": NoTradeReason.UNCLEAR_REGIME_CONFLICT,
        "UNKNOWN": NoTradeReason.CLASSIFIER_NOT_READY,
    }
    return mapping.get(state, NoTradeReason.CLASSIFIER_NOT_READY)


def check_regime_gate(regime_snapshot: Any) -> NoTradeCheck:
    state = _as_state_name(_value(regime_snapshot, "state", "current_regime", default="UNKNOWN"))
    confidence = float(_value(regime_snapshot, "confidence", "current_confidence", default=0.0))
    allowed, mult, msg = REGIME_TRADE_PERMISSION.get(state, REGIME_TRADE_PERMISSION["UNKNOWN"])
    if not allowed:
        return NoTradeCheck("BLOCK", "regime", _reason_for_regime(state), msg, 0.0)
    threshold = MIN_REGIME_CONFIDENCE.get(state, 0.50)
    if confidence < threshold:
        return NoTradeCheck(
            "BLOCK",
            "regime",
            NoTradeReason.LOW_REGIME_CONFIDENCE,
            f"LOW_REGIME_CONFIDENCE_{confidence:.2f}",
            0.0,
        )
    return NoTradeCheck("PASS" if mult >= 1.0 else "REDUCE", "regime", None, msg, mult)


def check_drift_gate(drift_snapshot: Any) -> NoTradeCheck:
    if drift_snapshot is None:
        return NoTradeCheck("BLOCK", "drift", NoTradeReason.REFERENCE_NOT_BUILT, "REFERENCE_NOT_BUILT", 0.0)
    reference_available = bool(_value(drift_snapshot, "reference_available", default=True))
    if not reference_available:
        return NoTradeCheck("BLOCK", "drift", NoTradeReason.REFERENCE_NOT_BUILT, "REFERENCE_NOT_BUILT", 0.0)
    severity = _as_state_name(_value(drift_snapshot, "severity", default="UNKNOWN"))
    action = DRIFT_TRADE_ACTION.get(severity, {"allowed": False, "size_mult": 0.0, "reason": "REFERENCE_NOT_BUILT"})
    primary_feature = _value(drift_snapshot, "primary_drifted_feature", default=None)
    if not action.get("allowed", False):
        reason = NoTradeReason.SEVERE_DRIFT_MODEL_INVALID if severity == "SEVERE" else NoTradeReason.REFERENCE_NOT_BUILT
        return NoTradeCheck("BLOCK", "drift", reason, f"{severity}_DRIFT_{primary_feature or 'UNKNOWN'}", 0.0)
    if severity == "MILD":
        feature_response = FEATURE_DRIFT_RESPONSE.get(str(primary_feature), {}).get("MILD", "reduce_size_0.5")
        if feature_response == "reduce_size_0.7":
            mult = 0.70
        elif feature_response == "widen_sl_only":
            mult = 1.00
        else:
            mult = float(action.get("size_mult", 0.50))
        return NoTradeCheck("REDUCE", "drift", NoTradeReason.MILD_DRIFT_HALF_SIZE, "MILD_DRIFT_MONITOR", mult)
    return NoTradeCheck("PASS", "drift", None, "NO_DRIFT", float(action.get("size_mult", 1.0)))


def check_directional_alignment(direction: str, state_4h: str, state_1h: str, state_15m: str) -> Tuple[bool, str]:
    direction = (direction or "UNKNOWN").upper()
    state_4h = _as_state_name(state_4h)
    state_1h = _as_state_name(state_1h)
    if direction == "LONG":
        if state_4h == "TREND_BEAR":
            return False, "LONG_AGAINST_4H_TREND_BEAR"
        if state_1h in ("CHAOS", "UNCLEAR"):
            return False, "LONG_WITH_UNCLEAR_1H"
    if direction == "SHORT":
        if state_4h == "TREND_BULL":
            return False, "SHORT_AGAINST_4H_TREND_BULL"
        if state_1h in ("CHAOS", "UNCLEAR"):
            return False, "SHORT_WITH_UNCLEAR_1H"
    return True, "ALIGNED"


def check_mtf_alignment_gate(regime_snapshot: Any, direction: str) -> NoTradeCheck:
    score = float(_value(regime_snapshot, "mtf_agreement_score", default=0.0))
    if score < MTF_ALIGNMENT_RULES["min_alignment_to_trade"]:
        return NoTradeCheck("BLOCK", "mtf", NoTradeReason.WEAK_MTF_ALIGNMENT, f"WEAK_MTF_ALIGNMENT_{score:.2f}", 0.0)
    state_4h = _as_state_name(_value(regime_snapshot, "state_4h", default="UNKNOWN"))
    state_1h = _as_state_name(_value(regime_snapshot, "state_1h", default="UNKNOWN"))
    state_15m = _as_state_name(_value(regime_snapshot, "state_15m", default="UNKNOWN"))
    aligned, msg = check_directional_alignment(direction, state_4h, state_1h, state_15m)
    if not aligned:
        return NoTradeCheck("BLOCK", "mtf", NoTradeReason.DIRECTION_AGAINST_4H, msg, 0.0)
    if score < MTF_ALIGNMENT_RULES["min_alignment_for_full_size"]:
        return NoTradeCheck("REDUCE", "mtf", None, "MTF_REDUCED_SIZE", 0.75)
    return NoTradeCheck("PASS", "mtf", None, "MTF_ALIGNED", 1.0)


def assess_edge(edge: EdgeAssessment) -> NoTradeCheck:
    if edge.kelly_fraction <= EDGE_GATES["min_kelly"]:
        return NoTradeCheck("BLOCK", "edge", NoTradeReason.KELLY_NON_POSITIVE, f"KELLY_NON_POSITIVE_{edge.kelly_fraction:.4f}", 0.0)
    if edge.expected_value_r < EDGE_GATES["min_ev_r"]:
        return NoTradeCheck("BLOCK", "edge", NoTradeReason.EV_BELOW_BREAKEVEN, f"EV_BELOW_BREAKEVEN_{edge.expected_value_r:.4f}R", 0.0)
    if edge.win_rate_ema < EDGE_GATES["min_win_rate"]:
        return NoTradeCheck("BLOCK", "edge", NoTradeReason.WIN_RATE_BELOW_GATE, f"WIN_RATE_EMA_BELOW_GATE_{edge.win_rate_ema:.3f}", 0.0)
    if edge.profit_factor < EDGE_GATES["min_profit_factor"]:
        return NoTradeCheck("BLOCK", "edge", NoTradeReason.EV_BELOW_BREAKEVEN, f"PROFIT_FACTOR_BELOW_GATE_{edge.profit_factor:.3f}", 0.0)
    return NoTradeCheck("PASS", "edge", None, "EDGE_PRESENT", 1.0)


def get_session_multiplier(symbol: str, utc_hour: int) -> float:
    if 20 <= utc_hour < 24:
        return 0.50
    if 8 <= utc_hour < 10:
        return 1.20
    if 13 <= utc_hour < 16:
        return 1.15
    if 1 <= utc_hour < 7:
        return 0.85
    if utc_hour in SYMBOL_PEAK_HOURS.get(symbol, []):
        return 1.10
    return 1.00


def check_session_gate(symbol: str, utc_hour: int, news_blackout_active: bool = False) -> NoTradeCheck:
    if news_blackout_active:
        return NoTradeCheck("BLOCK", "session", NoTradeReason.NEWS_BLACKOUT, "NEWS_BLACKOUT", 0.0)
    mult = get_session_multiplier(symbol, utc_hour)
    if 20 <= utc_hour < 24:
        return NoTradeCheck("BLOCK", "session", NoTradeReason.DEAD_ZONE_SESSION, "DEAD_ZONE_SESSION", 0.0)
    return NoTradeCheck("PASS" if mult >= 1.0 else "REDUCE", "session", None, "SESSION_OK", mult)


def check_portfolio_limits(
    open_positions: Iterable[Position],
    proposed_symbol: str,
    proposed_risk_usd: float,
    nav_usd: float,
    current_regime: str,
) -> NoTradeCheck:
    positions = list(open_positions or [])
    if len(positions) >= int(PORTFOLIO_RULES["max_concurrent_positions"]):
        return NoTradeCheck("BLOCK", "portfolio", NoTradeReason.MAX_CONCURRENT_POSITIONS, "MAX_CONCURRENT_POSITIONS", 0.0)
    if nav_usd <= 0:
        return NoTradeCheck("BLOCK", "portfolio", NoTradeReason.PORTFOLIO_RISK_LIMIT, "INVALID_NAV", 0.0)
    total_risk = sum(float(p.risk_usd) for p in positions)
    total_risk_pct = (total_risk + proposed_risk_usd) / nav_usd * 100.0
    if total_risk_pct > PORTFOLIO_RULES["max_portfolio_risk_pct"]:
        return NoTradeCheck("BLOCK", "portfolio", NoTradeReason.PORTFOLIO_RISK_LIMIT, f"PORTFOLIO_RISK_LIMIT_{total_risk_pct:.1f}%", 0.0)
    symbol_risk = sum(float(p.risk_usd) for p in positions if p.symbol == proposed_symbol)
    symbol_risk_pct = (symbol_risk + proposed_risk_usd) / nav_usd * 100.0
    if symbol_risk_pct > PORTFOLIO_RULES["max_single_symbol_risk_pct"]:
        return NoTradeCheck("BLOCK", "portfolio", NoTradeReason.PORTFOLIO_RISK_LIMIT, f"SINGLE_SYMBOL_RISK_LIMIT_{symbol_risk_pct:.1f}%", 0.0)
    same_regime_risk = sum(float(p.risk_usd) for p in positions if p.regime_at_entry == current_regime)
    regime_risk_pct = (same_regime_risk + proposed_risk_usd) / nav_usd * 100.0
    if regime_risk_pct > PORTFOLIO_RULES["max_same_regime_risk_pct"]:
        return NoTradeCheck("BLOCK", "portfolio", NoTradeReason.REGIME_CONCENTRATION_LIMIT, f"REGIME_CONCENTRATION_LIMIT_{current_regime}_{regime_risk_pct:.1f}%", 0.0)
    return NoTradeCheck("PASS", "portfolio", None, "PORTFOLIO_OK", 1.0)


def compute_drawdown_scalar(current_equity: float, peak_equity: float, consecutive_losses: int) -> Tuple[float, str]:
    if peak_equity <= 0:
        return 0.0, "DD_INVALID_PEAK_HALT"
    drawdown = max(0.0, (peak_equity - current_equity) / peak_equity)
    dd_mult = 1.0
    for threshold in sorted(DRAWDOWN_RULES.keys(), reverse=True):
        if drawdown >= threshold:
            dd_mult = float(DRAWDOWN_RULES[threshold]["mult"])
            break
    cl_mult = 1.0
    for count in sorted(CONSECUTIVE_LOSS_RULES.keys(), reverse=True):
        if consecutive_losses >= count:
            cl_mult = float(CONSECUTIVE_LOSS_RULES[count]["mult"])
            break
    final_mult = min(dd_mult, cl_mult)
    action = "HALT" if final_mult == 0 else "REDUCED" if final_mult < 1 else "NORMAL"
    return final_mult, f"DD_{drawdown:.1%}_CONSEC_{consecutive_losses}_{action}"


def check_drawdown_gate(current_equity: float, peak_equity: float, consecutive_losses: int) -> NoTradeCheck:
    mult, msg = compute_drawdown_scalar(current_equity, peak_equity, consecutive_losses)
    if mult <= 0.0:
        reason = NoTradeReason.CONSECUTIVE_LOSS_HALT if consecutive_losses >= 7 else NoTradeReason.DRAWDOWN_HALT
        return NoTradeCheck("BLOCK", "drawdown", reason, msg, 0.0)
    return NoTradeCheck("PASS" if mult >= 1.0 else "REDUCE", "drawdown", None, msg, mult)


def evaluate_no_trade_decision(
    *,
    symbol: str,
    proposed_direction: str,
    regime_snapshot: Any,
    drift_snapshot: Any,
    edge_assessment: Optional[EdgeAssessment] = None,
    open_positions: Optional[Iterable[Position]] = None,
    proposed_risk_usd: float = 0.0,
    nav_usd: float = 1000.0,
    current_equity: float = 1000.0,
    peak_equity: float = 1000.0,
    consecutive_losses: int = 0,
    utc_hour: int = 13,
    news_blackout_active: bool = False,
    no_trade_streak: int = 0,
    evaluation_timestamp: Optional[int] = None,
) -> NoTradeDecision:
    current_regime = _as_state_name(_value(regime_snapshot, "state", "current_regime", default="UNKNOWN"))
    current_confidence = float(_value(regime_snapshot, "confidence", "current_confidence", default=0.0))
    checks: List[NoTradeCheck] = []
    size_multiplier = 1.0
    all_reasons: List[str] = []
    statuses: Dict[str, str] = {
        "regime": "NOT_EVALUATED",
        "drift": "NOT_EVALUATED",
        "mtf": "NOT_EVALUATED",
        "edge": "NOT_EVALUATED",
        "portfolio": "NOT_EVALUATED",
        "drawdown": "NOT_EVALUATED",
        "session": "NOT_EVALUATED",
    }

    def apply_check(check: NoTradeCheck) -> Optional[NoTradeDecision]:
        nonlocal size_multiplier
        checks.append(check)
        statuses[check.layer] = check.status
        if check.reason is not None:
            all_reasons.append(check.reason.value)
        size_multiplier = min(size_multiplier, max(0.0, float(check.size_multiplier)))
        if check.status == "BLOCK":
            return _build_decision(
                trade_allowed=False,
                size_multiplier=0.0,
                primary_reason=check.reason,
                all_reasons=tuple(all_reasons),
                blocking_layer=check.layer,
                statuses=statuses,
                symbol=symbol,
                proposed_direction=proposed_direction,
                current_regime=current_regime,
                current_confidence=current_confidence,
                no_trade_streak=no_trade_streak + 1,
                gate_pass_count=sum(1 for c in checks if c.status in ("PASS", "REDUCE")),
                gate_total_count=7,
                evaluation_timestamp=evaluation_timestamp,
            )
        return None

    for check in (
        check_regime_gate(regime_snapshot),
        check_drift_gate(drift_snapshot),
        check_mtf_alignment_gate(regime_snapshot, proposed_direction),
    ):
        decision = apply_check(check)
        if decision is not None:
            return decision

    edge_check = assess_edge(edge_assessment) if edge_assessment is not None else NoTradeCheck("PASS", "edge", None, "EDGE_NOT_AVAILABLE_DEFERRED", 1.0)
    decision = apply_check(edge_check)
    if decision is not None:
        return decision

    portfolio_check = check_portfolio_limits(open_positions or [], symbol, proposed_risk_usd, nav_usd, current_regime)
    decision = apply_check(portfolio_check)
    if decision is not None:
        return decision

    drawdown_check = check_drawdown_gate(current_equity, peak_equity, consecutive_losses)
    decision = apply_check(drawdown_check)
    if decision is not None:
        return decision

    session_check = check_session_gate(symbol, utc_hour, news_blackout_active)
    decision = apply_check(session_check)
    if decision is not None:
        return decision

    return _build_decision(
        trade_allowed=True,
        size_multiplier=round(size_multiplier, 6),
        primary_reason=None,
        all_reasons=tuple(all_reasons),
        blocking_layer="none",
        statuses=statuses,
        symbol=symbol,
        proposed_direction=proposed_direction,
        current_regime=current_regime,
        current_confidence=current_confidence,
        no_trade_streak=0,
        gate_pass_count=sum(1 for c in checks if c.status in ("PASS", "REDUCE")),
        gate_total_count=7,
        evaluation_timestamp=evaluation_timestamp,
    )


def _build_decision(
    *,
    trade_allowed: bool,
    size_multiplier: float,
    primary_reason: Optional[NoTradeReason],
    all_reasons: Tuple[str, ...],
    blocking_layer: str,
    statuses: Dict[str, str],
    symbol: str,
    proposed_direction: str,
    current_regime: str,
    current_confidence: float,
    no_trade_streak: int,
    gate_pass_count: int,
    gate_total_count: int,
    evaluation_timestamp: Optional[int],
) -> NoTradeDecision:
    return NoTradeDecision(
        trade_allowed=trade_allowed,
        size_multiplier=size_multiplier,
        primary_reason=_as_reason(primary_reason),
        all_reasons=all_reasons,
        blocking_layer=blocking_layer,
        regime_gate=statuses.get("regime", "NOT_EVALUATED"),
        drift_gate=statuses.get("drift", "NOT_EVALUATED"),
        mtf_gate=statuses.get("mtf", "NOT_EVALUATED"),
        edge_gate=statuses.get("edge", "NOT_EVALUATED"),
        portfolio_gate=statuses.get("portfolio", "NOT_EVALUATED"),
        drawdown_gate=statuses.get("drawdown", "NOT_EVALUATED"),
        session_gate=statuses.get("session", "NOT_EVALUATED"),
        evaluation_timestamp=int(evaluation_timestamp if evaluation_timestamp is not None else time.time()),
        symbol=symbol,
        proposed_direction=proposed_direction,
        current_regime=current_regime,
        current_confidence=float(current_confidence),
        no_trade_streak=int(no_trade_streak),
        gate_pass_count=int(gate_pass_count),
        gate_total_count=int(gate_total_count),
    )


def decision_to_dict(decision: NoTradeDecision) -> Dict[str, Any]:
    return {
        "trade_allowed": decision.trade_allowed,
        "size_multiplier": decision.size_multiplier,
        "primary_reason": decision.primary_reason.value if decision.primary_reason else None,
        "all_reasons": list(decision.all_reasons),
        "blocking_layer": decision.blocking_layer,
        "regime_gate": decision.regime_gate,
        "drift_gate": decision.drift_gate,
        "mtf_gate": decision.mtf_gate,
        "edge_gate": decision.edge_gate,
        "portfolio_gate": decision.portfolio_gate,
        "drawdown_gate": decision.drawdown_gate,
        "session_gate": decision.session_gate,
        "evaluation_timestamp": decision.evaluation_timestamp,
        "symbol": decision.symbol,
        "proposed_direction": decision.proposed_direction,
        "current_regime": decision.current_regime,
        "current_confidence": decision.current_confidence,
        "no_trade_streak": decision.no_trade_streak,
        "gate_pass_count": decision.gate_pass_count,
        "gate_total_count": decision.gate_total_count,
    }

