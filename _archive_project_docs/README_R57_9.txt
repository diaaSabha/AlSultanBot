AlSultanBot r57.9 — Manual Controlled Paper Portfolio Start Package
No Real Orders / No Live Trading

Install:
  Expand-Archive -Path "$env:USERPROFILE\Downloads\AlSultanBot_r57_9_Manual_Controlled_Paper_Portfolio_Start_Package.zip" -DestinationPath . -Force

Run:
  python tools/audit_r57_9_manual_controlled_paper_portfolio_start.py
  python -m unittest tests.test_autoedge_manual_controlled_paper_portfolio_start_r57_9
  python -u -m data.autoedge_manual_controlled_paper_portfolio_start_r57_9 --overwrite --progress --operator-id LOCAL_OPERATOR --max-paper-capital-usd 10000 --max-paper-positions 5
  python -m unittest discover -s tests

Answer to continuation/reset question:
  r57.9 does not erase old evidence and does not continue old live/open positions.
  It preserves previous artifacts and creates a new isolated r57.9 paper portfolio session.
