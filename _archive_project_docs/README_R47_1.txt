Mega Step r47.1 — Walk-Forward Hardening + OOS Stability Gate
version=0.45.7.47-r47.1

Purpose:
Repair r47.0 shadow replay failure through institutional walk-forward hardening, not by over-tightening the same in-sample entry filter.

Install:
Extract this ZIP over the AlSultanBot project root.

Run on Windows PowerShell:
python tools/audit_r47_1_walk_forward_hardening_oos_stability_gate.py
python -m unittest tests.test_walk_forward_hardening_oos_stability_gate
python -u -m data.walk_forward_hardening_oos_stability_gate --overwrite-output --progress
python -m unittest discover -s tests

Governance:
Paper Runtime Only.
Public market data allowed.
No credentials.
No API key activation.
No private endpoints.
No signed requests.
No orders.
No live trading.
No risk increase.
No capital runtime change.
No Kelly publish.
Risk Engine Final Authority.

Approval:
Do not approve unless r47_1_passed=True, walk_forward_oos_stability_passed=True, governance_passed=True, blocker_summary=[], and full unittest discover is OK.
