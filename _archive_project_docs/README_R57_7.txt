r57.7 — Controlled Paper Portfolio Start Review

Install from project root:

cd C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2
.\.venv\Scripts\Activate.ps1
Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_7_Controlled_Paper_Portfolio_Start_Review_Package.zip" -DestinationPath . -Force

Run:

python tools/audit_r57_7_controlled_paper_portfolio_start_review.py
python -m unittest tests.test_autoedge_controlled_paper_portfolio_start_review_r57_7
python -u -m data.autoedge_controlled_paper_portfolio_start_review_r57_7 --overwrite --progress
python -m unittest discover -s tests

Expected key fields:

r57_7_decision=
source_r57_6_passed=
portfolio_edge_count=
short_edge_count=
long_edge_count=
short_total_risk_budget_percent=
long_hedge_risk_budget_percent=
controlled_paper_portfolio_start_review_passed=
portfolio_start_readiness_passed=
operator_approval_required=
operator_approval_granted=
controlled_paper_portfolio_start_ready=
controlled_paper_portfolio_start_allowed=
paper_portfolio_start_allowed=
risk_engine_final_authority=
r57_7_passed=
blocker_summary=

Boundary: No Orders / No Live Trading / No Runtime Activation.
