python -m pip install -r requirements-expanded-dynamic-threshold-revalidation.txt
python tools\audit_expanded_dynamic_threshold_revalidation.py
python -m unittest tests\test_expanded_dynamic_threshold_revalidation_static.py
python -u -m research.expanded_dynamic_threshold_revalidation_engine --expanded-input-dir memory\expanded_replay_coverage_validation --output-dir memory\expanded_dynamic_threshold_revalidation --overwrite --progress
