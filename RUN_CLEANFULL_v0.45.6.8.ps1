python -m pip install -r requirements-exit-rr-optimization-integrity.txt
python tools\audit_exit_rr_optimization_integrity_audit.py
python -m unittest tests\test_exit_rr_optimization_integrity_static.py
python -u -m research.exit_rr_optimization_integrity_engine --professional-input-dir memory\professional_exit_rr_review --output-dir memory\exit_rr_optimization_integrity_audit --overwrite --progress
