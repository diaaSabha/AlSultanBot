AlSultanBot r49.3-r1 — Dynamic Sizing Input Contract Timestamp Coherence Hardening
No Proxy Pass / No Runtime / No Orders / No Paper Start

Apply this package at:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Commands:

cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

python tools\audit_r49_3_r1_dynamic_sizing_input_contract_timestamp_hardening.py

python -m unittest tests.test_dynamic_sizing_input_contract_builder_r49_r1

python -u -m data.dynamic_sizing_input_contract_builder_r49_r1 --overwrite-output --progress

Expected current behavior:
- If r49_tca_cost_model.csv lacks tca_event_time_ms, the run blocks.
- If r9 geometry candidates lack natr_source_event_time_ms, the run blocks.
- This is correct. No proxy pass and no silent timestamp fallback are allowed.

Outputs:

memory\institutional_dynamic_sizing_review\r49_3_r1_dynamic_sizing_input_contract_report.json
memory\institutional_dynamic_sizing_review\r49_dynamic_sizing_input.csv
memory\institutional_dynamic_sizing_review\r49_3_r1_rejection_gates.csv
memory\institutional_dynamic_sizing_review\r49_3_r1_input_quality_review.csv
memory\institutional_dynamic_sizing_review\r49_3_r1_source_status.csv
memory\institutional_dynamic_sizing_review\r49_3_r1_dynamic_sizing_input_contract_audit.csv

After running, send:

Get-Content memory\institutional_dynamic_sizing_review\r49_3_r1_dynamic_sizing_input_contract_report.json
Get-Content memory\institutional_dynamic_sizing_review\r49_dynamic_sizing_input.csv -TotalCount 30
Get-Content memory\institutional_dynamic_sizing_review\r49_3_r1_rejection_gates.csv -TotalCount 30
Get-Content memory\institutional_dynamic_sizing_review\r49_3_r1_input_quality_review.csv -TotalCount 30
Get-Content memory\institutional_dynamic_sizing_review\r49_3_r1_source_status.csv
Get-Content memory\institutional_dynamic_sizing_review\r49_3_r1_dynamic_sizing_input_contract_audit.csv
