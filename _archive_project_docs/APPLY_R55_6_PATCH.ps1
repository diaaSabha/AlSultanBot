
$ErrorActionPreference = "Stop"
Copy-Item -Path ".\research\bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py" -Destination ".\research\bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py" -Force
Copy-Item -Path ".\data\bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py" -Destination ".\data\bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py" -Force
Copy-Item -Path ".\tests\test_bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py" -Destination ".\tests\test_bybit_derivatives_operator_signoff_controlled_paper_observation_r55_6.py" -Force
Copy-Item -Path ".\tools\audit_r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation.py" -Destination ".\tools\audit_r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation.py" -Force
Copy-Item -Path ".\docs\BYBIT_DERIVATIVES_OPERATOR_SIGNOFF_CONTROLLED_PAPER_OBSERVATION_R55_6.md" -Destination ".\docs\BYBIT_DERIVATIVES_OPERATOR_SIGNOFF_CONTROLLED_PAPER_OBSERVATION_R55_6.md" -Force
Write-Host "R55.6 patch files copied."
