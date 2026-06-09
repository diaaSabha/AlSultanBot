$ProjectRoot = "C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
Set-Location $ProjectRoot

Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object {
    $_.CommandLine -match "r60_18_hf10_continuous_supervisor|virtual_paper_observation_runner_r60_18"
} |
ForEach-Object {
    Write-Host "Stopping PID $($_.ProcessId)"
    Stop-Process -Id $_.ProcessId -Force
}

Remove-Item "memory\institutional_runner_v2\r60_18_hf10_continuous_supervisor.lock" -Force -ErrorAction SilentlyContinue
Write-Host "Stopped all r60.18 runner/supervisor processes."
