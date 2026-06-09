AlSultanBot r57.12-r1 — 24H Controlled Paper Portfolio Observation Lifecycle TTL Repair

This package restores the previous r56-style lifecycle behavior:
- Position TTL = 5 cycles
- Minimum close age = 2 cycles
- 24h is the experiment duration, not per-position TTL
- Continuous refill enabled up to max_paper_positions=5
- Public data only / No real orders / No live trading

Stop current r57.12 process first:
  tools\stop_r57_12_current_observation.ps1

Validation:
  python tools/audit_r57_12_r1_lifecycle_ttl_repair.py
  python -m unittest tests.test_autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1
  python -u -m data.autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1 --overwrite --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5 --allow-public-network --cycles 1
  python -m unittest discover -s tests

24h run:
  python -u -m data.autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1 --append --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5 --allow-public-network --duration-hours 24 --sleep-seconds 60
