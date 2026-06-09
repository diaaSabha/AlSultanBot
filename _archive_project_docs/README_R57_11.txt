r57.11 — Controlled Public Paper Portfolio Signal Pump + Ledger Writer

Install from project root:
Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_11_Controlled_Public_Paper_Portfolio_Signal_Pump_Ledger_Writer_Package.zip" -DestinationPath . -Force

Run:
python tools/audit_r57_11_controlled_public_paper_portfolio_signal_pump_ledger_writer.py
python -m unittest tests.test_autoedge_controlled_public_paper_portfolio_signal_pump_ledger_writer_r57_11
python -u -m data.autoedge_controlled_public_paper_portfolio_signal_pump_ledger_writer_r57_11 --overwrite --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5 --allow-public-network
python -m unittest discover -s tests

For offline fallback testing, omit --allow-public-network.

Safety: public data only, no private endpoints, no signed requests, no order endpoints, no real orders, no live trading.
