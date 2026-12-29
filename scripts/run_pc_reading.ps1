# Reads only the pc_dealers from dealers.yaml (sites that block GitHub) and pushes the readings,
# so the Sunday GitHub run can use them. Scheduled by install_pc_reading_task.ps1.
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force -Path reports | Out-Null
$log = "reports\pc-reading-$(Get-Date -Format yyyy-MM-dd).log"
git pull --rebase *>&1 | Tee-Object -FilePath $log
& .\.venv\Scripts\python.exe run_report.py --channel msedge --pc-reading *>&1 | Tee-Object -FilePath $log -Append
git add pc-readings *>&1 | Tee-Object -FilePath $log -Append
git commit -m "PC reading $(Get-Date -Format yyyy-MM-dd)" *>&1 | Tee-Object -FilePath $log -Append
for ($i = 0; $i -lt 3; $i++) {
    git push *>&1 | Tee-Object -FilePath $log -Append
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 20
    git pull --rebase *>&1 | Tee-Object -FilePath $log -Append
}
