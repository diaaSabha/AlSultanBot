from __future__ import annotations

VERSION = "CleanFull v0.45.6.5"
IMPLEMENTATION_SCOPE = "EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION_REAL_DATA_VIRTUAL_TRADER_ONLY"
STATUS_COMPLETED = "EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION_COMPLETED"
DECISION_READY = "EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION_READY_FOR_EXIT_RR_OPTIMIZATION_REVIEW"
DECISION_HELD = "EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION_HELD_FOR_THRESHOLD_RECALIBRATION"
SOURCE_READY_DECISION = "EXPANDED_REPLAY_COVERAGE_READY_FOR_DYNAMIC_THRESHOLD_REVALIDATION"
OPPORTUNITY_READY_DECISION = "INTRADAY_OPPORTUNITY_SCORING_READY_FOR_FILTER_VALIDATION_REVIEW"
EDGE_READY_DECISIONS = {
    "STRATEGY_STATE_EDGE_ATTRIBUTION_READY_FOR_DISABLE_MATRIX_REVALIDATION",
    "STRATEGY_STATE_EDGE_ATTRIBUTION_HELD_FOR_STRATEGY_STATE_REDESIGN",
}

CELL_KEYS = ["engine_market_state", "selected_strategy", "symbol", "timeframe"]
APPROVED = "OPPORTUNITY_VIRTUAL_CANDIDATE_APPROVED"
REJECTED = "DYNAMIC_THRESHOLD_REJECTED"
DISABLED_REJECTED = "DYNAMIC_CELL_DISABLED_REJECTED"
SELECTOR_REJECTED = "DYNAMIC_SELECTOR_REJECTED"
KILL_SWITCH_REJECTED = "DYNAMIC_KILL_SWITCH_REJECTED"
BLOCKED_STATES = {"CHOPPY_RANDOM_WALK"}

# Manual numbers are guardrails only. The actual threshold is selected from cell performance.
manual_thresholds_used_for_trading = False
manual_values_used_as_guardrails_only = True
dynamic_threshold_computation_enabled = True
regime_aware_thresholds_enabled = True
expanded_replay_required = True
virtual_trader_only = True

MIN_CELL_EXITS_FOR_DYNAMIC_SELECTION = 10
MIN_GLOBAL_ENTER_COUNT_FOR_READY = 50
MIN_IMPROVEMENT_VS_OPPORTUNITY_FOR_READY = 0.0
MAX_ALLOWED_EDGE_UNDERPERFORMANCE_POINTS = 0.0
MIN_ENABLED_CELL_COUNT_FOR_READY = 1

GUARDRAILS = {
    "minimum_opportunity_threshold": 40.0,
    "maximum_opportunity_threshold": 95.0,
    "minimum_false_entry_cap": 20.0,
    "maximum_false_entry_cap": 70.0,
    "minimum_reward_risk_floor": 35.0,
    "maximum_reward_risk_floor": 90.0,
    "minimum_timing_quality_floor": 35.0,
    "maximum_timing_quality_floor": 90.0,
}

OUTPUT_FILENAMES = {
    "dynamic_threshold_matrix": "expanded_dynamic_threshold_matrix.csv",
    "score_band_performance": "expanded_score_band_performance_by_regime.csv",
    "cell_attribution": "expanded_dynamic_threshold_cell_attribution.csv",
    "dynamic_decisions": "expanded_dynamic_threshold_decisions.csv",
    "dynamic_virtual": "expanded_dynamic_threshold_virtual_trader_decisions.csv",
    "comparison_summary": "expanded_dynamic_threshold_comparison_summary.csv",
    "report": "expanded_dynamic_threshold_revalidation_report.json",
}
