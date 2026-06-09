
$ErrorActionPreference = "Stop"
Write-Host "Applying R55.3 Bybit Derivatives Fixed Signal Construction patch..."
Copy-Item -Path ".\research\bybit_derivatives_fixed_signal_construction_r55_3.py" -Destination ".\research\bybit_derivatives_fixed_signal_construction_r55_3.py" -Force
Copy-Item -Path ".\data\bybit_derivatives_fixed_signal_construction_r55_3.py" -Destination ".\data\bybit_derivatives_fixed_signal_construction_r55_3.py" -Force
Copy-Item -Path ".\tests\test_bybit_derivatives_fixed_signal_construction_r55_3.py" -Destination ".\tests\test_bybit_derivatives_fixed_signal_construction_r55_3.py" -Force
Copy-Item -Path ".\tools\audit_r55_3_bybit_derivatives_fixed_signal_construction.py" -Destination ".\tools\audit_r55_3_bybit_derivatives_fixed_signal_construction.py" -Force
Copy-Item -Path ".\docs\BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_R55_3.md" -Destination ".\docs\BYBIT_DERIVATIVES_FIXED_SIGNAL_CONSTRUCTION_R55_3.md" -Force
Write-Host "R55.3 patch applied."
