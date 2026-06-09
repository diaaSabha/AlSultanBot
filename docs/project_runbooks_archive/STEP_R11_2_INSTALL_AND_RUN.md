# Step r11.2 — Portfolio Exposure & Correlation Guard Review

Run:

```powershell
python tools\audit_step_r11_2_portfolio_exposure_correlation_guard.py
python -m unittest tests.test_smart_growth_portfolio_exposure_correlation_guard_review -v
python -u -m research.smart_growth_portfolio_exposure_correlation_guard_review --overwrite --progress
python -m unittest discover -s tests
```

Expected:

```text
portfolio_guard_status=PORTFOLIO_EXPOSURE_CORRELATION_GUARD_REVIEW_COMPLETED
portfolio_guard_decision=PORTFOLIO_EXPOSURE_CORRELATION_GUARD_READY_FOR_EXIT_CONTRACT_REVIEW
portfolio_exposure_guard_passed=True
correlation_risk_guard_passed=True
risk_final_authority=True
blocker_summary=[]
```

Governance:

- No Paper Execution
- No PaperBroker
- No Orders
- No API Key
- No Private Endpoints
- No Signed Requests
- No Live Trading
- No Leverage Activation
