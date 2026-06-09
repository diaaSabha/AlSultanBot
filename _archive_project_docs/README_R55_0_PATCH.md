# AlSultanBot r55.0 Patch

Mega Step: Bybit Public Derivatives Historical Data Adapter / No Activation.

Run from project root after applying the patch:

```powershell
python tools/audit_r55_bybit_public_derivatives_historical_data_adapter.py
python -m unittest tests.test_bybit_public_derivatives_historical_data_adapter_r55_0
python -u -m data.bybit_public_derivatives_historical_data_adapter_r55_0 --overwrite-output --progress --smoke
python -u -m data.bybit_public_derivatives_historical_data_adapter_r55_0 --overwrite-output --progress --target-days 360
```

Optional deeper 720-day source coverage check:

```powershell
python -u -m data.bybit_public_derivatives_historical_data_adapter_r55_0 --overwrite-output --progress --target-days 720
```

This step is a public data adapter only. It does not use API keys, private endpoints, signed requests, account endpoints, order endpoints, paper trading, or live trading.
