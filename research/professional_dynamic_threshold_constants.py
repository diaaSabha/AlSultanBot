"""CleanFull v0.45.6.6-r1 Professional Dynamic Threshold constants.

Manual values here are optimizer guardrails/search spaces only.
They are not used as fixed trading thresholds.
"""

VERSION = "CleanFull v0.45.6.6-r1"
IMPLEMENTATION_SCOPE = "PROFESSIONAL_DYNAMIC_THRESHOLD_ENGINE_AI_LEARNED_K_OPTIMIZED_WEIGHTS_VOLATILITY_AI_EQUITY_FEEDBACK_VIRTUAL_TRADER_ONLY"

REQUIRED_INPUT_FILES = {
    "timeline": "market_state_timeline.csv",
    "features": "market_state_features.csv",
    "opportunity_decisions": "intraday_opportunity_decisions.csv",
    "opportunity_virtual_trader": "intraday_opportunity_virtual_trader_decisions.csv",
    "edge_virtual_trader": "strategy_state_disabled_virtual_trader_decisions.csv",
}

TARGET_STATES = [
    "QUIET_BULL",
    "VOLATILE_BULL",
    "QUIET_BEAR",
    "VOLATILE_BEAR",
    "QUIET_RANGE",
    "CHOPPY_RANDOM_WALK",
]

CHOPPY_KILL_SWITCH_STATE = "CHOPPY_RANDOM_WALK"

# Optimizer guardrails/search spaces only; final values are learned/selected from data.
K_SEARCH_GRID = [0.70, 0.85, 1.00, 1.15, 1.30, 1.50, 1.75, 2.00, 2.35, 2.70, 3.10]
CONFIDENCE_SEARCH_GRID = [0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
MIN_FINAL_THRESHOLD = 0.50
MAX_FINAL_THRESHOLD = 0.97
MIN_TRADE_COUNT_TOTAL = 30
MIN_TRADE_COUNT_PER_CELL_FOR_LEARNING = 8
TRAIN_FRACTION = 0.70

# Candidate weight sets; the selected set is optimized on validation data, not manually chosen.
WEIGHT_SEARCH_GRID = [
    {"volatility": 0.04, "z_score": 0.02, "drawdown_alpha": 0.12, "false_entry": 0.03, "reward_risk": 0.02, "timing": 0.01},
    {"volatility": 0.06, "z_score": 0.03, "drawdown_alpha": 0.18, "false_entry": 0.05, "reward_risk": 0.03, "timing": 0.02},
    {"volatility": 0.08, "z_score": 0.04, "drawdown_alpha": 0.25, "false_entry": 0.06, "reward_risk": 0.04, "timing": 0.03},
    {"volatility": 0.10, "z_score": 0.05, "drawdown_alpha": 0.35, "false_entry": 0.08, "reward_risk": 0.05, "timing": 0.04},
    {"volatility": 0.12, "z_score": 0.06, "drawdown_alpha": 0.45, "false_entry": 0.10, "reward_risk": 0.06, "timing": 0.05},
]

OUTPUT_FILES = {
    "ai_learned_k": "professional_dynamic_threshold_ai_learned_k.csv",
    "optimized_weights": "professional_dynamic_threshold_optimized_weights.csv",
    "thresholds": "professional_dynamic_thresholds.csv",
    "decisions": "professional_dynamic_threshold_decisions.csv",
    "virtual_trader": "professional_dynamic_threshold_virtual_trader_decisions.csv",
    "equity_feedback": "professional_dynamic_threshold_equity_feedback.csv",
    "comparison": "professional_dynamic_threshold_comparison_summary.csv",
    "report": "professional_dynamic_threshold_report.json",
}
