# r60.18-HF9b — Soft Variable Fix

HF9 successfully removed TRUE_EMA_STACK_NOT_BULLISH from the hard blocker, but the patch line used:
entry_soft_block_codes.append(...)

Current r60.4-r2 output uses the existing list named:
soft

This hotfix changes:
entry_soft_block_codes.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")
to:
soft.append("TRUE_EMA_STACK_NOT_BULLISH_SOFT_WARNING")

Commands:
python tools/apply_r60_18_hf9b_soft_variable_fix.py
python tools/audit_r60_18_hf9b_soft_variable_fix.py
python -m unittest tests.test_r60_18_hf9b_soft_variable_fix

Then reset/restart runner:
python -u -m data.virtual_paper_observation_runner_r60_18 --reset-state
python -u -m data.official_dashboard_r60_18 --install --redirect-legacy
python -u -m data.virtual_paper_observation_runner_r60_18 --allow-public-network --run-hours 24 --strict-only --allocation-usd 29.4 --progress *> memory\logs\r60_18_24h.log
