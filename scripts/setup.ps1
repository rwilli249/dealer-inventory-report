# One-time setup on the Windows PC that will run the weekly report.
# Run from the repo folder:  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Get-Command py -ErrorAction SilentlyContinue) -and -not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python 3.10+ is not installed. Install it from https://www.python.org/downloads/ (tick 'Add to PATH') and run this again."
}
$py = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
& $py -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
# The report drives Microsoft Edge, which every Windows PC already has, so no browser download is needed.
Write-Host "Setup done. Test it with:  .\.venv\Scripts\python.exe run_report.py --channel msedge --only ""Fox Toyota"""
