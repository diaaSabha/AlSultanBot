$ErrorActionPreference = "Stop"
$root = Get-Location
Copy-Item -Path ".\research\bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py" -Destination "$root\research\bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py" -Force
Copy-Item -Path ".\data\bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py" -Destination "$root\data\bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py" -Force
Copy-Item -Path ".\tests\test_bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py" -Destination "$root\tests\test_bybit_derivatives_controlled_public_paper_observation_runner_r55_7.py" -Force
Copy-Item -Path ".\tools\audit_r55_7_bybit_derivatives_controlled_public_paper_observation_runner.py" -Destination "$root\tools\audit_r55_7_bybit_derivatives_controlled_public_paper_observation_runner.py" -Force
Copy-Item -Path ".\docs\BYBIT_DERIVATIVES_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_R55_7.md" -Destination "$root\docs\BYBIT_DERIVATIVES_CONTROLLED_PUBLIC_PAPER_OBSERVATION_RUNNER_R55_7.md" -Force
Write-Host "r55.7 patch applied"
