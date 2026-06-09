# Mega Step r41.0-r1

Liquidity Capacity Calibration + Sizing Gate Repair.

Paper Runtime Only. Public live market-data evidence only. No credentials, no private endpoints, no signed requests, no orders, no live trading.

This repair addresses r41.0:
- old symbol sizing gate required too many symbols to be normal-size eligible
- old scaling scenario logic was one-size-fits-all
- r1 uses percentile liquidity calibration p10/p50/p90
- r1 creates WATCH / MICRO / MINI / NORMAL tiers
- r1 decouples broad micro eligibility from normal-size liquidity
- r1 keeps capital runtime change disabled
