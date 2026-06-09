$ProjectRoot = "C:\Users\Razer\Desktop\AlSultanBot_CleanFull_Rebuild_v0_45_4_2"
Set-Location $ProjectRoot

Get-CimInstance Win32_Process -Filter "name='python.exe'" |
Where-Object {
    $_.CommandLine -match "r60_18_hf10_continuous_supervisor|virtual_paper_observation_runner_r60_18"
} |
Select-Object ProcessId, CommandLine |
Format-List

Write-Host "---- HF10 STATUS ----"
Get-Content "memory\institutional_runner_v2\r60_18_hf10_continuous_supervisor_status.json" -Raw
