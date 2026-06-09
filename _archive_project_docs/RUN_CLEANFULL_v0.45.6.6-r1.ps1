python -m pip install -r requirements-professional-dynamic-threshold-engine.txt
python tools\audit_professional_dynamic_threshold_engine.py
python -m unittest tests\test_professional_dynamic_threshold_static.py
python -u -m research.professional_dynamic_threshold_engine --expanded-input-dir memory\expanded_replay_coverage_validation --output-dir memory\professional_dynamic_threshold_engine --overwrite --progress
