r49.0-r1 — Institutional Cost-Drag + OESM Strict Completion
No Proxy Pass / No Silent Fallback / No Runtime / No Orders / No Paper Start

Apply package contents at project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run:

python tools\audit_r49_0_r1_execution_friction_alignment_strict.py
python -m unittest tests.test_execution_friction_alignment_r49_strict
python -u -m data.execution_friction_alignment_r49_strict_diagnostic --overwrite-output --progress

Default required inputs:

memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv
memory\institutional_l2_ofi_review\r49_l2_ofi_liquidity_snapshot.csv
memory\institutional_tca_review\r49_tca_cost_model.csv
memory\institutional_dynamic_sizing_review\r49_dynamic_sizing_input.csv

Optional explicit inputs:

python -u -m data.execution_friction_alignment_r49_strict_diagnostic `
  --candidates-input memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv `
  --l2-ofi-input memory\institutional_l2_ofi_review\r49_l2_ofi_liquidity_snapshot.csv `
  --tca-input memory\institutional_tca_review\r49_tca_cost_model.csv `
  --dynamic-sizing-input memory\institutional_dynamic_sizing_review\r49_dynamic_sizing_input.csv `
  --overwrite-output --progress

After running, send:

Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_execution_friction_alignment_report.json
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_preflight_gate_results.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_edge_decay_simulator.csv -TotalCount 50
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_cost_component_attribution.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_stop_risk_cost_contract.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_oesm_state_transition_table.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_oesm_partial_fill_contract.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_ledger_reconciliation_contract.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_rate_limit_priority_contract.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_margin_funding_health_contract.csv
Get-Content memory\execution_friction_alignment_r49_strict\r49_0_r1_execution_friction_alignment_contract_audit.csv

Expected strict behaviour:
If L2/OFI, TCA, or Dynamic Sizing artifact is missing, the step must be BLOCKED, not passed.
