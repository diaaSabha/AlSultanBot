AlSultanBot r57.12 — 24H Controlled Paper Portfolio Observation

Install into project root, then run:

python tools/audit_r57_12_24h_controlled_paper_portfolio_observation.py
python -m unittest tests.test_autoedge_24h_controlled_paper_portfolio_observation_r57_12
python -u -m data.autoedge_24h_controlled_paper_portfolio_observation_r57_12 --overwrite --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5 --allow-public-network --cycles 1
python -m unittest discover -s tests

For the actual continuous observation after smoke PASS:
python -u -m data.autoedge_24h_controlled_paper_portfolio_observation_r57_12 --append --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5 --allow-public-network --duration-hours 24 --sleep-seconds 60

Safety: Public Data Only / No API Keys / No Private Endpoints / No Signed Requests / No Order Endpoints / No Real Orders / No Live Trading.
