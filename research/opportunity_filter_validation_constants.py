from __future__ import annotations

VERSION = "CleanFull v0.45.6.1-r1"
IMPLEMENTATION_SCOPE = "OPPORTUNITY_FILTER_VALIDATION_THRESHOLD_CALIBRATION_REAL_DATA_VIRTUAL_TRADER_ONLY"

BASE_READY_DECISION = "INTRADAY_OPPORTUNITY_SCORING_READY_FOR_FILTER_VALIDATION_REVIEW"
STATUS_COMPLETED = "OPPORTUNITY_FILTER_VALIDATION_COMPLETED"
DECISION_READY = "OPPORTUNITY_FILTER_VALIDATION_READY_FOR_AI_ADVISORY_REVIEW"
DECISION_HELD = "OPPORTUNITY_FILTER_VALIDATION_HELD_FOR_SCORING_RECALIBRATION"

APPROVED = "OPPORTUNITY_VIRTUAL_CANDIDATE_APPROVED"
REJECTED = "OPPORTUNITY_FILTER_THRESHOLD_REJECTED"
SELECTOR_REJECTED = "OPPORTUNITY_SELECTOR_REJECTED"
KILL_SWITCH_REJECTED = "OPPORTUNITY_KILL_SWITCH_REJECTED"

OUTPUT_FILENAMES = {
    "threshold_sweep": "opportunity_filter_threshold_sweep.csv",
    "score_band_attribution": "opportunity_score_band_attribution.csv",
    "calibrated_decisions": "calibrated_opportunity_filter_decisions.csv",
    "calibrated_virtual_trader": "calibrated_opportunity_virtual_trader_decisions.csv",
    "filter_quality_summary": "opportunity_filter_quality_summary.csv",
    "report": "opportunity_filter_validation_report.json",
}

# Deterministic threshold grid. No optimizer, no random search.
OPPORTUNITY_SCORE_THRESHOLDS = [55.0, 60.0, 65.0, 70.0, 75.0, 80.0, 85.0]
FALSE_ENTRY_RISK_CAPS = [45.0, 50.0, 55.0, 60.0]
REWARD_RISK_MINIMUMS = [45.0, 50.0, 55.0, 60.0]
TIMING_QUALITY_MINIMUMS = [40.0, 45.0, 50.0, 55.0]

MIN_VIRTUAL_ENTERS_FOR_READY = 20
MAX_APPROVED_SHARE_FOR_READY = 0.50
MIN_IMPROVEMENT_POINTS_FOR_READY = 0.0

# Calibration selection guard: do not select a flat/no-trade threshold as the best configuration.
MIN_VIRTUAL_ENTERS_FOR_SELECTION = 20
MIN_APPROVED_OPPORTUNITIES_FOR_SELECTION = 20
