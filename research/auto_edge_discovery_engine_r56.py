"""
AlSultanBot r56.0 — AutoEdge Discovery Engine Design Contract
Anti-Overfit Search Space Freeze / No Activation

This module intentionally does NOT run feature discovery, model training, OOS validation,
paper trading, or live trading. It creates an immutable design contract and frozen
search-space policy for later r56.x implementation stages.
"""

import argparse
import csv
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Sequence, Tuple


VERSION = "0.45.7.56-r56.0"
STEP_NAME = "AutoEdge Discovery Engine Design Contract + Anti-Overfit Search Space Freeze"
DEFAULT_OUTPUT_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
DATASET_SOURCE_HINT = (
    "memory/bybit_expanded_derivatives_dataset_builder_r55_1/"
    "r55_1_bybit_augmented_feature_dataset.csv"
)
R55_1_REQUIRED_REPORT = (
    "memory/bybit_expanded_derivatives_dataset_builder_r55_1/"
    "r55_1_report.json"
)
R49_2_TCA_MODEL_CONTRACT = "research/institutional_tca_cost_model_builder_r49.py"
EDGE_TTL_REVIEW_DAYS = 30


@dataclass(frozen=True)
class FeatureBucket:
    feature: str
    bucket_id: str
    expression: str
    economic_role: str
    allowed_directions: Tuple[str, ...]
    mechanism_hint: str


@dataclass(frozen=True)
class EconomicMechanism:
    mechanism_id: str
    description: str
    required_feature_families: Tuple[str, ...]
    allowed_directions: Tuple[str, ...]
    one_sentence_rationale_template: str


@dataclass(frozen=True)
class GateDefinition:
    gate_id: str
    threshold: str
    partition: str
    hardness: str
    rationale: str


@dataclass(frozen=True)
class SafetyBoundary:
    key: str
    required_value: Any
    reason: str


