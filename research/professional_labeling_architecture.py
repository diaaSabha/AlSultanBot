"""Professional labeling and evaluation architecture contracts.

This module is architecture-only. It validates that future event-labeling work
uses professional, economically meaningful contracts before any strategy runtime
or backtest runtime is introduced.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Sequence


class LabelOutcome(str, Enum):
    PROFIT_AFTER_HURDLE = "PROFIT_AFTER_HURDLE"
    LOSS_OR_STOP = "LOSS_OR_STOP"
    TIMEOUT_NOT_TRADABLE = "TIMEOUT_NOT_TRADABLE"
    AMBIGUOUS_REVIEW = "AMBIGUOUS_REVIEW"


class BarrierTouchPolicy(str, Enum):
    FIRST_TOUCH_WINS = "FIRST_TOUCH_WINS"
    CONSERVATIVE_STOP_FIRST = "CONSERVATIVE_STOP_FIRST"
    FLAG_AMBIGUOUS_FOR_REVIEW = "FLAG_AMBIGUOUS_FOR_REVIEW"


@dataclass(frozen=True)
class TripleBarrierPolicy:
    """ATR-adaptive event labeling contract.

    The policy defines how a future implementation must label a trade event. It
    does not execute the labeling here.
    """

    entry_price_policy: str = "NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE"
    upper_atr_multiplier: float = 2.0
    lower_atr_multiplier: float = 1.0
    vertical_barrier_bars: int = 12
    touch_policy: BarrierTouchPolicy = BarrierTouchPolicy.FIRST_TOUCH_WINS
    ambiguous_touch_policy: BarrierTouchPolicy = BarrierTouchPolicy.CONSERVATIVE_STOP_FIRST
    start_barrier_check_after_entry_bar: bool = True
    require_atr_available: bool = True

    def validate(self) -> list[str]:
        issues: list[str] = []
        if self.entry_price_policy != "NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE":
            issues.append("ENTRY_POLICY_MUST_PREVENT_LOOKAHEAD")
        if self.upper_atr_multiplier <= 0:
            issues.append("UPPER_ATR_MULTIPLIER_MUST_BE_POSITIVE")
        if self.lower_atr_multiplier <= 0:
            issues.append("LOWER_ATR_MULTIPLIER_MUST_BE_POSITIVE")
        if self.upper_atr_multiplier <= self.lower_atr_multiplier:
            issues.append("TAKE_PROFIT_ATR_MUST_EXCEED_STOP_ATR")
        if self.vertical_barrier_bars <= 0:
            issues.append("VERTICAL_BARRIER_MUST_BE_POSITIVE")
        if not self.start_barrier_check_after_entry_bar:
            issues.append("ENTRY_BAR_INTRABAR_LOOKAHEAD_RISK")
        if not self.require_atr_available:
            issues.append("ATR_REQUIRED_FOR_ADAPTIVE_BARRIERS")
        return issues


@dataclass(frozen=True)
class ContextualTriggerFilterPolicy:
    range_requires: tuple[str, ...] = (
        "confirmed_range",
        "separated_boundary_touches",
        "no_breakout_pressure",
        "atr_not_shocked",
    )
    breakout_requires: tuple[str, ...] = (
        "compression_or_structure_break",
        "volume_confirmation",
        "fakeout_guard",
    )
    wick_rejection_requires: tuple[str, ...] = (
        "liquidity_sweep_or_statistical_deviation",
        "support_resistance_context",
    )
    relative_strength_requires: tuple[str, ...] = (
        "timestamp_aligned_market_basket",
        "positive_cross_sectional_z_score",
        "btc_not_panic",
    )

    def validate(self) -> list[str]:
        issues: list[str] = []
        if "no_breakout_pressure" not in self.range_requires:
            issues.append("RANGE_FILTER_MUST_BLOCK_BREAKOUT_PRESSURE")
        if "volume_confirmation" not in self.breakout_requires:
            issues.append("BREAKOUT_FILTER_REQUIRES_VOLUME_CONFIRMATION")
        if "timestamp_aligned_market_basket" not in self.relative_strength_requires:
            issues.append("RELATIVE_STRENGTH_REQUIRES_CROSS_SECTIONAL_CONTEXT")
        return issues


@dataclass(frozen=True)
class CrossSectionalRankingPolicy:
    enabled_as_contract: bool = True
    minimum_symbols_per_timestamp: int = 5
    z_score_threshold: float = 2.0
    align_on_close_time: bool = True

    def validate(self) -> list[str]:
        issues: list[str] = []
        if not self.enabled_as_contract:
            issues.append("CROSS_SECTIONAL_RANKING_REQUIRED")
        if self.minimum_symbols_per_timestamp < 5:
            issues.append("TOO_FEW_SYMBOLS_FOR_MARKET_BASKET")
        if self.z_score_threshold <= 0:
            issues.append("Z_SCORE_THRESHOLD_MUST_BE_POSITIVE")
        if not self.align_on_close_time:
            issues.append("TIMESTAMP_ALIGNMENT_REQUIRED")
        return issues


@dataclass(frozen=True)
class HurdleRatePolicy:
    round_trip_cost_bps: float = 20.0
    minimum_extra_edge_bps: float = 5.0
    sub_hurdle_gross_positive_is_failure: bool = True

    def required_net_bps(self) -> float:
        return self.round_trip_cost_bps + self.minimum_extra_edge_bps

    def validate(self) -> list[str]:
        issues: list[str] = []
        if self.round_trip_cost_bps < 20.0:
            issues.append("ROUND_TRIP_COST_MUST_BE_CONSERVATIVE_20_BPS_OR_MORE")
        if self.minimum_extra_edge_bps < 0:
            issues.append("MINIMUM_EXTRA_EDGE_CANNOT_BE_NEGATIVE")
        if not self.sub_hurdle_gross_positive_is_failure:
            issues.append("SUB_HURDLE_GROSS_POSITIVE_TRADES_MUST_NOT_BE_ACCEPTED")
        return issues


@dataclass(frozen=True)
class ExpectancyEvaluationPolicy:
    minimum_sample_size_per_month: int = 30
    disqualify_zero_trade_variants: bool = True
    primary_metric: str = "expectancy_over_drawdown"
    required_granularity: str = "symbol_x_timeframe_x_variant"
    use_all_window_denominator: bool = True
    disallow_primary_scaled_benchmarks: bool = True

    def validate(self) -> list[str]:
        issues: list[str] = []
        if self.minimum_sample_size_per_month < 20:
            issues.append("MINIMUM_SAMPLE_SIZE_TOO_LOW")
        if not self.disqualify_zero_trade_variants:
            issues.append("ZERO_TRADE_VARIANTS_MUST_BE_DISQUALIFIED")
        if self.primary_metric != "expectancy_over_drawdown":
            issues.append("PRIMARY_METRIC_MUST_BE_EXPECTANCY_OVER_DRAWDOWN")
        if self.required_granularity != "symbol_x_timeframe_x_variant":
            issues.append("GRANULAR_REPORTING_REQUIRED")
        if not self.use_all_window_denominator:
            issues.append("ALL_WINDOW_DENOMINATOR_REQUIRED")
        if not self.disallow_primary_scaled_benchmarks:
            issues.append("PRIMARY_SCALED_BENCHMARKS_DISALLOWED")
        return issues


@dataclass(frozen=True)
class ProfessionalLabelingArchitecture:
    triple_barrier: TripleBarrierPolicy = field(default_factory=TripleBarrierPolicy)
    context_filters: ContextualTriggerFilterPolicy = field(default_factory=ContextualTriggerFilterPolicy)
    cross_sectional: CrossSectionalRankingPolicy = field(default_factory=CrossSectionalRankingPolicy)
    hurdle_rate: HurdleRatePolicy = field(default_factory=HurdleRatePolicy)
    evaluation: ExpectancyEvaluationPolicy = field(default_factory=ExpectancyEvaluationPolicy)
    runtime_created: bool = False
    strategy_runtime_created: bool = False
    order_path_created: bool = False

    def validate(self) -> dict[str, object]:
        issues: list[str] = []
        for component in (
            self.triple_barrier,
            self.context_filters,
            self.cross_sectional,
            self.hurdle_rate,
            self.evaluation,
        ):
            issues.extend(component.validate())
        if self.runtime_created:
            issues.append("NO_RUNTIME_ALLOWED_IN_ARCHITECTURE_STEP")
        if self.strategy_runtime_created:
            issues.append("NO_STRATEGY_RUNTIME_ALLOWED_IN_ARCHITECTURE_STEP")
        if self.order_path_created:
            issues.append("NO_ORDER_PATH_ALLOWED")
        return {
            "architecture_status": "PASS" if not issues else "FAIL",
            "issue_count": len(issues),
            "issues": issues,
            "required_net_bps": self.hurdle_rate.required_net_bps(),
            "components": [
                "triple_barrier_event_labeling_policy",
                "contextual_trigger_filter_policy",
                "cross_sectional_ranking_policy",
                "cost_hurdle_rate_policy",
                "expectancy_evaluation_policy",
            ],
        }


def build_architecture_report() -> dict[str, object]:
    architecture = ProfessionalLabelingArchitecture()
    report = architecture.validate()
    report.update(
        {
            "step": "CleanFull v0.45.3.3 Professional Labeling & Evaluation Architecture",
            "runtime_enabled": False,
            "live_trading_enabled": False,
            "next_step_allowed": "professional_labeler_smoke_only_after_audit_pass",
        }
    )
    return report
