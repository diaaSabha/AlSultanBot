from __future__ import annotations

VERSION = "CleanFull v0.45.6.0-r2"
IMPLEMENTATION_SCOPE = "INTRADAY_OPPORTUNITY_SCORING_ENGINE_REAL_DATA_VIRTUAL_TRADER_ONLY"

DECISION_APPROVED = "OPPORTUNITY_VIRTUAL_CANDIDATE_APPROVED"
DECISION_REJECTED = "OPPORTUNITY_SCORE_REJECTED"
DECISION_KILL_SWITCH = "OPPORTUNITY_KILL_SWITCH_REJECTED"
DECISION_SELECTOR_REJECTED = "OPPORTUNITY_SELECTOR_REJECTED"

STRATEGY_SCORE_MINIMUMS = {
    "TREND_FOLLOWING_LONG": 62.0,
    "BREAKOUT_MOMENTUM_LONG": 66.0,
    "SHORT_TREND_FOLLOWING": 62.0,
    "PANIC_SHORT_DEFENSE": 70.0,
    "MEAN_REVERSION": 58.0,
    "NONE": 999.0,
}

STATE_SCORE_MULTIPLIERS = {
    "QUIET_BULL": 1.00,
    "VOLATILE_BULL": 0.92,
    "QUIET_BEAR": 0.95,
    "VOLATILE_BEAR": 0.80,
    "QUIET_RANGE": 0.96,
    "CHOPPY_RANDOM_WALK": 0.00,
}

OUTPUT_FILENAMES = {
    "opportunity_scores": "intraday_opportunity_scores.csv",
    "opportunity_decisions": "intraday_opportunity_decisions.csv",
    "opportunity_virtual_trader": "intraday_opportunity_virtual_trader_decisions.csv",
    "quality_summary": "intraday_opportunity_quality_summary.csv",
    "report": "intraday_opportunity_scoring_report.json",
}
