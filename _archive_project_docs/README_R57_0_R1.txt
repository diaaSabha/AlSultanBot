AlSultanBot r57.0-r1 — LONG Counter-Edge Source Bridge + Search Gate Repair
Version: 0.45.7.57-r57.0-r1

Install from project root:
  Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_0_r1_LONG_CounterEdge_Source_Bridge_Repair_Package.zip" -DestinationPath . -Force

Run:
  python tools/audit_r57_0_r1_long_counter_edge_source_bridge_repair.py
  python -m unittest tests.test_autoedge_long_counter_edge_discovery_r57_0_r1
  python -u -m data.autoedge_long_counter_edge_discovery_r57_0_r1 --overwrite --progress
  python -m unittest discover -s tests

Safety:
  No API keys, no private endpoints, no signed requests, no orders, no live trading, no runtime activation.

Important fields:
  source_bridge_repair_passed=
  source_short_delta_exposure_detected=
  source_long_counter_edge_required=
  search_gate_repair_passed=
  selected_train_candidate_count=
  holdout_validated_candidate_count=
  long_counter_edge_candidate_found=
  r57_0_r1_decision=
  r57_0_r1_passed=
  blocker_summary=
