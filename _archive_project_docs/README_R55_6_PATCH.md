
# R55.6 Patch

Mega Step r55.6 — r55.4 Rare Edge Operator Sign-Off + Controlled Paper Observation / No Real Orders.

Run:

```powershell
python tools/audit_r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation.py
python -m unittest tests.test_bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6
python -u -m data.bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6 --overwrite-output --progress --operator-decision APPROVED --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 1
```
