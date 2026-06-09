r49.4-r2 — Learned Alpha Weight Matrix Builder
No Static Weights / No Runtime / No Orders / No Paper Start

Install by extracting into project root:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Commands:
python tools\audit_r49_4_r2_learned_alpha_weight_matrix_builder.py
python -m unittest tests.test_learned_alpha_weight_matrix_builder_r49_r2
python -u -m data.learned_alpha_weight_matrix_builder_r49_r2 --overwrite-output --progress

Review outputs:
Get-Content memory\institutional_alpha_weights\r49_4_r2_learned_alpha_weight_matrix_report.json
Get-Content memory\institutional_alpha_weights\r49_learned_weight_matrix.jsonl -TotalCount 10
Get-Content memory\institutional_alpha_trigger_review\r49_alpha_weight_matrix.csv
Get-Content memory\institutional_alpha_weights\r49_4_r2_alpha_learning_observations.csv -TotalCount 30
Get-Content memory\institutional_alpha_weights\r49_4_r2_online_learning_attribution.csv -TotalCount 30
Get-Content memory\institutional_alpha_weights\r49_4_r2_regularization_pruning_events.csv
Get-Content memory\institutional_alpha_weights\r49_4_r2_alpha_weight_source_status.csv
Get-Content memory\institutional_alpha_weights\r49_4_r2_alpha_weight_contract_audit.csv
