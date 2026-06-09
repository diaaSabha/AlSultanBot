python -m pip install -r requirements-exit-rr-forward-walk-validation.txt
python tools\audit_exit_rr_forward_walk_validation.py
python -m unittest tests\test_exit_rr_forward_walk_validation_static.py
python -u -m research.exit_rr_forward_walk_validation_engine --optimized-input-dir memory\exit_rr_optimization_integrity_audit --output-dir memory\exit_rr_forward_walk_validation --overwrite --progress
