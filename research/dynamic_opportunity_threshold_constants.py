from __future__ import annotations

VERSION = "CleanFull v0.45.6.2"
IMPLEMENTATION_SCOPE = "REGIME_AWARE_DYNAMIC_OPPORTUNITY_THRESHOLD_ENGINE_VIRTUAL_TRADER_ONLY"
STATUS_COMPLETED = "DYNAMIC_OPPORTUNITY_THRESHOLD_ENGINE_COMPLETED"
DECISION_READY = "DYNAMIC_OPPORTUNITY_THRESHOLD_ENGINE_READY_FOR_AI_FALSE_ENTRY_REVIEW"
DECISION_HELD = "DYNAMIC_OPPORTUNITY_THRESHOLD_ENGINE_HELD_FOR_DYNAMIC_THRESHOLD_RECALIBRATION"
SOURCE_READY_DECISION = "INTRADAY_OPPORTUNITY_SCORING_READY_FOR_FILTER_VALIDATION_REVIEW"

APPROVED = "OPPORTUNITY_VIRTUAL_CANDIDATE_APPROVED"
REJECTED = "DYNAMIC_THRESHOLD_REJECTED"
SELECTOR_REJECTED = "OPPORTUNITY_SELECTOR_REJECTED"
KILL_SWITCH_REJECTED = "OPPORTUNITY_KILL_SWITCH_REJECTED"

BLOCKED_STATES = {"CHOPPY_RANDOM_WALK"}
MIN_TRADE_COUNT_PER_CELL = 8
MIN_TRADE_COUNT_GLOBAL = 25
MIN_CELL_RECORD_COUNT = 20
MIN_CELLS_WITH_TRADES_FOR_READY = 1
MIN_IMPROVEMENT_POINTS_FOR_READY = 0.0
MIN_POSITIVE_CELL_SHARE_FOR_READY = 0.40
MAX_APPROVED_SHARE_FOR_READY = 0.55

# Guardrails only. The actual operational threshold is computed by cell performance.
GUARDRAILS = {
    "minimum_opportunity_threshold": 50.0,
    "maximum_opportunity_threshold": 92.0,
    "minimum_false_entry_cap": 25.0,
    "maximum_false_entry_cap": 65.0,
    "minimum_reward_risk": 30.0,
    "maximum_reward_risk": 75.0,
    "minimum_timing_quality": 30.0,
    "maximum_timing_quality": 75.0,
}

SCORE_BANDS = [(0, 50), (50, 55), (55, 60), (60, 65), (65, 70), (70, 75), (75, 80), (80, 85), (85, 90), (90, 101)]
ROLLING_PERFORMANCE_WINDOWS = [50, 100, 250]

OUTPUT_FILENAMES = {
    "threshold_matrix": "dynamic_threshold_matrix.csv",
    "score_band_performance": "score_band_performance_by_regime.csv",
    "attribution": "strategy_state_threshold_attribution.csv",
    "decisions": "dynamic_threshold_decisions.csv",
    "virtual": "dynamic_threshold_virtual_trader_decisions.csv",
    "report": "dynamic_threshold_validation_report.json",
}
