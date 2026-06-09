r57.8 — Operator Approval + Manual Start Package

Install:
Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_8_Operator_Approval_Manual_Start_Package.zip" -DestinationPath . -Force

Run:
python tools/audit_r57_8_operator_approval_manual_start_package.py
python -m unittest tests.test_autoedge_operator_approval_manual_start_package_r57_8
python -u -m data.autoedge_operator_approval_manual_start_package_r57_8 --overwrite --progress --operator-id LOCAL_OPERATOR --decision APPROVED --acknowledge-all --max-paper-capital-usd 10000 --max-paper-positions 3
python -m unittest discover -s tests

This step creates approval and manual-start artifacts only.
It does not start a runner, does not create paper orders, does not create real orders, and does not enable live trading.
