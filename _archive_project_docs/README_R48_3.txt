AlSultanBot Mega Step r48.3 — No-Trade Intelligence Core
=========================================================

Apply this ZIP over the approved local project after r48.2-r1.

Run:

python tools/audit_r48_3_no_trade_intelligence_core.py
python -m unittest tests.test_no_trade_intelligence_core
python -u -m data.no_trade_intelligence_r48_smoke --overwrite-output --progress
python tools/audit_clean_full_project.py
python -m unittest discover -s tests

Expected smoke summary:

r48_3_status=NO_TRADE_INTELLIGENCE_CORE_COMPLETED
r48_3_decision=NO_TRADE_INTELLIGENCE_READY_FOR_ADAPTIVE_ENTRY_MTF_REVIEW
version=0.45.7.48-r48.3
source_r48_2_report_loaded=True
source_r48_2_passed=True
reason_taxonomy_coverage_passed=True
gate_layer_coverage_passed=True
next_adaptive_entry_mtf_allowed=True
entry_signal_created=False
xgboost_created=False
sizing_created=False
order_created=False
activation_created=False
r48_3_passed=True
blocker_summary=[]