@dataclass(frozen=True)
class PipelineStage:
    stage_id: str
    name: str
    input_scope: str
    output_artifact: str
    activation_allowed: bool
    may_touch_holdout: bool
    may_tune_parameters: bool


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def canonical_json_dumps(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_payload(payload: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json_dumps(payload).encode("utf-8")).hexdigest()


def feature_buckets() -> List[FeatureBucket]:
    """Frozen bucket definitions used by later automated condition generation."""

    return [
        FeatureBucket(
            "bybit_funding_z",
            "FUNDING_EXTREME_SHORT",
            "bybit_funding_z < -2.0",
            "Funding-rate reversion / short-crowding squeeze risk",
            ("LONG",),
            "FUNDING_RATE_REVERSION",
        ),
        FeatureBucket(
            "bybit_funding_z",
            "FUNDING_HIGH_SHORT",
            "-2.0 <= bybit_funding_z < -1.0",
            "Elevated negative funding, potential short crowding",
            ("LONG",),
            "FUNDING_RATE_REVERSION",
        ),
        FeatureBucket(
            "bybit_funding_z",
            "FUNDING_NEUTRAL",
            "-1.0 <= bybit_funding_z < 1.0",
            "Neutral funding reference bucket",
            ("LONG", "SHORT"),
            "FUNDING_RATE_REVERSION",
        ),
        FeatureBucket(
            "bybit_funding_z",
            "FUNDING_HIGH_LONG",
            "1.0 <= bybit_funding_z < 2.0",
            "Elevated positive funding, potential long crowding",
            ("SHORT",),
            "FUNDING_RATE_REVERSION",
        ),
        FeatureBucket(
            "bybit_funding_z",
            "FUNDING_EXTREME_LONG",
            "bybit_funding_z >= 2.0",
            "Extreme positive funding, long-side liquidation/reversion risk",
            ("SHORT",),
            "FUNDING_RATE_REVERSION",
        ),
        FeatureBucket(
            "bybit_oi_change_pct_1h",
            "OI_FALLING_FAST",
            "bybit_oi_change_pct_1h < -2.0",
            "Open-interest flush, liquidation cascade or forced de-risking",
            ("LONG", "SHORT"),
            "LIQUIDATION_CASCADE",
        ),
        FeatureBucket(
            "bybit_oi_change_pct_1h",
            "OI_FALLING",
            "-2.0 <= bybit_oi_change_pct_1h < -0.5",
            "Open-interest contraction, position unwind",
            ("LONG", "SHORT"),
            "OI_DIVERGENCE",
        ),
        FeatureBucket(
            "bybit_oi_change_pct_1h",
            "OI_STABLE",
            "-0.5 <= bybit_oi_change_pct_1h < 0.5",
            "Stable leverage reference bucket",
            ("LONG", "SHORT"),
            "OI_DIVERGENCE",
        ),
        FeatureBucket(
            "bybit_oi_change_pct_1h",
            "OI_RISING",
            "0.5 <= bybit_oi_change_pct_1h < 2.0",
            "Rising leverage participation",
            ("LONG", "SHORT"),
            "OI_DIVERGENCE",
        ),
        FeatureBucket(
            "bybit_oi_change_pct_1h",
            "OI_RISING_FAST",
            "bybit_oi_change_pct_1h >= 2.0",
            "Fast leverage build-up, squeeze/cascade risk",
            ("LONG", "SHORT"),
            "LIQUIDATION_CASCADE",
        ),
        FeatureBucket(
            "bybit_ls_ratio",
            "LS_CROWDED_SHORT",
            "bybit_ls_ratio < 0.7",
            "Short crowding and squeeze risk",
            ("LONG",),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "bybit_ls_ratio",
            "LS_SLIGHT_SHORT",
            "0.7 <= bybit_ls_ratio < 0.9",
            "Mild short crowding",
            ("LONG",),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "bybit_ls_ratio",
            "LS_NEUTRAL",
            "0.9 <= bybit_ls_ratio < 1.1",
            "Balanced account positioning reference bucket",
            ("LONG", "SHORT"),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "bybit_ls_ratio",
            "LS_SLIGHT_LONG",
            "1.1 <= bybit_ls_ratio < 1.8",
            "Mild long crowding",
            ("SHORT",),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "bybit_ls_ratio",
            "LS_CROWDED_LONG",
            "bybit_ls_ratio >= 1.8",
            "Long crowding and liquidation risk",
            ("SHORT",),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "regime_label",
            "REGIME_VOLATILE_TRANSITION",
            "regime_label == 'VOLATILE_TRANSITION'",
            "Risk-model adjustment and liquidation-flow instability",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "regime_label",
            "REGIME_TREND_BULL",
            "regime_label == 'TREND_BULL'",
            "Directional market state reference for trend continuation/reversal context",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "regime_label",
            "REGIME_TREND_BEAR",
            "regime_label == 'TREND_BEAR'",
            "Directional market state reference for trend continuation/reversal context",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "regime_label",
            "REGIME_RANGE",
            "regime_label == 'RANGE'",
            "Mean-reversion state reference",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "adx_14",
            "ADX_LOW",
            "adx_14 < 18.0",
            "Weak trend / range-like conditions",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "adx_14",
            "ADX_MEDIUM",
            "18.0 <= adx_14 < 28.0",
            "Moderate trend strength",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "adx_14",
            "ADX_HIGH",
            "adx_14 >= 28.0",
            "Strong trend / crowding pressure context",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "rsi_14",
            "RSI_OVERSOLD",
            "rsi_14 < 30.0",
            "Momentum exhaustion / possible reversal pressure",
            ("LONG",),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "rsi_14",
            "RSI_NEUTRAL",
            "30.0 <= rsi_14 <= 70.0",
            "Momentum reference bucket",
            ("LONG", "SHORT"),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "rsi_14",
            "RSI_OVERBOUGHT",
            "rsi_14 > 70.0",
            "Momentum exhaustion / possible reversal pressure",
            ("SHORT",),
            "CROWDING_REVERSAL",
        ),
        FeatureBucket(
            "volume_ratio_20",
            "VOLUME_DRY",
            "volume_ratio_20 < 0.75",
            "Thin participation / fragile moves",
            ("LONG", "SHORT"),
            "BASIS_OR_FLOW_DISLOCATION",
        ),
        FeatureBucket(
            "volume_ratio_20",
            "VOLUME_NORMAL",
            "0.75 <= volume_ratio_20 < 1.5",
            "Normal participation reference bucket",
            ("LONG", "SHORT"),
            "BASIS_OR_FLOW_DISLOCATION",
        ),
        FeatureBucket(
            "volume_ratio_20",
            "VOLUME_EXPANSION",
            "volume_ratio_20 >= 1.5",
            "High participation / liquidation or breakout context",
            ("LONG", "SHORT"),
            "BASIS_OR_FLOW_DISLOCATION",
        ),
        FeatureBucket(
            "atr_pct",
            "ATR_LOW",
            "atr_pct < 0.003",
            "Low volatility compression context",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "atr_pct",
            "ATR_MEDIUM",
            "0.003 <= atr_pct < 0.01",
            "Normal volatility reference bucket",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "atr_pct",
            "ATR_HIGH",
            "atr_pct >= 0.01",
            "High volatility / risk model adjustment context",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "oi_price_divergence",
            "OI_PRICE_DIVERGENCE_TRUE",
            "oi_price_divergence == True",
            "Price and leverage disagreement; conviction may be weak",
            ("LONG", "SHORT"),
            "OI_DIVERGENCE",
        ),
        FeatureBucket(
            "four_hour_alignment",
            "FOUR_HOUR_ALIGNED",
            "four_hour_alignment == True",
            "Higher-timeframe confirmation context",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
        FeatureBucket(
            "four_hour_alignment",
            "FOUR_HOUR_NOT_ALIGNED",
            "four_hour_alignment == False",
            "Higher-timeframe disagreement context",
            ("LONG", "SHORT"),
            "VOLATILITY_REGIME_TRANSITION",
        ),
    ]


def economic_mechanisms() -> List[EconomicMechanism]:
    return [
        EconomicMechanism(
            "FUNDING_RATE_REVERSION",
            "Extreme perpetual funding creates position-carry pressure and incentivizes closing crowded positions.",
            ("funding",),
            ("LONG", "SHORT"),
            "Extreme funding implies crowded leverage; reversal direction may benefit when carry becomes unsustainable.",
        ),
        EconomicMechanism(
            "LIQUIDATION_CASCADE",
            "Fast open-interest contraction or expansion can identify forced position unwinds and temporary overshoots.",
            ("open_interest", "volatility"),
            ("LONG", "SHORT"),
            "Open-interest stress indicates liquidation or forced de-risking flows that can overshoot fair price.",
        ),
        EconomicMechanism(
            "CROWDING_REVERSAL",
            "Long/short account imbalance can expose one-sided positioning vulnerable to squeezes or lack of marginal buyers.",
            ("long_short_ratio",),
            ("LONG", "SHORT"),
            "Extreme account crowding leaves one side vulnerable to squeeze or forced exit.",
        ),
        EconomicMechanism(
            "OI_DIVERGENCE",
            "Price movement without matching open-interest confirmation can indicate weak conviction or profit-taking.",
            ("open_interest", "price"),
            ("LONG", "SHORT"),
            "Divergence between price movement and leverage participation weakens continuation probability.",
        ),
        EconomicMechanism(
            "VOLATILITY_REGIME_TRANSITION",
            "Changes in volatility state can force simultaneous risk-model adjustments and produce transient dislocations.",
            ("regime", "volatility"),
            ("LONG", "SHORT"),
            "Volatility regime shifts can create systematic de-risking or re-risking flows.",
        ),
        EconomicMechanism(
            "BASIS_OR_FLOW_DISLOCATION",
            "Flow/basis dislocations can attract arbitrage or liquidity providers that pressure price back toward equilibrium.",
            ("volume", "basis", "liquidity"),
            ("LONG", "SHORT"),
            "Abnormal flow or basis conditions create temporary imbalance that tends to normalize.",
        ),
    ]


def gate_definitions() -> List[GateDefinition]:
    return [
        GateDefinition("TRAIN_WIN_RATE", "> 50.0%", "TRAIN_ONLY", "HARD", "Candidate must beat break-even on train before lock."),
        GateDefinition("TRAIN_NET_R", "> 0.0R", "TRAIN_ONLY", "HARD", "Expected value must be positive after costs."),
        GateDefinition("TRAIN_PROFIT_FACTOR", ">= 1.05", "TRAIN_ONLY", "HARD", "Gross profit must exceed gross loss by a small margin."),
        GateDefinition("TRAIN_SAMPLE_COUNT", ">= 500", "TRAIN_ONLY", "HARD", "Minimum statistical power before OOS eligibility."),
        GateDefinition("TRAIN_SYMBOL_COVERAGE", ">= 4 symbols", "TRAIN_ONLY", "HARD", "Reject single-symbol artifacts."),
        GateDefinition("TRAIN_TOP_SYMBOL_SHARE", "<= 35%", "TRAIN_ONLY", "HARD", "Reject candidates dominated by one symbol."),
        GateDefinition("MAX_FEATURE_COUNT", "<= 3", "SEARCH_SPACE", "ABSOLUTE", "Prevent combinatorial overfit."),
        GateDefinition("ECONOMIC_RATIONALE", "non-empty one-sentence mechanism", "SEARCH_SPACE", "ABSOLUTE", "No black-box statistical coincidences."),
        GateDefinition("FDR_CONTROL", "Benjamini-Hochberg q <= 0.05", "TRAIN_ONLY", "HARD", "Control multiple-testing false discovery rate."),
        GateDefinition("OOS_WIN_RATE", "> 50.0%", "HOLDOUT_ONLY_AFTER_LOCK", "HARD", "Final unseen-data edge validation."),
        GateDefinition("OOS_NET_R", "> 0.0R", "HOLDOUT_ONLY_AFTER_LOCK", "HARD", "Positive expected value after costs on unseen data."),
        GateDefinition("OOS_PROFIT_FACTOR", "> 1.0", "HOLDOUT_ONLY_AFTER_LOCK", "HARD", "Unseen gross profit must exceed gross loss."),
        GateDefinition("OOS_SAMPLE_COUNT", ">= 100", "HOLDOUT_ONLY_AFTER_LOCK", "HARD", "Minimum OOS inference threshold."),
        GateDefinition("OOS_WINDOWS_PASSED", ">= 3 of 6", "HOLDOUT_ONLY_AFTER_LOCK", "HARD", "Reject one-window luck."),
        GateDefinition("NO_OOS_TUNING", "True", "HOLDOUT_ONLY_AFTER_LOCK", "ABSOLUTE", "No parameter modification after holdout observation."),
    ]


def safety_boundaries() -> List[SafetyBoundary]:
    return [
        SafetyBoundary("network_used", False, "r56.0 is a local research contract/freeze step only."),
        SafetyBoundary("public_network_requests_executed", False, "No live/public fetch during design freeze."),
        SafetyBoundary("api_key_required", False, "No credentials are required or accepted."),
        SafetyBoundary("private_endpoint_used", False, "No private exchange endpoints are allowed."),
        SafetyBoundary("signed_request_used", False, "No signed requests are allowed."),
        SafetyBoundary("order_endpoint_used", False, "No order endpoints are allowed."),
        SafetyBoundary("paper_order_created", False, "No paper order may be created by the design contract."),
        SafetyBoundary("real_order_created", False, "No real order may be created."),
        SafetyBoundary("paper_start_allowed", False, "Paper pilot requires a separate operator-approved step."),
        SafetyBoundary("live_trading", False, "Live trading is outside this module."),
        SafetyBoundary("activation_created", False, "This step creates no runtime activation path."),
        SafetyBoundary("xgb_retrained", False, "No model training occurs in this module."),
        SafetyBoundary("sizing_modified", False, "No sizing or portfolio allocation changes occur."),
        SafetyBoundary("parameter_tuning_on_oos", False, "OOS tuning is absolutely prohibited."),
        SafetyBoundary("holdout_used_for_selection", False, "Holdout remains untouched until locked candidates exist."),
        SafetyBoundary("economic_rationale_required", True, "Every candidate must map to a documented mechanism."),
        SafetyBoundary("train_test_split", "CHRONOLOGICAL_70_30", "Random split is prohibited."),
        SafetyBoundary("max_condition_feature_count", 3, "Feature count above three is rejected."),
    ]


def pipeline_stages() -> List[PipelineStage]:
    return [
        PipelineStage(
            "S1",
            "Feature Importance Scan",
            "TRAIN partition only",
            "r56_1_feature_importance.csv",
            False,
            False,
            False,
        ),
        PipelineStage(
            "S2",
            "Automated Condition Generation",
            "Frozen search space only",
            "r56_2_candidate_conditions_raw.csv",
            False,
            False,
            False,
        ),
        PipelineStage(
            "S3",
            "Economic Logic Filter",
            "Frozen mechanisms and train-only candidate metadata",
            "r56_3_candidate_conditions_filtered.csv",
            False,
            False,
            False,
        ),
        PipelineStage(
            "S4",
            "Train-Only Candidate Construction",
            "TRAIN partition only",
            "r56_4_oos_eligible_candidates.csv",
            False,
            False,
            False,
        ),
        PipelineStage(
            "S5",
            "OOS Walk-Forward Validation",
            "HOLDOUT only after candidate lock and hash",
            "r56_5_validated_edge_catalog.csv",
            False,
            True,
            False,
        ),
    ]


def allowed_feature_names() -> Tuple[str, ...]:
    return tuple(sorted({bucket.feature for bucket in feature_buckets()}))


def _bucket_count_by_feature() -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for bucket in feature_buckets():
        counts[bucket.feature] = counts.get(bucket.feature, 0) + 1
    return counts


def _combination_slot_count(max_features: int = 3) -> int:
    """Count theoretical condition slots after bucket freezing; avoids materializing all later candidates."""

    counts = _bucket_count_by_feature()
    features = sorted(counts)
    total = 0
    for k in range(1, max_features + 1):
        for combo in combinations(features, k):
            product = 1
            for feature in combo:
                product *= counts[feature]
            # two directional variants: LONG and SHORT; direction pruning happens in later stages
            total += product * 2
    return total


def search_space_freeze() -> Dict[str, Any]:
    buckets = [asdict(bucket) for bucket in feature_buckets()]
    mechanisms = [asdict(mechanism) for mechanism in economic_mechanisms()]

    freeze = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "freeze_type": "ANTI_OVERFIT_SEARCH_SPACE_FREEZE_NO_ACTIVATION",
        "dataset_source_hint": DATASET_SOURCE_HINT,
        "chronological_split_policy": {
            "train_partition": "first_70_percent_chronological_rows",
            "holdout_partition": "last_30_percent_chronological_rows",
            "non_chronological_split_allowed": False,
            "holdout_may_be_read_before_candidate_lock": False,
            "holdout_may_influence_feature_ranking": False,
            "holdout_may_influence_thresholds": False,
        },
        "generation_policy": {
            "max_condition_feature_count": 3,
            "allowed_condition_operators": ["SINGLE_BUCKET", "AND"],
            "or_conditions_allowed": False,
            "not_conditions_allowed": False,
            "post_oos_threshold_edit_allowed": False,
            "direction_values": ["LONG", "SHORT"],
            "minimum_train_sample_count": 500,
            "minimum_train_symbol_count": 4,
            "maximum_top_symbol_share": 0.35,
            "fdr_method": "BENJAMINI_HOCHBERG",
            "fdr_q": 0.05,
            "bonferroni_reference_only": True,
            "economic_rationale_required": True,
            "candidate_rule_hash_required": True,
        },
        "feature_names": list(allowed_feature_names()),
        "feature_bucket_count": len(buckets),
        "feature_buckets": buckets,
        "economic_mechanisms": mechanisms,
        "theoretical_condition_slot_count_before_direction_pruning": _combination_slot_count(3),
        "materialize_conditions_in_r56_0": False,
        "why_not_materialized": (
            "r56.0 freezes the rule space only. Actual feature ranking and condition generation "
            "must happen in later r56.x stages using train-only data."
        ),
    }
    freeze["search_space_hash"] = sha256_payload({
        "version": freeze["version"],
        "generation_policy": freeze["generation_policy"],
        "feature_buckets": freeze["feature_buckets"],
        "economic_mechanisms": freeze["economic_mechanisms"],
    })
    return freeze


def source_dependency_contract() -> Dict[str, Any]:
    return {
        "dependency_id": "SOURCE_R55_1_BYBIT_EXPANDED_DERIVATIVES_DATASET",
        "required_source": "r55_1_report.json",
        "required_report_path": R55_1_REQUIRED_REPORT,
        "required_dataset_path": DATASET_SOURCE_HINT,
        "required_key": "dataset_contract_passed",
        "required_value": True,
        "enforced_before_next_stage": "r56.1_FEATURE_IMPORTANCE_SCANNER_TRAIN_ONLY_IMPLEMENTATION",
        "rationale": "AutoEdge stage execution must start only from the frozen r55.1 expanded derivatives dataset contract.",
    }


def tca_model_dependency_contract() -> Dict[str, Any]:
    return {
        "dependency_id": "R49_2_TCA_COST_MODEL_FOR_NET_R",
        "required_module": R49_2_TCA_MODEL_CONTRACT,
        "required_in_stages": ["S4", "S5"],
        "net_r_source": "r49.2 institutional TCA cost model",
        "gross_r_allowed_for_gate": False,
        "stage_4_train_candidate_builder_must_use_tca": True,
        "stage_5_oos_validator_must_use_tca": True,
        "rationale": "Train and OOS net_r gates must include the same institutional cost model used after r49.2; gross-only edge discovery is rejected.",
    }


def edge_ttl_requirement_contract() -> Dict[str, Any]:
    return {
        "ttl_requirement_id": "EDGE_TTL_ALPHA_DECAY_ROLLING_REVIEW",
        "ttl_days": EDGE_TTL_REVIEW_DAYS,
        "rolling_review_required": True,
        "review_frequency": "EVERY_30_DAYS",
        "enrollment_required_before": "r56.1_PORTFOLIO_ASSEMBLY_OR_ANY_EDGE_WEIGHTING",
        "paper_observation_required_before_live": True,
        "portfolio_assembly_allowed_without_ttl_enrollment": False,
        "retirement_triggers": [
            "rolling_30_day_net_r <= 0",
            "rolling_30_day_win_rate_below_oos_benchmark",
            "rolling_30_day_profit_factor <= 1.0",
            "edge_correlation_or_crowding_regime_shift_detected",
        ],
        "rationale": "Every discovered edge must have an expiry/review mechanism because derivative-market alpha decays.",
    }


def design_contract() -> Dict[str, Any]:
    contract = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "contract_type": "AUTO_EDGE_DISCOVERY_DESIGN_CONTRACT_NO_ACTIVATION",
        "created_at_utc": _utc_now(),
        "mission": (
            "Automate edge discovery using train-only feature scans, frozen economic logic, "
            "locked candidate construction, and later OOS validation without activation."
        ),
        "source_spec_summary": {
            "manual_baseline": "r55.x discovered one preliminary edge manually.",
            "r56_goal": "replace manual exploration with a bias-resistant automated edge discovery pipeline.",
            "this_step_scope": "contract and search-space freeze only; no discovery execution.",
        },
        "source_dependency": source_dependency_contract(),
        "source_r55_1_dependency_check": source_dependency_contract(),
        "tca_model_dependency": tca_model_dependency_contract(),
        "edge_ttl_requirement": edge_ttl_requirement_contract(),
        "pipeline_stages": [asdict(stage) for stage in pipeline_stages()],
        "gates": [asdict(gate) for gate in gate_definitions()],
        "safety_boundaries": [asdict(boundary) for boundary in safety_boundaries()],
        "required_outputs_later_stages": [
            "r56_1_feature_importance.csv",
            "r56_2_candidate_conditions_raw.csv",
            "r56_3_candidate_conditions_filtered.csv",
            "r56_4_oos_eligible_candidates.csv",
            "r56_5_validated_edge_catalog.csv",
            "r56_6_edge_signal_policies/signal_policy_edge_*.json",
        ],
        "forbidden_in_r56_0": [
            "network access",
            "live public data fetch",
            "private endpoints",
            "signed requests",
            "paper orders",
            "real orders",
            "runtime activation",
            "xgboost retraining",
            "sizing changes",
            "OOS reading for selection",
            "threshold tuning after OOS observation",
            "gross-only net_r calculation in S4/S5",
            "portfolio assembly before edge TTL enrollment",
        ],
    }
    contract["contract_hash"] = sha256_payload({
        key: value for key, value in contract.items() if key != "created_at_utc"
    })
    return contract


