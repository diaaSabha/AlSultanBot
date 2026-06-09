python -m pip install -r requirements-professional-exit-rr-review.txt
python tools\audit_professional_exit_rr_engine.py
python -m unittest tests\test_professional_exit_rr_static.py
python -u -m research.professional_exit_rr_engine --professional-input-dir memory\professional_dynamic_threshold_engine --output-dir memory\professional_exit_rr_review --overwrite --progress
