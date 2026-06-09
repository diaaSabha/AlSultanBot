r49.2 — Institutional TCA Cost Model Builder

Purpose:
Build a strict institutional Transaction Cost Analysis source artifact for r49.0-r1 Cost-Drag.

Run:
cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2
python tools\audit_r49_2_institutional_tca_cost_model_builder.py
python -m unittest tests.test_institutional_tca_cost_model_builder_r49
python -u -m data.institutional_tca_cost_model_builder_r49 --overwrite-output --progress

Optional full TCA with fills:
python -u -m data.institutional_tca_cost_model_builder_r49 --fills-input memory\institutional_oesm_review\r49_oesm_execution_fills.csv --overwrite-output --progress

Read outputs:
Get-Content memory\institutional_tca_review\r49_2_tca_cost_model_report.json
Get-Content memory\institutional_tca_review\r49_tca_cost_model.csv -TotalCount 30
Get-Content memory\institutional_tca_review\r49_2_pre_trade_predictive_costs.csv -TotalCount 30
Get-Content memory\institutional_tca_review\r49_2_post_trade_is_decomposition.csv -TotalCount 30
Get-Content memory\institutional_tca_review\r49_2_adaptive_calibration_review.csv -TotalCount 30
Get-Content memory\institutional_tca_review\r49_2_pre_trade_cost_curves.csv -TotalCount 50
Get-Content memory\institutional_tca_review\r49_2_tca_feed_contract.csv
Get-Content memory\institutional_tca_review\r49_2_tca_contract_audit.csv

Governance:
No private endpoints, no signed requests, no orders, no paper start, no runtime publish, no proxy pass.