def anti_overfit_controls() -> Dict[str, Any]:
    controls = {
        "version": VERSION,
        "controls_type": "ANTI_OVERFIT_CONTROLS",
        "multiple_testing_controls": {
            "primary": "Benjamini-Hochberg FDR q<=0.05 on train-only candidate tests",
            "bonferroni_alpha_reference_for_2700_tests": 0.05 / 2700.0,
            "minimum_description_length_penalty_required": True,
            "deflated_sharpe_review_required_before_portfolio_assembly": True,
        },
        "selection_firewalls": {
            "feature_importance_partition": "TRAIN_ONLY",
            "condition_generation_partition": "SEARCH_SPACE_ONLY",
            "economic_filter_partition": "SEARCH_SPACE_AND_TRAIN_METADATA_ONLY",
            "candidate_construction_partition": "TRAIN_ONLY",
            "oos_validation_partition": "HOLDOUT_ONLY_AFTER_LOCK",
            "holdout_used_for_selection": False,
            "holdout_used_for_threshold_edit": False,
        },
        "rejection_rules": [
            "feature_count > 3",
            "train_sample_count < 500",
            "train_symbol_count < 4",
            "top_symbol_share > 0.35",
            "missing one-sentence economic rationale",
            "condition works only in a single symbol",
            "candidate modified after OOS observation",
            "train-to-OOS win-rate decay > 5 percentage points",
            "OOS windows passed < 3 of 6",
        ],
        "candidate_lock_protocol": {
            "locked_json_required": True,
            "sha256_rule_hash_required": True,
            "locked_before_oos_required": True,
            "modification_after_oos_requires_discarding_holdout": True,
            "candidate_policy_file_pattern": "signal_policy_{candidate_id}.json",
        },
        "cost_model_firewall": {
            "tca_model_dependency_required": True,
            "required_tca_contract": "r49.2",
            "net_r_must_include_tca_costs": True,
            "gross_r_gate_allowed": False,
        },
        "alpha_decay_controls": {
            "edge_ttl_days": EDGE_TTL_REVIEW_DAYS,
            "rolling_30_day_review_required": True,
            "ttl_enrollment_required_before_portfolio_assembly": True,
        },
    }
    controls["controls_hash"] = sha256_payload(controls)
    return controls


