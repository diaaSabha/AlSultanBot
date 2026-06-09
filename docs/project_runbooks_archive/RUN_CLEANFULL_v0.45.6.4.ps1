python -m pip install -r requirements-expanded-replay-coverage-validation.txt
python tools\audit_expanded_replay_coverage_validation.py
python -m unittest tests\test_expanded_replay_coverage_validation_static.py
python -u -m research.expanded_replay_coverage_validation_engine --input-dir . --output-dir memory\expanded_replay_coverage_validation --overwrite --progress --timeframes 15m,1h,4h --max-symbols 9 --max-files 27 --max-rows-per-file 1200
