# Runs the full report. Scheduled by install_task.ps1; you can also run it by hand.
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force -Path reports | Out-Null
$log = "reports\run-$(Get-Date -Format yyyy-MM-dd).log"
& .\.venv\Scripts\python.exe run_report.py --channel msedge --send-email *>&1 | Tee-Object -FilePath $log
# Keep the week-over-week history in GitHub so it survives a PC rebuild.
git add history/counts 2>$null
git commit -m "Weekly counts $(Get-Date -Format yyyy-MM-dd)" 2>$null
git push 2>$null
