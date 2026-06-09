"""CleanFull v0.45.6.8 constants.
Exit/R:R Optimization + Integrity Audit.
Real Data Only / Virtual Trader Only / No Real Money Execution.
"""

VERSION = "CleanFull v0.45.6.8"
IMPLEMENTATION_SCOPE = "EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT_REAL_DATA_VIRTUAL_TRADER_ONLY"

STATUS_COMPLETED = "EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT_COMPLETED"
READY_DECISION = "EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT_READY_FOR_FORWARD_WALK_VALIDATION"
HELD_DECISION = "EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT_HELD_FOR_EXIT_LOGIC_REMEDIATION"

SOURCE_READY_DECISION = "PROFESSIONAL_EXIT_RR_REVIEW_READY_FOR_EXIT_OPTIMIZATION"

# Guardrails are not trading thresholds. They are integrity review requirements.
MIN_INPUT_RECORDS = 100
MIN_VIRTUAL_TRADES = 20
MAX_REVIEW_ROWS_PER_TRADE = 200
MAX_SAME_TIMESTAMP_EXIT_SHARE_PERCENT = 85.0
MAX_HARD_EXIT_SHARE_PERCENT = 60.0
MAX_CHOPPY_OVERRIDE_SHARE_PERCENT = 40.0
MIN_OPTIMIZED_PNL_IMPROVEMENT_POINTS = 0.0

# Conservative optimization variants. These do not submit orders; they replay virtual exits only.
OPTIMIZATION_VARIANTS = [
    {
        "variant_id": "BASELINE_REPLAY",
        "ev_multiplier": 1.00,
        "trail_band_multiplier": 1.00,
        "hard_exit_multiplier": 1.00,
        "time_decay_multiplier": 1.00,
        "choppy_force_exit": True,
    },
    {
        "variant_id": "STRICT_EV_PROTECTION",
        "ev_multiplier": 1.10,
        "trail_band_multiplier": 0.95,
        "hard_exit_multiplier": 1.00,
        "time_decay_multiplier": 1.10,
        "choppy_force_exit": True,
    },
    {
        "variant_id": "PROFIT_PROTECTION_TIGHT_TRAIL",
        "ev_multiplier": 1.00,
        "trail_band_multiplier": 0.80,
        "hard_exit_multiplier": 0.95,
        "time_decay_multiplier": 1.05,
        "choppy_force_exit": True,
    },
    {
        "variant_id": "BREATHING_ROOM_QUIET_STATE",
        "ev_multiplier": 0.92,
        "trail_band_multiplier": 1.15,
        "hard_exit_multiplier": 1.12,
        "time_decay_multiplier": 0.90,
        "choppy_force_exit": True,
    },
    {
        "variant_id": "DRAW_DOWN_DEFENSIVE_EXIT",
        "ev_multiplier": 1.20,
        "trail_band_multiplier": 0.85,
        "hard_exit_multiplier": 0.90,
        "time_decay_multiplier": 1.25,
        "choppy_force_exit": True,
    },
]

REQUIRED_OUTPUT_FILES = {
    "integrity_report": "exit_rr_integrity_audit.csv",
    "optimization_variants": "exit_rr_optimization_variants.csv",
    "optimized_virtual_trader": "exit_rr_optimized_virtual_trader_decisions.csv",
    "cell_attribution": "exit_rr_optimization_cell_attribution.csv",
    "comparison_summary": "exit_rr_optimization_comparison_summary.csv",
    "report": "exit_rr_optimization_integrity_report.json",
}

FORBIDDEN_RUNTIME_FLAGS = {
    "real_money_execution_enabled": False,
    "real_order_request_created": False,
    "live_trading_enabled": False,
    "api_key_required": False,
}
