AlSultanBot Mega Step r49.3 — Dynamic Sizing Input Contract Builder

Purpose:
Build immutable, cryptographically sealed SizingInputContract_v1 payloads for the future Dynamic Sizing Engine.
This step is review-only and does not calculate position size, create orders, start paper trading, or publish runtime parameters.

Required source artifacts:
1) memory\institutional_alpha_trigger_review\r49_alpha_trigger_snapshot.csv
2) memory\institutional_portfolio_state_review\r49_portfolio_state.csv
3) memory\institutional_atr_geometry_on_extended_information_bars\r48_9_r9_r1_extended_information_bar_geometry_candidates.csv
4) memory\institutional_l2_ofi_review\r49_l2_ofi_liquidity_snapshot.csv
5) memory\institutional_tca_review\r49_tca_cost_model.csv

Optional:
memory\institutional_portfolio_state_review\r49_open_positions_risk.csv

Install/copy package into:
C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2

Run:
python tools\audit_r49_3_dynamic_sizing_input_contract_builder.py
python -m unittest tests.test_dynamic_sizing_input_contract_builder_r49
python -u -m data.dynamic_sizing_input_contract_builder_r49 --overwrite-output --progress

Inspect:
Get-Content memory\institutional_dynamic_sizing_review\r49_3_dynamic_sizing_input_contract_report.json
Get-Content memory\institutional_dynamic_sizing_review\r49_dynamic_sizing_input.csv -TotalCount 30
Get-Content memory\institutional_dynamic_sizing_review\r49_3_rejection_gates.csv -TotalCount 30
Get-Content memory\institutional_dynamic_sizing_review\r49_3_input_quality_review.csv -TotalCount 30
Get-Content memory\institutional_dynamic_sizing_review\r49_3_source_status.csv
Get-Content memory\institutional_dynamic_sizing_review\r49_3_dynamic_sizing_input_contract_audit.csv

Strict behavior:
- Missing Alpha/Portfolio/L2/TCA/NATR source = BLOCKED
- Timestamp desync over 20 ms = REJECTED
- Available risk capacity <= 0 = REJECTED
- IQR below threshold = REJECTED
- Any proxy source = REJECTED
- Accepted rows are immutable and cryptographically sealed

Governance remains locked:
No private endpoints, no signed requests, no account endpoints, no order endpoints, no orders, no paper start, no live trading, no runtime publish.
