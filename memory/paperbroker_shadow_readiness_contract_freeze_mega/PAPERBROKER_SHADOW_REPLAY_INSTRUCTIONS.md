# PaperBroker Shadow Readiness Replay Instructions

This checkpoint is review-only.

Allowed next command after approval:

```powershell
python tools\audit_step_r13_23_mega_paperbroker_shadow_readiness.py
python -m unittest tests.test_paperbroker_shadow_readiness_contract_freeze_mega -v
python -u -m research.paperbroker_shadow_readiness_contract_freeze_mega --overwrite --progress
python -m unittest discover -s tests
```

Forbidden in this step:

- PaperBroker execution
- paper order requests
- real order requests
- live trading
- Binance private endpoints
- signed requests
- runtime publish
- config write

Next step after approval may be PaperBroker Shadow Dry Run / No Orders only.
