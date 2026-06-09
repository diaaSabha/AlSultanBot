r57.8-r1 — Operator Approval Position Cap Correction

Purpose:
Correct r57.8 max_paper_positions from 3 to 5 without starting runtime.

Install:
Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_8_r1_Operator_Approval_Position_Cap_Correction_Package.zip" -DestinationPath . -Force

Commands:
python tools/audit_r57_8_r1_operator_approval_position_cap_correction.py
python -m unittest tests.test_autoedge_operator_approval_position_cap_correction_r57_8_r1
python -u -m data.autoedge_operator_approval_position_cap_correction_r57_8_r1 --overwrite --progress --operator-id LOCAL_OPERATOR --decision APPROVED --acknowledge-position-cap-correction --max-paper-capital-usd 10000 --max-paper-positions 5
python -m unittest discover -s tests

Expected key fields:
r57_8_r1_passed=True
source_max_paper_positions=3
corrected_max_paper_positions=5
max_paper_positions=5
position_cap_correction_applied=True
controlled_paper_portfolio_start_allowed=False
paper_portfolio_start_allowed=False
auto_start_blocked=True
next_manual_start_allowed=True

Safety:
No auto-start, no paper orders, no real orders, no live trading, no network.