def validate_design_contract_payload(contract: Mapping[str, Any], freeze: Mapping[str, Any], controls: Mapping[str, Any]) -> Dict[str, Any]:
    failures: List[str] = []

    safety = {item["key"]: item["required_value"] for item in contract.get("safety_boundaries", [])}
    expected_safety = {item.key: item.required_value for item in safety_boundaries()}
    for key, expected in expected_safety.items():
        if safety.get(key) != expected:
            failures.append(f"SAFETY_BOUNDARY_MISMATCH:{key}")

    required_source = contract.get("source_dependency", {})
    if required_source.get("required_source") != "r55_1_report.json":
        failures.append("SOURCE_R55_1_DEPENDENCY_MISSING")
    if required_source.get("required_key") != "dataset_contract_passed" or required_source.get("required_value") is not True:
        failures.append("SOURCE_R55_1_REQUIRED_KEY_MISMATCH")

    tca_dependency = contract.get("tca_model_dependency", {})
    if tca_dependency.get("stage_4_train_candidate_builder_must_use_tca") is not True:
        failures.append("STAGE4_TCA_MODEL_DEPENDENCY_MISSING")
    if tca_dependency.get("stage_5_oos_validator_must_use_tca") is not True:
        failures.append("STAGE5_TCA_MODEL_DEPENDENCY_MISSING")
    if tca_dependency.get("gross_r_allowed_for_gate") is not False:
        failures.append("GROSS_R_GATE_ALLOWED")

    ttl = contract.get("edge_ttl_requirement", {})
    if ttl.get("ttl_days") != EDGE_TTL_REVIEW_DAYS:
        failures.append("EDGE_TTL_DAYS_NOT_30")
    if ttl.get("rolling_review_required") is not True:
        failures.append("EDGE_TTL_ROLLING_REVIEW_NOT_REQUIRED")
    if ttl.get("portfolio_assembly_allowed_without_ttl_enrollment") is not False:
        failures.append("PORTFOLIO_ASSEMBLY_ALLOWED_WITHOUT_EDGE_TTL")

    if freeze.get("generation_policy", {}).get("max_condition_feature_count") != 3:
        failures.append("MAX_FEATURE_COUNT_NOT_FROZEN_TO_3")

    if not freeze.get("generation_policy", {}).get("economic_rationale_required"):
        failures.append("ECONOMIC_RATIONALE_NOT_REQUIRED")

    if freeze.get("chronological_split_policy", {}).get("non_chronological_split_allowed") is not False:
        failures.append("RANDOM_SPLIT_NOT_REJECTED")

    if freeze.get("chronological_split_policy", {}).get("holdout_may_be_read_before_candidate_lock") is not False:
        failures.append("HOLDOUT_READ_ALLOWED_BEFORE_LOCK")

    if controls.get("selection_firewalls", {}).get("holdout_used_for_selection") is not False:
        failures.append("HOLDOUT_SELECTION_FIREWALL_FAILED")

    if controls.get("selection_firewalls", {}).get("holdout_used_for_threshold_edit") is not False:
        failures.append("OOS_THRESHOLD_EDIT_FIREWALL_FAILED")

    stage_map = {stage["stage_id"]: stage for stage in contract.get("pipeline_stages", [])}
    for stage_id in ("S1", "S2", "S3", "S4"):
        if stage_map.get(stage_id, {}).get("may_touch_holdout") is not False:
            failures.append(f"{stage_id}_MAY_TOUCH_HOLDOUT")

    if stage_map.get("S5", {}).get("may_tune_parameters") is not False:
        failures.append("S5_MAY_TUNE_PARAMETERS")

    if not freeze.get("search_space_hash", "").startswith("sha256:"):
        failures.append("SEARCH_SPACE_HASH_MISSING")

    if not contract.get("contract_hash", "").startswith("sha256:"):
        failures.append("CONTRACT_HASH_MISSING")

    return {
        "validation_status": "PASS" if not failures else "FAIL",
        "validation_passed": not failures,
        "failure_count": len(failures),
        "failures": failures,
    }


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")


