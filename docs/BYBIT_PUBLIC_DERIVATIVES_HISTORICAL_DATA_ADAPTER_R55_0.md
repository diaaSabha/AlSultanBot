# r55.0 — Bybit Public Derivatives Historical Data Adapter / No Activation

This step introduces a free Bybit public market-data adapter as an alternative to paid CoinGlass data.

## Scope

It fetches public derivatives history only:

- `GET /v5/market/open-interest` at `intervalTime=1h`
- `GET /v5/market/account-ratio` at `period=1h`
- `GET /v5/market/funding/history`

It does not build signals, does not select candidates, does not validate OOS, and does not start paper trading.

## Run

```powershell
python tools/audit_r55_bybit_public_derivatives_historical_data_adapter.py
python -m unittest tests.test_bybit_public_derivatives_historical_data_adapter_r55_0
python -u -m data.bybit_public_derivatives_historical_data_adapter_r55_0 --overwrite-output --progress --smoke
python -u -m data.bybit_public_derivatives_historical_data_adapter_r55_0 --overwrite-output --progress --target-days 360
```

For a deeper source audit:

```powershell
python -u -m data.bybit_public_derivatives_historical_data_adapter_r55_0 --overwrite-output --progress --target-days 720
```

## Outputs

- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_public_derivatives_historical_data_adapter_report.json`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_open_interest_1h.csv`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_account_ratio_1h.csv`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_funding_rate.csv`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_fetch_manifest.csv`
- `memory/bybit_public_derivatives_historical_data_adapter_r55_0/r55_0_bybit_coverage_by_symbol.csv`

## Boundaries

No API key, no credentials, no private endpoints, no signed requests, no account endpoints, no order endpoints, no order creation, no runtime publish, no paper start, and no live trading.
