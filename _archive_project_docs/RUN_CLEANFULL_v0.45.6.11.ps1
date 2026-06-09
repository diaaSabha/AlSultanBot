python -m pip install -r requirements-expanded-robustness-loso.txt
python tools\audit_expanded_robustness_loso_validation.py
python -m unittest tests\test_expanded_robustness_loso_static.py
python -u -m research.expanded_robustness_loso_engine --input-dir . --output-dir memory\expanded_robustness_loso_validation --overwrite --progress
