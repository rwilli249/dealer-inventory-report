# Registers a Windows scheduled task that runs the report every Monday at 7:00 AM.
# The PC must be on and you must be signed in (the dealer sites need a visible browser window).
param([string]$Day = "Monday", [string]$At = "7:00AM")
$repo = Split-Path $PSScriptRoot -Parent
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$repo\scripts\run_weekly.ps1`"" -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Day -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3)
Register-ScheduledTask -TaskName "Dealer Inventory Report" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Weekly dealer inventory report" -Force
Write-Host "Scheduled: every $Day at $At. Remove with: Unregister-ScheduledTask -TaskName 'Dealer Inventory Report'"
