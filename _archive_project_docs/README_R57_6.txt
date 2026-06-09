AlSultanBot r57.6 — LONG/SHORT Portfolio Integration Contract Review
Version: 0.45.7.57-r57.6

Install from project root:

cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2
.\.venv\Scripts\Activate.ps1

Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_6_LONG_SHORT_Portfolio_Integration_Contract_Review_Package.zip" -DestinationPath . -Force

Run:

python tools/audit_r57_6_long_short_portfolio_integration_contract_review.py
python -m unittest tests.test_autoedge_long_short_portfolio_integration_contract_review_r57_6
python -u -m data.autoedge_long_short_portfolio_integration_contract_review_r57_6 --overwrite --progress
python -m unittest discover -s tests

Expected key fields:

r57_6_decision=
source_r57_5_passed=
source_shadow_observation_passed=
portfolio_edge_count=
short_edge_count=
long_edge_count=
integration_contract_created=
portfolio_integration_contract_passed=
allocation_contract_passed=
exposure_caps_passed=
conflict_handling_passed=
kill_switch_contract_passed=
risk_engine_final_authority=
r57_6_passed=
blocker_summary=

This step is contract-only. It does not activate runtime, start a runner, fetch network data, or create paper/real orders.
