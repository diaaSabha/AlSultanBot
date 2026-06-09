Mega Step r48.2-r1 — Feature Drift Detector + Symbol Decision Scope Repair

Apply this ZIP on top of the locally approved r48.1-r1 project.

PowerShell commands:

python tools/audit_r48_2_feature_drift_detector.py
python -m unittest tests.test_feature_drift_detector
python -u -m data.feature_drift_detector_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

Expected smoke highlights:

r48_2_status=FEATURE_DRIFT_DETECTOR_COMPLETED
r48_2_decision=FEATURE_DRIFT_DETECTOR_READY_FOR_NO_TRADE_INTELLIGENCE_REVIEW
source_r48_1_report_loaded=True
source_r48_1_passed=True
symbols_evaluated=9
references_built=108
reference_build_coverage_percent=100.0
snapshot_bridge_valid=True
no_update_during_severe=True
next_no_trade_intelligence_allowed=True
r48_2_passed=True
blocker_summary=[]


r48.2-r1 repair note: symbol-level halt/reduce decisions use CURRENT_REGIME_ONLY while diagnostics still build the full symbol/timeframe/regime drift map.
