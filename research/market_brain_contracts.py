"""Typed contracts for the r48 Market Brain foundation.

The contracts are deliberately non-executable: they describe state, evidence,
and decisions that later intelligence layers must produce.  They do not create
orders, position sizes, exchange requests, or live runtime changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Sequence, Tuple

from research.market_brain_constants import SUPPORTED_SYMBOL_SUFFIX, SUPPORTED_TIMEFRAMES


class BrainDecision(str, Enum):
    FOUNDATION_ONLY = "FOUNDATION_ONLY"
    WATCH = "WATCH"
    NO_TRADE = "NO_TRADE"
    TRADE_CANDIDATE = "TRADE_CANDIDATE"
    REPAIR_REQUIRED = "REPAIR_REQUIRED"


class BrainDirection(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    NONE = "NONE"


class MarketState(str, Enum):
    TREND_BULL = "TREND_BULL"
    TREND_BEAR = "TREND_BEAR"
    RANGE = "RANGE"
    CHAOS = "CHAOS"
    LOW_LIQUIDITY = "LOW_LIQUIDITY"
    BREAKOUT_IMMINENT = "BREAKOUT_IMMINENT"
    UNCLEAR = "UNCLEAR"
    UNKNOWN = "UNKNOWN"


class DriftSeverity(str, Enum):
    NOT_EVALUATED = "NOT_EVALUATED"
    NONE = "NONE"
    MILD = "MILD"
    SEVERE = "SEVERE"


@dataclass(frozen=True)
class BrainInput:
    symbol: str
    timeframe: str
    source: str = "PUBLIC_DATA_ONLY"
    feature_snapshot: Mapping[str, float] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.symbol.endswith(SUPPORTED_SYMBOL_SUFFIX):
            raise ValueError("BrainInput.symbol must be a USDT market")
        if self.timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError(f"BrainInput.timeframe must be one of {SUPPORTED_TIMEFRAMES}")
        if self.source != "PUBLIC_DATA_ONLY":
            raise ValueError("r48.0 accepts public data evidence only")
        for key, value in self.feature_snapshot.items():
            if not isinstance(key, str) or not key:
                raise ValueError("feature_snapshot keys must be non-empty strings")
            if not isinstance(value, (int, float)):
                raise ValueError("feature_snapshot values must be numeric")


@dataclass(frozen=True)
class RegimeSnapshot:
    state: MarketState = MarketState.UNKNOWN
    confidence: float = 0.0
    confidence_label: str = "LOW"

    # r48.1 raw metrics.  Defaults preserve r48.0 foundation compatibility.
    hurst_1h: float | None = None
    hurst_4h: float | None = None
    atr_ratio_1h: float | None = None
    volume_zscore_1h: float | None = None
    adx_1h: float | None = None
    price_structure: str | None = None

    # r48.1 state stability.
    regime_duration_bars: int | None = None
    transition_flip_rate_percent: float | None = None
    minimum_run_length: int | None = None
    minimum_run_met: bool | None = None
    smoothing_enabled: bool = False

    # r48.1 multi-timeframe agreement.
    state_4h: MarketState = MarketState.UNKNOWN
    state_1h: MarketState = MarketState.UNKNOWN
    state_15m: MarketState = MarketState.UNKNOWN
    mtf_agreement_score: float | None = None

    # r48.1 transition flags.
    is_transition: bool = False
    transition_confirmed: bool = False

    def validate(self) -> None:
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("RegimeSnapshot.confidence must be within [0, 1]")
        if self.confidence_label not in {"HIGH", "MEDIUM", "LOW"}:
            raise ValueError("RegimeSnapshot.confidence_label must be HIGH, MEDIUM, or LOW")
        if self.transition_flip_rate_percent is not None and self.transition_flip_rate_percent < 0:
            raise ValueError("transition_flip_rate_percent must be non-negative")
        if self.minimum_run_length is not None and self.minimum_run_length < 1:
            raise ValueError("minimum_run_length must be positive")
        if self.regime_duration_bars is not None and self.regime_duration_bars < 0:
            raise ValueError("regime_duration_bars must be non-negative")
        if self.mtf_agreement_score is not None and not (0.0 <= self.mtf_agreement_score <= 1.0):
            raise ValueError("mtf_agreement_score must be within [0, 1]")


@dataclass(frozen=True)
class FeatureDriftDetail:
    feature_name: str
    kl_divergence: float
    psi: float
    jsd: float
    severity: str
    drift_direction: str
    mean_shift: float
    std_shift: float
    is_primary_driver: bool = False

    def validate(self) -> None:
        if not self.feature_name:
            raise ValueError("FeatureDriftDetail.feature_name must be non-empty")
        if self.kl_divergence < 0:
            raise ValueError("FeatureDriftDetail.kl_divergence must be non-negative")
        if self.psi < 0:
            raise ValueError("FeatureDriftDetail.psi must be non-negative")
        if self.jsd < 0:
            raise ValueError("FeatureDriftDetail.jsd must be non-negative")
        if self.severity not in {"NONE", "MILD", "SEVERE"}:
            raise ValueError("FeatureDriftDetail.severity must be NONE, MILD, or SEVERE")


@dataclass(frozen=True)
class ReferenceDistribution:
    regime: str
    symbol: str
    timeframe: str
    build_timestamp: int
    bar_count: int
    histograms: Mapping[str, Tuple[float, ...]]
    bin_edges: Mapping[str, Tuple[float, ...]]
    means: Mapping[str, float]
    stds: Mapping[str, float]
    distribution_id: str
    is_frozen: bool = True

    def validate(self) -> None:
        if not self.symbol.endswith(SUPPORTED_SYMBOL_SUFFIX):
            raise ValueError("ReferenceDistribution.symbol must be a USDT market")
        if self.timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError(f"ReferenceDistribution.timeframe must be one of {SUPPORTED_TIMEFRAMES}")
        if not self.regime:
            raise ValueError("ReferenceDistribution.regime must be non-empty")
        if self.bar_count <= 0:
            raise ValueError("ReferenceDistribution.bar_count must be positive")
        if not self.distribution_id:
            raise ValueError("ReferenceDistribution.distribution_id must be non-empty")
        if not self.is_frozen:
            raise ValueError("r48.2 references must be frozen after build")
        if not self.histograms or not self.bin_edges:
            raise ValueError("ReferenceDistribution must include histograms and bin_edges")
        for feature_name, histogram in self.histograms.items():
            if feature_name not in self.bin_edges:
                raise ValueError(f"missing bin_edges for feature: {feature_name}")
            if len(self.bin_edges[feature_name]) != len(histogram) + 1:
                raise ValueError(f"bin_edges length must equal histogram length + 1 for {feature_name}")


@dataclass(frozen=True)
class DriftSnapshot:
    severity: DriftSeverity = DriftSeverity.NOT_EVALUATED

    # r48.2 full drift judgement.
    overall_kl_divergence: float | None = None
    overall_psi: float | None = None
    overall_jsd: float | None = None

    # Backward-compatible r48.0 aliases used by older tests/contracts.
    kl_divergence: float | None = None
    psi: float | None = None

    # Attribution.
    per_feature_details: Tuple[FeatureDriftDetail, ...] = field(default_factory=tuple)
    primary_drifted_feature: str | None = None
    drift_direction_summary: str = "NOT_EVALUATED"

    # Reference metadata.
    reference_distribution_id: str | None = None
    reference_regime: str | None = None
    reference_bar_count: int | None = None
    current_bar_count: int | None = None
    reference_build_timestamp: int | None = None
    reference_age_bars: int | None = None

    # Action-oriented output.  The multiplier is advisory only for later layers.
    recommended_action: str = "NOT_EVALUATED"
    size_multiplier: float | None = None

    # Flags.
    reference_available: bool = False
    regime_match: bool = False

    def validate(self) -> None:
        metric_pairs = (
            ("overall_kl_divergence", self.overall_kl_divergence),
            ("overall_psi", self.overall_psi),
            ("overall_jsd", self.overall_jsd),
            ("kl_divergence", self.kl_divergence),
            ("psi", self.psi),
        )
        for name, value in metric_pairs:
            if value is not None and value < 0:
                raise ValueError(f"{name} must be non-negative")
        for detail in self.per_feature_details:
            detail.validate()
        if self.reference_bar_count is not None and self.reference_bar_count < 0:
            raise ValueError("reference_bar_count must be non-negative")
        if self.current_bar_count is not None and self.current_bar_count < 0:
            raise ValueError("current_bar_count must be non-negative")
        if self.reference_age_bars is not None and self.reference_age_bars < 0:
            raise ValueError("reference_age_bars must be non-negative")
        if self.size_multiplier is not None and not (0.0 <= self.size_multiplier <= 1.0):
            raise ValueError("size_multiplier must be within [0, 1]")


@dataclass(frozen=True)
class EntryIntelligenceSnapshot:
    direction: BrainDirection = BrainDirection.NONE
    confidence: float = 0.0
    timeframe_alignment_score: float = 0.0
    active_timeframes: Sequence[str] = field(default_factory=tuple)
    explanation: str = "r48.0 foundation only"

    def validate(self) -> None:
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("EntryIntelligenceSnapshot.confidence must be within [0, 1]")
        if not (0.0 <= self.timeframe_alignment_score <= 1.0):
            raise ValueError("timeframe_alignment_score must be within [0, 1]")
        for timeframe in self.active_timeframes:
            if timeframe not in SUPPORTED_TIMEFRAMES:
                raise ValueError(f"unsupported active timeframe: {timeframe}")


@dataclass(frozen=True)
class ShadowLearningSnapshot:
    enabled: bool = False
    candidate_count: int = 0
    in_memory_only: bool = True
    public_only: bool = True
    information_ratio: float | None = None

    def validate(self) -> None:
        if self.candidate_count < 0:
            raise ValueError("candidate_count must be non-negative")
        if not self.in_memory_only:
            raise ValueError("r48.0 shadow contract must remain in-memory only")
        if not self.public_only:
            raise ValueError("r48.0 shadow contract must remain public-only")


@dataclass(frozen=True)
class BrainOutput:
    decision: BrainDecision
    direction: BrainDirection = BrainDirection.NONE
    confidence: float = 0.0
    reason: str = ""
    regime: RegimeSnapshot = field(default_factory=RegimeSnapshot)
    drift: DriftSnapshot = field(default_factory=DriftSnapshot)
    entry: EntryIntelligenceSnapshot = field(default_factory=EntryIntelligenceSnapshot)
    shadow: ShadowLearningSnapshot = field(default_factory=ShadowLearningSnapshot)
    runtime_activation_allowed: bool = False
    real_money_allowed: bool = False
    live_trading_allowed: bool = False

    def validate(self) -> None:
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("BrainOutput.confidence must be within [0, 1]")
        self.regime.validate()
        self.drift.validate()
        self.entry.validate()
        self.shadow.validate()
        if self.runtime_activation_allowed:
            raise ValueError("r48.0 cannot allow runtime activation")
        if self.real_money_allowed:
            raise ValueError("r48.0 cannot allow real-money execution")
        if self.live_trading_allowed:
            raise ValueError("r48.0 cannot allow live trading")


def foundation_output(reason: str = "r48.0 skeleton only") -> BrainOutput:
    output = BrainOutput(
        decision=BrainDecision.FOUNDATION_ONLY,
        direction=BrainDirection.NONE,
        confidence=0.0,
        reason=reason,
    )
    output.validate()
    return output
