# r18.8 r2 — Install and Run

Repair scope:
- Keeps r18.8 r1 source-event alignment fix.
- Repairs audit scope so safe governance fields like `signal_submitted_order=False` are not treated as execution code.
- Still bans unsafe TRUE states and real/private/order/live endpoint patterns.

```powershell
python tools\audit_step_r18_8_paper_signal_runtime_alignment.py
python -m unittest tests.test_paper_signal_runtime_alignment_review -v
python -u -m data.paper_signal_runtime_alignment_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
version=0.45.7.14-r18.8-r2
audit_decision=STEP_R18_8_R2_AUDIT_PASS
overall_status=PASS
paper_signal_runtime_alignment_decision=PAPER_SIGNAL_RUNTIME_ALIGNMENT_READY_FOR_SIGNAL_QUALITY_FALSE_SIGNAL_DIAGNOSTICS_REVIEW
same_source_event_alignment_count=signal_market_alignment_count
signal_market_alignment_pass_percent=100.0
signal_wallet_alignment_pass_percent=100.0
signal_to_order_conversion_count=0
wallet_alignment_order_request_count=0
paper_signal_runtime_alignment_passed=True
critical_gate_fail_count=0
blocker_summary=[]
api_key_input_allowed=False
private_endpoint_used=False
signed_request_used=False
order_endpoint_used=False
real_order_request_created=False
real_order_submitted=False
live_trading_enabled=False
```
