"""Canonical contracts for the clean full rebuild.

This is the single source of truth for condition labels, strategy families, fee
model assumptions, exit model types, and research-only signal candidates.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Tuple


class ConditionTag(str, Enum):
    CONFIRMED_RANGE = "CONFIRMED_RANGE"
    TREND_CONTINUATION = "TREND_CONTINUATION"
    BREAKOUT_BUILDUP = "BREAKOUT_BUILDUP"
    CHAOS_OR_UNCLEAR = "CHAOS_OR_UNCLEAR"


class StrategyFamily(str, Enum):
    RANGE_MEAN_REVERSION = "range_mean_reversion"
    RELATIVE_STRENGTH_VS_BTC = "relative_strength_vs_btc"
    PULLBACK_CONTINUATION = "pullback_continuation"
    BREAKOUT_RETEST = "breakout_retest"
    NONE = "none"


class Direction(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    NONE = "NONE"


class ExitModelType(str, Enum):
    FIXED_HORIZON_RESEARCH = "fixed_horizon_research"
    ATR_ADAPTIVE_RESEARCH = "atr_adaptive_research"
    RANGE_MIDLINE_RESEARCH = "range_midline_research"
    NONE = "none"


CANONICAL_STRATEGY_CONDITIONS: Mapping[ConditionTag, Tuple[StrategyFamily, ...]] = {
    ConditionTag.CONFIRMED_RANGE: (StrategyFamily.RANGE_MEAN_REVERSION,),
    ConditionTag.TREND_CONTINUATION: (
        StrategyFamily.RELATIVE_STRENGTH_VS_BTC,
        StrategyFamily.PULLBACK_CONTINUATION,
    ),
    ConditionTag.BREAKOUT_BUILDUP: (StrategyFamily.BREAKOUT_RETEST,),
    ConditionTag.CHAOS_OR_UNCLEAR: (StrategyFamily.NONE,),
}


@dataclass(frozen=True)
class FeeModel:
    """Conservative research fee model.

    20 bps round-trip is deliberately stricter than the previous 12 bps research
    assumption to prevent accepting edges that vanish under execution costs.
    """

    round_trip_cost_bps: float = 20.0

    def cost_fraction(self) -> float:
        if self.round_trip_cost_bps < 0:
            raise ValueError("round_trip_cost_bps must be non-negative")
        return self.round_trip_cost_bps / 10_000.0


@dataclass(frozen=True)
class ExitModel:
    model_type: ExitModelType
    horizon_bars: int | None = None
    atr_stop_multiplier: float | None = None
    atr_take_profit_multiplier: float | None = None

    def validate(self) -> None:
        if self.model_type == ExitModelType.FIXED_HORIZON_RESEARCH:
            if self.horizon_bars is None or self.horizon_bars <= 0:
                raise ValueError("fixed horizon exit requires positive horizon_bars")
        if self.model_type == ExitModelType.ATR_ADAPTIVE_RESEARCH:
            if not self.atr_stop_multiplier or not self.atr_take_profit_multiplier:
                raise ValueError("ATR adaptive exit requires stop and take-profit multipliers")


@dataclass(frozen=True)
class SignalCandidate:
    """Research-only signal candidate contract.

    This is not an executable order and cannot be submitted. It is the contract
    future research modules must satisfy before any runtime bridge is reviewed.
    """

    symbol: str
    timeframe: str
    condition_tag: ConditionTag
    strategy_family: StrategyFamily
    direction: Direction
    confidence: float
    feature_snapshot: Mapping[str, float] = field(default_factory=dict)
    research_only: bool = True
    source: str = "condition_gated_research"

    def validate(self) -> None:
        if not self.symbol.endswith("USDT"):
            raise ValueError("symbol must be a USDT spot pair")
        if self.timeframe not in {"5m", "15m", "1h"}:
            raise ValueError("unsupported timeframe")
        allowed = CANONICAL_STRATEGY_CONDITIONS[self.condition_tag]
        if self.strategy_family not in allowed:
            raise ValueError(
                f"strategy family {self.strategy_family.value} not allowed for {self.condition_tag.value}"
            )
        if self.condition_tag == ConditionTag.CHAOS_OR_UNCLEAR and self.direction != Direction.NONE:
            raise ValueError("chaos/unclear cannot create a directional candidate")
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("confidence must be within [0, 1]")


@dataclass(frozen=True)
class DataEvidence:
    source_mode: str
    is_fixture: bool = False
    real_network_evidence: bool = False

    def validate_for_real_data_review(self) -> None:
        if self.is_fixture and self.real_network_evidence:
            raise ValueError("fixture data cannot unlock real-data review")
        if self.source_mode.upper().startswith("FIXTURE") and self.real_network_evidence:
            raise ValueError("fixture source_mode cannot claim real network evidence")
