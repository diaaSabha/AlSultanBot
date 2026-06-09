python -m pip install -r requirements-expanded-sample-multitimeframe.txt
python tools\audit_expanded_sample_multitimeframe_validation.py
python -m unittest tests\test_expanded_sample_multitimeframe_static.py
python -u -m research.expanded_sample_multitimeframe_engine --input-dir . --output-dir memory\expanded_sample_multitimeframe_robustness_validation --overwrite --progress
