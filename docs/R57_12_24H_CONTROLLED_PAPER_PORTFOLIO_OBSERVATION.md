# r57.12 — 24H Controlled Paper Portfolio Observation

This step observes the integrated r57 paper portfolio opened by r57.11:

- 2 SHORT edges
- 1 LONG hedge edge
- max paper capital: 10,000 USD
- max paper positions: 5

## Scope

- Public data only.
- Uses normalized `lastPrice` as the only mark/exit source.
- Updates paper observation ledger only.
- Does not create exchange orders.
- Does not use API keys.
- Does not use private endpoints.
- Does not use signed requests.
- Does not enable live trading.

## Modes

Smoke / one-cycle validation:

```powershell
python -u -m data.autoedge_24h_controlled_paper_portfolio_observation_r57_12 --overwrite --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5 --allow-public-network --cycles 1
```

Continuous 24h observation:

```powershell
python -u -m data.autoedge_24h_controlled_paper_portfolio_observation_r57_12 --append --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5 --allow-public-network --duration-hours 24 --sleep-seconds 60
```