def _write_bucket_csv(path: Path, buckets: Sequence[FeatureBucket]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "feature",
                "bucket_id",
                "expression",
                "economic_role",
                "allowed_directions",
                "mechanism_hint",
            ],
        )
        writer.writeheader()
        for bucket in buckets:
            row = asdict(bucket)
            row["allowed_directions"] = "|".join(bucket.allowed_directions)
            writer.writerow(row)


def _write_mechanism_csv(path: Path, mechanisms: Sequence[EconomicMechanism]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "mechanism_id",
                "description",
                "required_feature_families",
                "allowed_directions",
                "one_sentence_rationale_template",
            ],
        )
        writer.writeheader()
        for mechanism in mechanisms:
            row = asdict(mechanism)
            row["required_feature_families"] = "|".join(mechanism.required_feature_families)
            row["allowed_directions"] = "|".join(mechanism.allowed_directions)
            writer.writerow(row)


def run_auto_edge_design_contract(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    """Create the r56.0 design contract and search-space freeze artifacts."""

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    protected_files = [
        out / "r56_0_design_contract.json",
        out / "r56_0_search_space_freeze.json",
        out / "r56_0_anti_overfit_controls.json",
        out / "r56_0_report.json",
        out / "r56_0_artifact_manifest.json",
        out / "r56_0_frozen_feature_buckets.csv",
        out / "r56_0_preapproved_economic_mechanisms.csv",
    ]
    if not overwrite:
        existing = [str(path) for path in protected_files if path.exists()]
        if existing:
            return {
                "r56_0_status": "AUTO_EDGE_DISCOVERY_ENGINE_DESIGN_CONTRACT_HELD_EXISTING_OUTPUTS",
                "r56_0_decision": "RERUN_WITH_OVERWRITE_REQUIRED_NO_ACTIVATION",
                "version": VERSION,
                "r56_0_passed": False,
                "blocker_summary": ["EXISTING_OUTPUTS_PRESENT"],
                "existing_outputs": existing,
                "network_used": False,
                "paper_start_allowed": False,
                "real_order_created": False,
                "live_trading": False,
            }

    contract = design_contract()
    freeze = search_space_freeze()
    controls = anti_overfit_controls()
    validation = validate_design_contract_payload(contract, freeze, controls)

    _write_json(out / "r56_0_design_contract.json", contract)
    _write_json(out / "r56_0_search_space_freeze.json", freeze)
    _write_json(out / "r56_0_anti_overfit_controls.json", controls)
    _write_bucket_csv(out / "r56_0_frozen_feature_buckets.csv", feature_buckets())
    _write_mechanism_csv(out / "r56_0_preapproved_economic_mechanisms.csv", economic_mechanisms())

    artifact_manifest = {
        "version": VERSION,
        "created_at_utc": _utc_now(),
        "artifact_count": 7,
        "artifacts": [
            {"name": "r56_0_design_contract.json", "purpose": "Immutable AutoEdge design contract"},
            {"name": "r56_0_search_space_freeze.json", "purpose": "Frozen feature buckets and generation constraints"},
            {"name": "r56_0_anti_overfit_controls.json", "purpose": "Selection firewalls and overfit defenses"},
            {"name": "r56_0_frozen_feature_buckets.csv", "purpose": "Human-readable bucket inventory"},
            {"name": "r56_0_preapproved_economic_mechanisms.csv", "purpose": "Human-readable economic mechanism inventory"},
            {"name": "r56_0_report.json", "purpose": "Step summary report"},
            {"name": "r56_0_artifact_manifest.json", "purpose": "Artifact manifest"},
        ],
    }

    report = {
        "r56_0_status": (
            "AUTO_EDGE_DISCOVERY_ENGINE_DESIGN_CONTRACT_COMPLETED"
            if validation["validation_passed"]
            else "AUTO_EDGE_DISCOVERY_ENGINE_DESIGN_CONTRACT_FAILED"
        ),
        "r56_0_decision": (
            "AUTO_EDGE_SEARCH_SPACE_FROZEN_READY_FOR_STAGE_1_IMPLEMENTATION_NO_ACTIVATION"
            if validation["validation_passed"]
            else "AUTO_EDGE_SEARCH_SPACE_FREEZE_FAILED_REPAIR_REQUIRED_NO_ACTIVATION"
        ),
        "version": VERSION,
        "step_name": STEP_NAME,
        "design_contract_created": True,
        "search_space_frozen": True,
        "anti_overfit_controls_created": True,
        "source_r55_1_dependency_check_created": True,
        "required_source_report": contract["source_dependency"]["required_report_path"],
        "required_source_key": contract["source_dependency"]["required_key"],
        "required_source_value": contract["source_dependency"]["required_value"],
        "tca_model_dependency_created": True,
        "tca_required_in_stage_4": True,
        "tca_required_in_stage_5": True,
        "gross_r_allowed_for_gate": False,
        "edge_ttl_requirement_created": True,
        "edge_ttl_days": EDGE_TTL_REVIEW_DAYS,
        "rolling_30_day_review_required": True,
        "ttl_enrollment_required_before_portfolio_assembly": True,
        "feature_bucket_count": freeze["feature_bucket_count"],
        "eligible_feature_count": len(freeze["feature_names"]),
        "theoretical_condition_slot_count_before_direction_pruning": freeze[
            "theoretical_condition_slot_count_before_direction_pruning"
        ],
        "max_condition_feature_count": freeze["generation_policy"]["max_condition_feature_count"],
        "minimum_train_sample_count": freeze["generation_policy"]["minimum_train_sample_count"],
        "minimum_train_symbol_count": freeze["generation_policy"]["minimum_train_symbol_count"],
        "maximum_top_symbol_share": freeze["generation_policy"]["maximum_top_symbol_share"],
        "economic_rationale_required": freeze["generation_policy"]["economic_rationale_required"],
        "candidate_rule_hash_required": freeze["generation_policy"]["candidate_rule_hash_required"],
        "fdr_method": freeze["generation_policy"]["fdr_method"],
        "train_test_split": "CHRONOLOGICAL_70_30",
        "holdout_used_for_selection": False,
        "holdout_may_be_read_before_candidate_lock": False,
        "parameter_tuning_on_oos": False,
        "network_used": False,
        "public_network_requests_executed": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_created": False,
        "real_order_created": False,
        "paper_start_allowed": False,
        "live_trading": False,
        "activation_created": False,
        "xgb_retrained": False,
        "sizing_modified": False,
        "search_space_hash": freeze["search_space_hash"],
        "contract_hash": contract["contract_hash"],
        "anti_overfit_controls_hash": controls["controls_hash"],
        "validation_status": validation["validation_status"],
        "validation_failure_count": validation["failure_count"],
        "blocker_summary": validation["failures"],
        "r56_0_passed": validation["validation_passed"],
        "next_step_allowed": "r56.1_FEATURE_IMPORTANCE_SCANNER_TRAIN_ONLY_IMPLEMENTATION",
        "next_activation_allowed": False,
    }

    _write_json(out / "r56_0_report.json", report)
    _write_json(out / "r56_0_artifact_manifest.json", artifact_manifest)

    if progress:
        print(f"r56_0_output_dir={out}")
        print(f"r56_0_search_space_hash={report['search_space_hash']}")
        print(f"r56_0_theoretical_condition_slots={report['theoretical_condition_slot_count_before_direction_pruning']}")

    return report


def _print_report(report: Mapping[str, Any]) -> None:
    ordered_keys = [
        "r56_0_status",
        "r56_0_decision",
        "version",
        "design_contract_created",
        "search_space_frozen",
        "anti_overfit_controls_created",
        "source_r55_1_dependency_check_created",
        "required_source_report",
        "required_source_key",
        "required_source_value",
        "tca_model_dependency_created",
        "tca_required_in_stage_4",
        "tca_required_in_stage_5",
        "gross_r_allowed_for_gate",
        "edge_ttl_requirement_created",
        "edge_ttl_days",
        "rolling_30_day_review_required",
        "ttl_enrollment_required_before_portfolio_assembly",
        "feature_bucket_count",
        "eligible_feature_count",
        "theoretical_condition_slot_count_before_direction_pruning",
        "max_condition_feature_count",
        "minimum_train_sample_count",
        "minimum_train_symbol_count",
        "maximum_top_symbol_share",
        "economic_rationale_required",
        "candidate_rule_hash_required",
        "fdr_method",
        "train_test_split",
        "holdout_used_for_selection",
        "holdout_may_be_read_before_candidate_lock",
        "parameter_tuning_on_oos",
        "network_used",
        "public_network_requests_executed",
        "api_key_required",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "paper_order_created",
        "real_order_created",
        "paper_start_allowed",
        "live_trading",
        "activation_created",
        "xgb_retrained",
        "sizing_modified",
        "search_space_hash",
        "contract_hash",
        "anti_overfit_controls_hash",
        "validation_status",
        "validation_failure_count",
        "r56_0_passed",
        "next_step_allowed",
        "next_activation_allowed",
        "blocker_summary",
    ]
    for key in ordered_keys:
        if key in report:
            print(f"{key}={report[key]}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run r56.0 AutoEdge design contract freeze.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)

    report = run_auto_edge_design_contract(
        output_dir=Path(args.output_dir),
        overwrite=bool(args.overwrite_output or args.overwrite),
        progress=args.progress,
    )
    _print_report(report)
    return 0 if report.get("r56_0_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
