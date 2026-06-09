# r48.2-r1 — Feature Drift Detector + Symbol Decision Scope Repair

## Scope

This Mega Step builds the Feature Drift Detector + Symbol Decision Scope Repair only.  It consumes public candle
features and the r48.1 regime context, then produces regime-specific drift
snapshots and diagnostics.  It does not create entries, XGBoost predictions,
orders, or runtime changes.

## Implemented from the supplied specification

- Monitored features: `log_returns`, `atr_normalized`, `volume_zscore`, `range_position`, `hurst_rolling`.
- Metrics: KL Divergence, Population Stability Index, Jensen-Shannon Divergence, and optional KS statistic helper.
- Regime-specific reference distributions per symbol/timeframe/regime.
- Frozen reference registry with conditional update guard.
- Per-feature attribution and primary drift driver.
- `DriftSnapshot` bridge for downstream modules.
- Diagnostics outputs:
  - `r48_2_drift_map.csv`
  - `r48_2_feature_drift_details.csv`
  - `r48_2_reference_registry.csv`
  - `r48_2_drift_timeline.csv`
  - `r48_2_drift_detector_report.json`

## Boundaries

- No entry signal.
- No XGBoost.
- No direct network fetch.
- No order logic.
- No runtime activation.
- No reference update during severe drift.
- No absolute price drift feature.
- No mixing references across regimes.

## Source specification excerpt

```text
.venv) PS C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2> python tools/audit_r48_1_dynamic_regime_classifier_state_stability.py
r48_1_audit_status=PASS
r48_1_audit_pass_count=36
r48_1_audit_fail_count=0
r48_1_audit_failures=[]
(.venv) PS C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2> python -m unittest tests.test_dynamic_regime_classifier_state_stability
..........
----------------------------------------------------------------------
Ran 10 tests in 6.038s

OK
(.venv) PS C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2> python -u -m data.dynamic_regime_classifier_r48_smoke --overwrite-output --progress
r48_1_status=DYNAMIC_REGIME_CLASSIFIER_STATE_STABILITY_R1_COVERAGE_BRIDGE_COMPLETED
r48_1_decision=DYNAMIC_REGIME_CLASSIFIER_READY_FOR_FEATURE_DRIFT_REVIEW
version=0.45.7.48-r48.1-r1
source_r48_0_report_loaded=True
source_r48_0_passed=True
symbols_processed=9
avg_flip_rate=3.046595
high_confidence_pct=74.603174
avg_confidence=0.87392
mtf_agreement_avg=0.824427
next_feature_drift_detector_allowed=True
r48_1_passed=True
blocker_summary=[]
output_dir=memory\dynamic_regime_classifier_state_stability
r48_1_report_path=memory\dynamic_regime_classifier_state_stability\r48_1_regime_classifier_report.json
(.venv) PS C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2> python tools/audit_clean_full_project.py
ALSULTANBOT_CLEAN_FULL_PROJECT_AUDIT
overall_status=PASS
pass_count=678
fail_count=0
[PASS] REQUIRED_FILE :: app.py
[PASS] REQUIRED_FILE :: config/settings.json
[PASS] REQUIRED_FILE :: config/module_registry.json
[PASS] REQUIRED_FILE :: core/canonical_contracts.py
[PASS] REQUIRED_FILE :: core/governance.py
[PASS] REQUIRED_FILE :: data/csv_loader.py
[PASS] REQUIRED_FILE :: data/condition_labeler.py
[PASS] REQUIRED_FILE :: strategy/condition_gates.py
[PASS] REQUIRED_FILE :: exit/models.py
[PASS] REQUIRED_FILE :: risk/research_risk.py
[PASS] REQUIRED_FILE :: orchestrator/research_pipeline.py
[PASS] REQUIRED_FILE :: execution/noop_execution.py
[PASS] REQUIRED_FILE :: scanner/noop_scanner.py
[PASS] REQUIRED_FILE :: monitoring/diagnostics.py
[PASS] REQUIRED_FILE :: docs/ARCHITECTURE.md
[PASS] REQUIRED_FILE :: docs/CANONICAL_CONTRACTS.md
[PASS] REQUIRED_FILE :: docs/GOVERNANCE.md
[PASS] REQUIRED_FILE :: docs/MIGRATION_FROM_LEGACY.md
[PASS] VERSION_SYNC :: 0.45.4.2
[PASS] CANONICAL_CONDITIONS :: ['BREAKOUT_BUILDUP', 'CHAOS_OR_UNCLEAR', 'CONFIRMED_RANGE', 'TREND_CONTINUATION']
[PASS] CANONICAL_FEE_20_BPS :: 20.0
[PASS] GOVERNANCE_TRUE::design_only :: True
[PASS] GOVERNANCE_TRUE::research_diagnostic_only :: True
[PASS] GOVERNANCE_FALSE::runtime_enabled :: False
[PASS] GOVERNANCE_FALSE::network_used :: False
[PASS] GOVERNANCE_FALSE::public_network_requests_executed :: False
[PASS] GOVERNANCE_FALSE::api_key_required :: False
[PASS] GOVERNANCE_FALSE::api_key_input_allowed :: False
[PASS] GOVERNANCE_FALSE::private_endpoints_allowed :: False
[PASS] GOVERNANCE_FALSE::signed_requests_allowed :: False
[PASS] GOVERNANCE_FALSE::account_route_allowed :: False
[PASS] GOVERNANCE_FALSE::execution_route_allowed :: False
[PASS] GOVERNANCE_FALSE::withdrawal_route_allowed :: False
[PASS] GOVERNANCE_FALSE::real_order_request_created :: False
[PASS] GOVERNANCE_FALSE::real_order_submitted :: False
[PASS] GOVERNANCE_FALSE::paper_order_request_created :: False
[PASS] GOVERNANCE_FALSE::paper_order_fill_created :: False
[PASS] GOVERNANCE_FALSE::live_trading_enabled :: False
[PASS] GOVERNANCE_FALSE::ml_introduced :: Fals
```


r48.2-r1 repair note: symbol-level halt/reduce decisions use CURRENT_REGIME_ONLY while diagnostics still build the full symbol/timeframe/regime drift map.
