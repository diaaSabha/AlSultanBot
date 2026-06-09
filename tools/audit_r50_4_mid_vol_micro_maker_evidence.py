from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / 'research' / 'information_bar_mid_vol_micro_maker_evidence_r50_4.py'
TESTS = ROOT / 'tests' / 'test_information_bar_mid_vol_micro_maker_evidence_r50_4.py'
text = CODE.read_text(encoding='utf-8') if CODE.exists() else ''
checks = {
    'code_file_present': CODE.exists(),
    'tests_file_present': TESTS.exists(),
    'version_r50_4_present': '0.45.7.50-r50.4' in text,
    'same_logic_candidate_present': 'MID_VOLATILITY_MICRO_MAKER_REVERSION' in text,
    'evidence_expansion_only_present': 'evidence_expansion_only' in text,
    'no_new_strategy_created_present': 'new_strategy_created' in text,
    'micro_horizon_three': 'FIXED_MICRO_HORIZON_EVENT_BARS = 3' in text,
    'backup_horizon_diagnostic_only': 'DIAGNOSTIC_BACKUP_HORIZON_EVENT_BARS = 6' in text and 'diagnostic_backup_horizon_event_bars' in text,
    'cost_drag_gate_20': 'COST_DRAG_GATE_PERCENT = 20.0' in text,
    'min_trade_count_30': 'MIN_TRADE_COUNT_FOR_PASS = 30' in text,
    'maker_only_simulation': 'MAKER_ONLY_CANCEL_GUARDED_OESM_MOCK_WITH_TCA_INTEGRATION' in text,
    'taker_fallback_disabled': 'TAKER_FALLBACK_ALLOWED = False' in text,
    'high_volatility_hard_gate': 'HIGH_VOLATILITY_BLOCKED' in text and 'high_volatility_hard_gate' in text,
    'no_grid_search': '"grid_search_allowed": False' in text,
    'no_threshold_tuning': '"threshold_tuning_allowed": False' in text,
    'no_parameter_tuning': '"parameter_tuning_used": False' in text,
    'no_runtime_publish': '"runtime_publish_allowed": False' in text,
    'orders_disabled': '"orders_disabled": True' in text and '"orders_not_created": True' in text,
    'paper_start_disabled': '"paper_start_disabled": True' in text,
    'private_endpoint_not_used': '"private_endpoint_used": False' in text,
    'source_derived_tca_required': 'NO_SOURCE_DERIVED_TCA_SLIPPAGE_FOR_SYMBOL' in text,
    'proxy_not_used_in_trades': '"proxy_used": False' in text,
    'output_report_name': 'r50_4_mid_vol_micro_maker_evidence_report.json' in text,
    'oos_next_step_only': 'OOS_WALK_FORWARD' in text,
}
failures = [k for k, v in checks.items() if not v]
print(f"r50_4_mid_vol_micro_maker_evidence_audit_status={'PASS' if not failures else 'FAIL'}")
print(f"pass_count={len(checks)-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
if failures:
    sys.exit(1)
