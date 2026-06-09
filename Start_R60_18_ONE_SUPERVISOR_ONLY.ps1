param(
    [double]$RunHours = 24,
    [double]$CycleRunHours = 0.04,
    [int]$SleepSeconds = 30,
    [double]$AllocationUsd = 29.4
)

$ErrorActionPreference = "Stop"
$ProjectRoot = "C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
$Py = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Set-Location $ProjectRoot

Write-Host "=== STOPPING ALL OLD R60.18 RUNNERS / SUPERVISORS ==="
Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object {
    $_.CommandLine -match "r60_18_hf10_continuous_supervisor|virtual_paper_observation_runner_r60_18"
} |
ForEach-Object {
    Write-Host "Stopping PID $($_.ProcessId)"
    Stop-Process -Id $_.ProcessId -Force
}

Remove-Item "memory\institutional_runner_v2\r60_18_hf10_continuous_supervisor.lock" -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "memory\logs" | Out-Null

Write-Host "=== STARTING ONE SUPERVISOR ONLY FROM PROJECT VENV ==="
Write-Host "Python: $Py"
Write-Host "Do not start another runner window."

& $Py -u -m data.r60_18_hf10_continuous_supervisor `
    --run-hours $RunHours `
    --cycle-run-hours $CycleRunHours `
    --sleep-seconds $SleepSeconds `
    --allocation-usd $AllocationUsd `
    --stop-existing-runners `
    --force-lock `
    --progress
