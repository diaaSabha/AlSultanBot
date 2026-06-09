# Mega Step r17.0 — Install and Run

```powershell
python tools\audit_step_r17_0_pre_live_blocker_matrix.py
python -m unittest tests.test_pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack -v
python -u -m research.pre_live_blocker_matrix_paper_to_live_gap_audit_mega_pack --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
pre_live_blocker_matrix_status=PRE_LIVE_BLOCKER_MATRIX_PAPER_TO_LIVE_GAP_AUDIT_MEGA_PACK_COMPLETED
pre_live_blocker_matrix_decision=PRE_LIVE_REVIEW_COMPLETED_LIVE_ACTIVATION_BLOCKED_EXTERNAL_SUBMIT_REVIEW_NOT_ALLOWED_YET
version=0.45.7.05-r17.0
pre_live_review_passed=True
live_activation_blocked=True
external_submit_allowed=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
network_used=False
next_real_order_allowed=False
next_live_trading_allowed=False
blocker_summary=[]
```
