# AlSultanBot Mega Step r43.0-r1-r1 Package

Copy/extract this package into the project root, then run:

```powershell
python -m tools.audit_legacy_r43_test_contract_repair
python -u -m research.legacy_r43_test_contract_repair_full_suite_stabilization --overwrite --progress
python -m unittest tests.test_legacy_r43_test_contract_repair_full_suite_stabilization
python -m unittest discover -s tests
```

This is a repair/stabilization package only. It keeps Paper Runtime Only boundaries and does not activate credentials, private endpoints, signed requests, orders, or live trading.
