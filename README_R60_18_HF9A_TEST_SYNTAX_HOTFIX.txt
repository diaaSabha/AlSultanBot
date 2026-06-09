# r60.18-HF9a — Test Syntax Hotfix

Fixes only:
tests/test_r60_18_hf9_ema_stack_soft_gate_repair.py

No runtime change.
No change to the already-applied r60.4-r2 patch.

Commands:
python -m unittest tests.test_r60_18_hf9_ema_stack_soft_gate_repair
python -u -m data.virtual_paper_observation_runner_r60_18 --reset-state
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy
