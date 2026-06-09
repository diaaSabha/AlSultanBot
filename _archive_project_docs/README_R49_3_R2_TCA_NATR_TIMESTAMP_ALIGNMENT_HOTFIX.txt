AlSultanBot r49.3-r2 — TCA + NATR Timestamp Source Alignment Hotfix
No Proxy Pass / No Runtime / No Orders / No Paper Start

Apply this package at:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Commands:

cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

python tools\audit_r49_3_r2_tca_natr_timestamp_alignment_hotfix.py

python -m unittest tests.test_tca_natr_timestamp_alignment_hotfix_r49

python -u -m data.tca_natr_timestamp_alignment_hotfix_r49 --overwrite-output --progress

Expected outputs:

memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_alignment_report.json
memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_alignment_source_status.csv
memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_lineage.csv
memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_alignment_contract_audit.csv

Canonical files updated when --overwrite-output is used:

memory\institutional_tca_review\r49_tca_cost_model.csv
memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv

After running, send:

Get-Content memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_alignment_report.json
Get-Content memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_alignment_source_status.csv
Get-Content memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_lineage.csv -TotalCount 30
Get-Content memory\institutional_timestamp_alignment_r49\r49_3_r2_timestamp_alignment_contract_audit.csv
Get-Content memory\institutional_tca_review\r49_tca_cost_model.csv -TotalCount 10
Get-Content memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv -TotalCount 10

Then rerun r49.3-r1:

python -u -m data.dynamic_sizing_input_contract_builder_r49_r1 --overwrite-output --progress
