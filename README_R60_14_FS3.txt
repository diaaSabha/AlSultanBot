# r60.14-FS3 — r59 Test-Contract Compatibility Repair

Purpose:
- Replace only these r59 compatibility modules:
  - data/dynamic_regime_detector_r59_0.py
  - data/regime_stability_guard_r59_0.py
  - data/adaptive_edge_router_r59_0.py
  - data/bull_entry_timing_r59_0_r9.py

This patch is based on the uploaded r59 test-contract snapshot.

It does NOT touch:
- r60.14
- r60.13-r2 exit engine baseline
- paper observation logic
- order/private/signed/live paths

Run:
python -m unittest tests.test_dynamic_regime_detector_r59_0 tests.test_regime_stability_guard_r59_0 tests.test_adaptive_edge_router_r59_0 tests.test_edge_catalog_branded_dashboard_r59_0_r3 tests.test_regime_correct_edge3_router_r59_0_r6 tests.test_regime_evidence_bridge_r59_0_r8 tests.test_bull_entry_timing_gate_r59_0_r9 tests.test_bull_entry_timing_activation_guard_r59_0_r9b tests.test_cost_aware_observation_exit_gate_r59_0_r4 tests.test_regime_gated_runner_v2_r59_0

Then, if targeted passes:
python -m unittest discover -s tests
