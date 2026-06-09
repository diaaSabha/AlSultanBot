$ErrorActionPreference = "Stop"
python -m pip install -r requirements-exit-rr-pnl-integrity-repair.txt
python tools\audit_exit_rr_pnl_integrity_repair.py
python -m unittest tests\test_exit_rr_pnl_integrity_repair_static.py
python -u -m research.exit_rr_pnl_integrity_repair_engine --professional-input-dir memory\professional_exit_rr_review --output-dir memory\exit_rr_pnl_integrity_repair --overwrite --progress
