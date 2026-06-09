python -m pip install -r requirements-exit-concentration-hard-exit-recalibration.txt
python tools\audit_exit_concentration_hard_exit_recalibration.py
python -m unittest tests\test_exit_concentration_hard_exit_recalibration_static.py
python -u -m research.exit_concentration_hard_exit_recalibration_engine --forward-input-dir memory\exit_rr_forward_walk_validation --output-dir memory\exit_concentration_hard_exit_recalibration --overwrite --progress
